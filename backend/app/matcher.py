"""One match request end to end: retrieve, rerank, shape the response."""
import logging

import requests

from app.llm import LLMError
from app.rerank import RerankError, fetch_descriptions, rerank
from app.retrieval import Profile, search
from app.schemas import FormProfile, MatchItem, MatchResponse

log = logging.getLogger("matcher")
POOL_SIZE = 15
TOP_N = 5
EXTRAS_N = 5
DEDUPE = False


def _item(job: dict, score: float | None = None, quote: str = "",
          reason: str = "", verified: bool = False) -> MatchItem:
    """Build a response item from a retrieval row."""
    return MatchItem(
        job_id=job["id"], title=job["title"], company=job["company"],
        location=job["location"], url=job["url"], rough_level=job["rough_level"],
        similarity=round(float(job["similarity"]), 3),
        score=score, quote=quote, reason=reason, quote_verified=verified,
    )


def run_match(form: FormProfile) -> MatchResponse:
    """Filter, retrieve 15, rerank with the LLM, and fall back to embedding order."""
    profile = Profile(
        query_text=form.wants_text,
        location=form.location_pattern(),
        exclude_terms=form.never_terms,
        exclude_levels=form.exclude_levels,
    )
    cands = search(profile, limit=POOL_SIZE, dedupe=DEDUPE)
    if not cands:
        return MatchResponse(mode="empty", candidates_considered=0, matches=[])

    by_id = {c["id"]: c for c in cands}
    try:
        res = rerank(form.wants_text, cands, fetch_descriptions(list(by_id)), TOP_N)
    except (RerankError, LLMError, requests.RequestException) as exc:
        log.warning("LLM ranking failed, using embedding order: %s", exc)
        return MatchResponse(
            mode="fallback", fallback_reason="llm_unavailable",
            candidates_considered=len(cands),
            matches=[_item(c) for c in cands[:TOP_N]],
            extras=[_item(c) for c in cands[TOP_N:TOP_N + EXTRAS_N]],
        )
    extra_ids = res.order[TOP_N:TOP_N + EXTRAS_N]
    return MatchResponse(
        mode="llm", candidates_considered=len(cands),
        matches=[_item(by_id[m.id], m.score, m.quote, m.reason, m.quote_verified)
                 for m in res.top],
        extras=[_item(by_id[i]) for i in extra_ids],
    )