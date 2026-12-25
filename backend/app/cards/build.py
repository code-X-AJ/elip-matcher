"""Build one card: segment, extract, validate, store."""
from app import config, llm
from app.cards import store
from app.cards.extract import extract_card
from app.cards.segment import segment, segments_hash
from app.metrics import Meter


def build_card_for_job(conn, job: dict, text: str, force: bool = False) -> tuple[str, dict]:
    """Return (status, info). Status is built, skipped or failed; nothing is saved on failure."""
    segs = segment(text)
    if len(segs) < 3:
        return "failed", {"error": "fewer than 3 sentences"}
    h = segments_hash(segs)
    if not force and store.current_hash(conn, job["id"]) == h:
        return "skipped", {}
    error = None
    with Meter() as meter:
        try:
            card, support = extract_card(job, segs)
        except (llm.LLMError, ValueError) as exc:
            error = " ".join(str(exc).split())[:160]
    usage = meter.summary()
    if error:
        return "failed", {"error": error, "tokens": usage["total_tokens"]}
    store.save_all(conn, job["id"], segs, h, config.GROQ_MODEL, card, support, usage)
    return "built", {"tokens": usage["total_tokens"], "support": support["rate"]}