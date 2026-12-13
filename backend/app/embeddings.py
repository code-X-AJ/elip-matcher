"""Local embedding model wrapper (bge-small-en-v1.5, 384 dimensions)."""
from functools import lru_cache

from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    """Load the model once per process."""
    return SentenceTransformer(MODEL_NAME)


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Embed job postings. Vectors are normalized for cosine distance."""
    vecs = _model().encode(texts, normalize_embeddings=True, batch_size=32)
    return [v.tolist() for v in vecs]


def embed_query(text: str) -> list[float]:
    """Embed a profile query. bge models expect a prefix on queries only."""
    vec = _model().encode(QUERY_PREFIX + text, normalize_embeddings=True)
    return vec.tolist()