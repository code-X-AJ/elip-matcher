"""Hybrid retrieval: SQL hard filters, then vector ranking."""
import re
from dataclasses import dataclass, field

from app.db import get_connection
from app.embeddings import embed_query


@dataclass
class Profile:
    """A user profile produced by intake (hand-written for now)."""
    query_text: str                      # what the person wants, in plain words
    location: str = ""                   # regex, e.g. "bengaluru|bangalore"; empty means any
    exclude_terms: list[str] = field(default_factory=list)   # hard never-takes (whole words)
    exclude_levels: list[str] = field(default_factory=list)  # only if the person states it


_SEGMENTS = "unnest(string_to_array(location, ';')) AS seg"
_SEG_OK = (
    "seg ~* ('\\m(' || %(loc)s || ')\\M') "
    "OR lower(btrim(seg)) IN ('remote', 'anywhere')"
)

DEDUPE_KEY = "company, lower(title)"


def search(profile: Profile, limit: int = 50, dedupe: bool = True) -> list[dict]:
    """Return up to `limit` jobs, filtered in SQL, ranked by cosine similarity.

    A job passes the location filter if at least one ';'-separated segment of
    its location matches the profile pattern or is exactly remote/anywhere.
    With dedupe, postings sharing DEDUPE_KEY collapse to the best-matching row
    that passed the filters.
    """
    params: dict = {"qvec": embed_query(profile.query_text), "limit": limit}
    where = ["TRUE"]
    matched = "NULL"

    if profile.location:
        params["loc"] = profile.location
        where.append(f"EXISTS (SELECT 1 FROM {_SEGMENTS} WHERE {_SEG_OK})")
        matched = f"(SELECT btrim(seg) FROM {_SEGMENTS} WHERE {_SEG_OK} LIMIT 1)"

    for i, term in enumerate(profile.exclude_terms):
        params[f"t{i}"] = r"\m" + re.escape(term) + r"\M"
        where.append(f"title !~* %(t{i})s AND description !~* %(t{i})s")

    if profile.exclude_levels:
        params["lv"] = profile.exclude_levels
        where.append("COALESCE(rough_level, '') <> ALL(%(lv)s)")

    distinct = f"DISTINCT ON ({DEDUPE_KEY})" if dedupe else ""
    order_inner = (f"{DEDUPE_KEY}, embedding <=> %(qvec)s::vector"
                   if dedupe else "embedding <=> %(qvec)s::vector")
    sql = f"""
        SELECT id, title, company, location, rough_level, source_url,
               matched_location, 1 - dist AS similarity
        FROM (
            SELECT {distinct} id, title, company, location, rough_level, source_url,
                   {matched} AS matched_location,
                   embedding <=> %(qvec)s::vector AS dist
            FROM jobs
            WHERE {' AND '.join(where)}
            ORDER BY {order_inner}
        ) d
        ORDER BY dist
        LIMIT %(limit)s
    """
    cols = ["id", "title", "company", "location", "rough_level", "url",
            "matched_location", "similarity"]
    with get_connection() as conn:
        return [dict(zip(cols, row)) for row in conn.execute(sql, params).fetchall()]
    """Return up to `limit` jobs, filtered in SQL, ranked by cosine similarity.

    A job passes the location filter if at least one ';'-separated segment of
    its location matches the profile pattern or is exactly remote/anywhere.
    """
    params: dict = {"qvec": embed_query(profile.query_text), "limit": limit}
    where = ["TRUE"]
    matched = "NULL"

    if profile.location:
        params["loc"] = profile.location
        where.append(f"EXISTS (SELECT 1 FROM {_SEGMENTS} WHERE {_SEG_OK})")
        matched = f"(SELECT btrim(seg) FROM {_SEGMENTS} WHERE {_SEG_OK} LIMIT 1)"

    for i, term in enumerate(profile.exclude_terms):
        params[f"t{i}"] = r"\m" + re.escape(term) + r"\M"
        where.append(f"title !~* %(t{i})s AND description !~* %(t{i})s")

    if profile.exclude_levels:
        params["lv"] = profile.exclude_levels
        where.append("COALESCE(rough_level, '') <> ALL(%(lv)s)")

    sql = f"""
        SELECT id, title, company, location, rough_level, source_url,
               {matched} AS matched_location,
               1 - (embedding <=> %(qvec)s::vector) AS similarity
        FROM jobs
        WHERE {' AND '.join(where)}
        ORDER BY embedding <=> %(qvec)s::vector
        LIMIT %(limit)s
    """
    cols = ["id", "title", "company", "location", "rough_level", "url",
            "matched_location", "similarity"]
    with get_connection() as conn:
        return [dict(zip(cols, row)) for row in conn.execute(sql, params).fetchall()]