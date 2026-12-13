"""Load data/postings_v1.json into Postgres. Safe to rerun."""
import hashlib
import json
import re
import sys
from pathlib import Path

from app.levels import infer_level  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.db import get_connection  # noqa: E402
from app.embeddings import embed_documents  # noqa: E402

DATA = ROOT / "data" / "postings_v1.json"
MAX_CHARS = 4000  # bge-small reads about 512 tokens; extra text is ignored anyway


def clean(text: str) -> str:
    """Collapse whitespace."""
    return re.sub(r"\s+", " ", text or "").strip()


def content_hash(title: str, location: str, description: str) -> str:
    """SHA-256 of the fields that feed the embedding."""
    payload = "\x1f".join([title, location, description])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def embed_text(row: dict) -> str:
    """Text that gets embedded for one posting."""
    return f"{row['title']}. {row['location']}. {row['description']}"[:MAX_CHARS]


def main() -> None:
    """Insert new postings, re-embed changed ones, skip the rest."""
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    conn = get_connection()
    existing = dict(
        conn.execute("SELECT source_url, content_hash FROM jobs").fetchall()
    )

    todo: list[dict] = []
    for r in rows:
        r["description"] = clean(r["description"])
        r["_hash"] = content_hash(r["title"], r["location"], r["description"])
        if existing.get(r["url"]) != r["_hash"]:
            todo.append(r)

    print(f"{len(rows)} in file, {len(existing)} in db, {len(todo)} to embed")
    if not todo:
        print("Nothing to do.")
        return

    vectors = embed_documents([embed_text(r) for r in todo])
    for r, vec in zip(todo, vectors):
        conn.execute(
            """
            INSERT INTO jobs (source_url, source, title, company, location,
                              job_type, rough_level, description, content_hash, embedding)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (source_url) DO UPDATE SET
              title = EXCLUDED.title, company = EXCLUDED.company,
              location = EXCLUDED.location, rough_level = EXCLUDED.rough_level,
              description = EXCLUDED.description,
              content_hash = EXCLUDED.content_hash,
              embedding = EXCLUDED.embedding, updated_at = now()
            """,
            (r["url"], r["source"], r["title"], r["company"], r["location"],
             "full_time", r["type"], r["description"], r["_hash"], vec),
        )
    print(f"Upserted {len(todo)} postings.")


if __name__ == "__main__":
    main()