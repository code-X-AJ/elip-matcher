import threading
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.db import get_connection
from app.embeddings import embed_query
from app.matcher import run_match
from app.schemas import FormProfile, MatchResponse

_busy = threading.Lock()  # one match at a time; a second request is rejected


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the embedding model at startup so the first request is not slow."""
    # embed_query("warm up")
    yield


# app = FastAPI(title="Elip Matcher", lifespan=lifespan)
app = FastAPI(title="Elip Matcher")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    with get_connection() as conn:
        version = conn.execute("SELECT version()").fetchone()[0]
        has_vector = conn.execute(
            "SELECT extname FROM pg_extension WHERE extname = 'vector'"
        ).fetchone() is not None
    return {"db": "ok", "pgvector": has_vector, "postgres": version[:40]}


@app.post("/match", response_model=MatchResponse)
def match(form: FormProfile,
          pipeline: Literal["snippet", "cards"] | None = None) -> MatchResponse:
    """Return the top 5 jobs for a form profile, or 429 if a search is running."""
    
    if not _busy.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Another search is running. Try again in a moment.",
            headers={"Retry-After": "15"},
        )
    try:
        result = run_match(form, pipeline)

        print("***************************************************")
        print("pipline: " , result.pipeline)
        print("form: " , result.tokens)
        print("***************************************************")
        
        return result
    finally:
        _busy.release()