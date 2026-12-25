"""Rerank on compact cards. The model cites a sentence number; code fetches the sentence."""
from pydantic import BaseModel, Field
import re
from pydantic import field_validator
from app import llm
from app.cards.schema import WORK_KEYS
from app.rerank import Match, RerankResult, clean_ranking

SYSTEM_CARDS = (
    "You rank job postings for one candidate using compact job cards. Use only the cards. "
    "The jobs already satisfy the candidate's hard filters, so judge how well each fits what "
    "they want. Each card starts with '#<id>'. A number in square brackets, like [7], is a "
    "sentence of the posting that supports that line. Facts that are not listed were not "
    "stated in the posting, which is not the same as 'no'. Return JSON only, in this shape: "
    '{"ranking": [job ids, best first, every id exactly once], '
    '"top": [{"id": int, "score": number 0-10, "ev": int, "reason": "..."}]}. '
    "'top' has exactly the first 5 ids of 'ranking'. 'ev' is one number in square brackets "
    "taken from that job's own card, the one that best supports the reason. 'reason' is one "
    "sentence that links that evidence to what the candidate wants. It must make sense on its "
    "own: never refer to other jobs and never use words like 'similar', 'same as' or "
    "'previous'. Score guide: 9-10 closely matches what they want; 7-8 good fit with a gap; "
    "5-6 partial fit; below 5 weak fit."
)


class CardTopItem(BaseModel):
    id: int
    score: float = Field(ge=0, le=10)
    ev: int
    reason: str
    @field_validator("ev", mode="before")
    @classmethod
    def _ev(cls, v):
        if isinstance(v, list) and v:
            v = v[0]
        if isinstance(v, str) and (m := re.search(r"\d+", v)):
            return int(m.group())
        return v

class CardRerankOut(BaseModel):
    ranking: list[int] = Field(min_length=1)
    top: list[CardTopItem]


def _tag(ids: list[int], allowed: set[int]) -> str:
    shown = sorted(set(ids))[:2]
    allowed.update(shown)
    return "[" + ",".join(map(str, shown)) + "]"


def render_card(job: dict, card: dict, profile: str = "full") -> tuple[str, set[int]]:
    """Render one card as compact text. Returns the text and the citable sentence numbers."""
    allowed: set[int] = set()
    level = card["level"] if card["level"] != "unknown" else (job.get("rough_level") or "unknown")
    lines = [f"#{job['id']} {job['title']} | {job.get('company')} | {level}",
             f"role: {card['role']['text']} {_tag(card['role']['ev'], allowed)}"]
    resp = card["responsibilities"][: 3 if profile == "full" else 2]
    if resp:
        lines.append("does: " + "; ".join(f"{r['text']} {_tag(r['ev'], allowed)}" for r in resp))
    if profile == "full" and card["skills"]:
        lines.append("skills: " + ", ".join(card["skills"]))
    work = [f"{k}={card['work'][k]['value']}{_tag(card['work'][k]['ev'], allowed)}"
            for k in WORK_KEYS if card["work"][k]["value"] != "not_stated"]
    if work:
        lines.append("work: " + "; ".join(work))
    return "\n".join(lines), allowed


def rerank_cards(wants: str, cands: list[dict], cards: dict[int, dict],
                 sentences: dict[int, dict[int, str]], top_n: int = 5,
                 label: str = "rerank_cards", use_cache: bool = True,
                 profile: str = "full") -> RerankResult:
    """One LLM call over the candidates' cards. Evidence is valid only if the cited number was shown."""
    
    blocks: list[str] = []
    allowed: dict[int, set[int]] = {}
    for c in cands:
        text, ev = render_card(c, cards[c["id"]], profile)
        blocks.append(text)
        allowed[c["id"]] = ev
    user = f"CANDIDATE WANTS: {wants}\n\nJOBS:\n" + "\n".join(blocks)
    data = llm.complete_json(SYSTEM_CARDS, user, validate=CardRerankOut.model_validate,
                             label=label, use_cache=use_cache)
    out = CardRerankOut.model_validate(data)
    order, repaired = clean_ranking(out.ranking, [c["id"] for c in cands])
    by_id = {t.id: t for t in out.top}
    top: list[Match] = []
    for job_id in order[:top_n]:
        item = by_id.get(job_id)
        if item is None:
            top.append(Match(job_id, None, "", "", False))
            continue
        ok = item.ev in allowed[job_id]
        sentence = sentences.get(job_id, {}).get(item.ev, "") if ok else ""
        top.append(Match(job_id, item.score, item.reason, sentence, bool(ok and sentence)))
    return RerankResult(order=order, top=top, repaired=repaired)