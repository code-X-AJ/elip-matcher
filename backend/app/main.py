from fastapi import FastAPI
from app.db import get_connection

app = FastAPI(title="Elip Matcher")


@app.get("/health")
def health():
    with get_connection() as conn:
        version = conn.execute("SELECT version()").fetchone()[0]
        has_vector = conn.execute(
            "SELECT extname FROM pg_extension WHERE extname = 'vector'"
        ).fetchone() is not None
    return {"db": "ok", "pgvector": has_vector, "postgres": version[:40]}