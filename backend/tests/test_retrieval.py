import re
from dataclasses import replace

from app.db import get_connection
from app.retrieval import Profile, search

MANAGER = re.compile(r"\bmanager\b", re.IGNORECASE)


def _descriptions(ids: list[int]) -> dict[int, str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, description FROM jobs WHERE id = ANY(%s)", (ids,)
        ).fetchall()
    return dict(rows)


def test_never_take_term_never_appears() -> None:
    base = Profile(
        query_text="engineering manager leading a team of engineers",
        location="india|bengaluru|bangalore",
    )
    # Precondition: without the exclusion, manager roles do come back.
    unfiltered = search(base, limit=300)
    assert any(MANAGER.search(r["title"]) for r in unfiltered)

    filtered = search(replace(base, exclude_terms=["manager"]), limit=300)
    assert filtered
    desc = _descriptions([r["id"] for r in filtered])
    for r in filtered:
        assert not MANAGER.search(r["title"]), r["title"]
        assert not MANAGER.search(desc[r["id"]]), r["title"]


def test_every_result_has_a_valid_location_segment() -> None:
    prof = Profile(query_text="software engineer", location="bengaluru|bangalore")
    results = search(prof, limit=300)
    assert results
    pattern = re.compile(rf"\b({prof.location})\b", re.IGNORECASE)
    for r in results:
        segments = [s.strip().lower() for s in r["location"].split(";")]
        assert any(pattern.search(s) or s in {"remote", "anywhere"} for s in segments)
        assert r["matched_location"]
        
def test_india_pattern_does_not_match_indiana() -> None:
    prof = Profile(query_text="forward deployed engineer", location="india")
    results = search(prof, limit=300)
    assert results
    for r in results:
        assert "indiana" not in (r["matched_location"] or "").lower(), r["title"]
        assert re.search(r"\bindia\b", r["matched_location"] or "", re.IGNORECASE) \
            or (r["matched_location"] or "").strip().lower() in {"remote", "anywhere"}
            
            
def test_dedupe_removes_repeated_company_titles() -> None:
    prof = Profile(query_text="forward deployed engineer", location="india")
    keys = [(r["company"], r["title"].lower()) for r in search(prof, limit=300)]
    assert len(keys) == len(set(keys))
    assert len(search(prof, limit=300, dedupe=False)) >= len(keys)