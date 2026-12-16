"""LLM rerank of retrieved candidates. One call per profile."""
import json
import re
from dataclasses import dataclass, field

from pydantic import BaseModel, Field, ValidationError

from app import llm
from app.db import get_connection
from app.snippets import build_snippet

TOP_N = 5

SYSTEM = (
    "You rank job postings for one candidate. Use only the text provided. "
    "The jobs already satisfy the candidate's hard filters, so judge how well "
    "each fits what they want. Return JSON only, in this shape: "
    '{"ranking": [job ids, best first, every id exactly once], '
    '"top": [{"id": int, "score": number 0-10, "quote": "...", "reason": "..."}]}. '
    "'top' has exactly the first 5 ids of 'ranking'. "
    "'quote' is 3 to 12 words copied exactly from that job's snippet. "
    "'reason' is one sentence linking that quote to what the candidate wants. "
    "Each reason must make sense on its own: never refer to other jobs, and never "
    "use words like 'similar', 'same as' or 'previous'. "
    "Score guide: 9-10 closely matches what they want; 7-8 good fit with a gap; "
    "5-6 partial fit; below 5 weak fit."
)


class RerankError(RuntimeError):
    """Raised when the model's output stays invalid after one retry."""


class TopItem(BaseModel):
    id: int
    score: float = Field(ge=0, le=10)
    quote: str
    reason: str


class RerankOut(BaseModel):
    ranking: list[int] = Field(min_length=1)
    top: list[TopItem]


@dataclass
class Match:
    """One of the final top jobs."""
    id: int
    score: float | None
    reason: str
    quote: str
    quote_verified: bool


@dataclass
class RerankResult:
    order: list[int]                    # full ranking of every candidate
    top: list[Match] = field(default_factory=list)
    repaired: bool = False              # ranking had bad, duplicate or missing ids


def _norm(text: str) -> str:
    """Lowercase, unify dashes and quotes, keep letters and digits only."""
    t = text.lower()
    for a, b in (("\u2010", "-"), ("\u2011", "-"), ("\u2013", "-"), ("\u2014", "-"),
                 ("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"')):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def quote_is_verified(quote: str, snippet: str) -> bool:
    """True if the quote (3+ words) appears in the snippet, ignoring punctuation."""
    q = _norm(quote)
    return len(q.split()) >= 3 and q in _norm(snippet)


def clean_ranking(raw: list[int], order: list[int]) -> tuple[list[int], bool]:
    """Drop unknown and duplicate ids, then append missing ids in retrieval order."""
    valid = set(order)
    seen: list[int] = []
    for i in raw:
        if i in valid and i not in seen:
            seen.append(i)
    for i in order:
        if i not in seen:
            seen.append(i)
    return seen, seen != raw


def fetch_descriptions(ids: list[int]) -> dict[int, str]:
    """Load full descriptions for the given job ids."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, description FROM jobs WHERE id = ANY(%s)", (ids,)
        ).fetchall()
    return dict(rows)


def _call(user: str) -> RerankOut:
    """Call the model; on invalid structure retry once with the error attached."""
    err = ""
    for _ in range(2):
        prompt = user if not err else (
            f"{user}\n\nYour previous output was invalid ({err}). "
            "Return valid JSON in the required shape."
        )
        data = llm.complete_json(SYSTEM, prompt)
        try:
            return RerankOut.model_validate(data)
        except ValidationError as exc:
            err = " ".join(str(exc).split())[:200]
    raise RerankError(f"invalid rerank output after retry: {err}")


def rerank(wants: str, cands: list[dict], descriptions: dict[int, str],
           top_n: int = TOP_N) -> RerankResult:
    """Rerank candidates (retrieval order) and return the full order and top matches."""
    snippets = {c["id"]: build_snippet(descriptions[c["id"]])[0] for c in cands}
    jobs = [{"id": c["id"], "title": c["title"], "company": c["company"],
             "level_hint": c["rough_level"], "snippet": snippets[c["id"]]}
            for c in cands]
    user = json.dumps({"candidate_wants": wants, "jobs": jobs}, ensure_ascii=False)

    out = _call(user)
    order, repaired = clean_ranking(out.ranking, [c["id"] for c in cands])
    by_id = {t.id: t for t in out.top}

    top: list[Match] = []
    for job_id in order[:top_n]:
        item = by_id.get(job_id)
        if item is None:
            top.append(Match(job_id, None, "", "", False))
            continue
        top.append(Match(job_id, item.score, item.reason, item.quote,
                         quote_is_verified(item.quote, snippets[job_id])))
    return RerankResult(order=order, top=top, repaired=repaired)