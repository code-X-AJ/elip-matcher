"""One match request end to end: retrieve, rerank, shape the response."""
import logging

import psycopg
import requests

from app import config
from app.cards import store
from app.cards.rerank import rerank_cards
from app.db import get_connection
from app.llm import LLMError
from app.metrics import Meter
from app.rerank import RerankError, RerankResult, fetch_descriptions, rerank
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


def _rank(wants: str, cands: list[dict], pipeline: str) -> tuple[RerankResult, str]:
    """Rerank with cards when every candidate has one, otherwise with snippets."""
    ids = [c["id"] for c in cands]
    
    if pipeline == "cards":
        cards, sentences = {}, {}
        try:
            with get_connection() as conn:
                cards = store.get_cards(conn, ids)
                if len(cards) == len(ids):
                    sentences = store.get_sentences(conn, ids)

        except psycopg.Error as exc:
            log.warning("card lookup failed: %s", exc)
            cards = {}
        if len(cards) == len(ids):
            return rerank_cards(wants, cands, cards, sentences, TOP_N), "cards"
        log.info("cards missing for %d of %d candidates; using snippets",
                 len(ids) - len(cards), len(ids))
    return rerank(wants, cands, fetch_descriptions(ids), TOP_N), "snippet"


def run_match(form: FormProfile, pipeline: str | None = None) -> MatchResponse:
    """Filter, retrieve 15, rerank with the LLM, and fall back to embedding order."""
    pipeline = pipeline or config.MATCH_PIPELINE
    if pipeline not in ("snippet", "cards"):
        pipeline = "snippet"
    profile = Profile(
        query_text=form.wants_text,
        location=form.location_pattern(),
        exclude_terms=form.never_terms,
        exclude_levels=form.exclude_levels,
    )
    cands = search(profile, limit=POOL_SIZE, dedupe=DEDUPE, carded_only=config.CARDED_ONLY)
    if not cands:
        return MatchResponse(mode="empty", candidates_considered=0, matches=[])

    by_id = {c["id"]: c for c in cands}
    res, used, error = None, "snippet", None
    with Meter() as meter:
        try:
            res, used = _rank(form.wants_text, cands, pipeline)
        except (RerankError, LLMError, requests.RequestException) as exc:
            error = exc
    tokens = meter.total_tokens
    if error is not None:
        log.warning("LLM ranking failed, using embedding order: %s", error)
        return MatchResponse(
            mode="fallback", fallback_reason="llm_unavailable",
            candidates_considered=len(cands),
            matches=[_item(c) for c in cands[:TOP_N]],
            extras=[_item(c) for c in cands[TOP_N:TOP_N + EXTRAS_N]],
            pipeline=pipeline, tokens=tokens,
        )
    extra_ids = res.order[TOP_N:TOP_N + EXTRAS_N]
    return MatchResponse(
        mode="llm", candidates_considered=len(cands),
        matches=[_item(by_id[m.id], m.score, m.quote, m.reason, m.quote_verified)
                 for m in res.top],
        extras=[_item(by_id[i]) for i in extra_ids],
        pipeline=used, tokens=tokens,
    )