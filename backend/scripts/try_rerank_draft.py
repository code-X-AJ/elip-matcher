"""Draft: one rerank call with 15 real candidates, to measure token use."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import llm  # noqa: E402
from app.db import get_connection  # noqa: E402
from app.retrieval import Profile, search  # noqa: E402
from app.snippets import build_snippet  # noqa: E402

profile = Profile(
    query_text="applied machine learning or LLM engineering, shipping AI features to production",
    location="india|bengaluru|bangalore",
    exclude_terms=["sales"],
)
cands = search(profile, limit=15)
ids = [c["id"] for c in cands]
with get_connection() as conn:
    desc = dict(conn.execute(
        "SELECT id, description FROM jobs WHERE id = ANY(%s)", (ids,)).fetchall())

jobs = [{
    "id": c["id"], "title": c["title"], "company": c["company"],
    "level_hint": c["rough_level"], "snippet": build_snippet(desc[c["id"]])[0],
} for c in cands]

system = (
    "You rank job postings for a candidate. Use only the text given. "
    'Return JSON: {"ranked": [{"id": int, "score": 0-10, "reason": "one sentence"}]} '
    "for every job, best first."
)
user = json.dumps({"candidate_wants": profile.query_text, "jobs": jobs})

out = llm.complete_json(system, user, use_cache=False)
print(json.dumps(out, indent=1)[:1800])
print("\nusage:", llm.last_usage)
print("jobs sent:", len(jobs), "| prompt chars:", len(system) + len(user))