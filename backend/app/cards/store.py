"""Postgres access for job_sentences and job_cards."""
from psycopg.types.json import Jsonb

from app.cards.schema import PROMPT_VERSION


def current_hash(conn, job_id: int) -> str | None:
    """Hash of the segmented text the stored card was built from, if it is current."""
    row = conn.execute(
        "SELECT text_hash FROM job_cards WHERE job_id = %s AND prompt_version = %s",
        (job_id, PROMPT_VERSION)).fetchone()
    return row[0] if row else None


def get_cards(conn, job_ids) -> dict[int, dict]:
    """Current-version cards for the given jobs."""
    rows = conn.execute(
        "SELECT job_id, card FROM job_cards WHERE job_id = ANY(%s) AND prompt_version = %s",
        (list(job_ids), PROMPT_VERSION)).fetchall()
    return {r[0]: r[1] for r in rows}


def get_sentences(conn, job_ids) -> dict[int, dict[int, str]]:
    """Stored sentences, as {job_id: {number: text}}."""
    rows = conn.execute(
        "SELECT job_id, idx, text FROM job_sentences WHERE job_id = ANY(%s)",
        (list(job_ids),)).fetchall()
    out: dict[int, dict[int, str]] = {}
    for job_id, idx, text in rows:
        out.setdefault(job_id, {})[idx] = text
    return out


def save_all(conn, job_id: int, segs: list[str], seg_hash: str, model: str,
             card: dict, support: dict, usage: dict) -> None:
    """Replace a job's sentences and card in one transaction."""
    with conn.transaction():
        conn.execute("DELETE FROM job_sentences WHERE job_id = %s", (job_id,))
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO job_sentences (job_id, idx, text) VALUES (%s, %s, %s)",
                [(job_id, i, s) for i, s in enumerate(segs, 1)])
        conn.execute(
            """
            INSERT INTO job_cards (job_id, text_hash, prompt_version, model, card, support,
                                   build_prompt_tokens, build_completion_tokens, build_total_tokens)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (job_id) DO UPDATE SET
              text_hash = EXCLUDED.text_hash, prompt_version = EXCLUDED.prompt_version,
              model = EXCLUDED.model, card = EXCLUDED.card, support = EXCLUDED.support,
              build_prompt_tokens = EXCLUDED.build_prompt_tokens,
              build_completion_tokens = EXCLUDED.build_completion_tokens,
              build_total_tokens = EXCLUDED.build_total_tokens, built_at = now()
            """,
            (job_id, seg_hash, PROMPT_VERSION, model, Jsonb(card), Jsonb(support),
             usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
             usage.get("total_tokens", 0)))