"""For each eval profile, show how many jobs survive each filter. No LLM calls."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval import Profile, search  # noqa: E402
from app.schemas import FormProfile  # noqa: E402

PATH = Path(__file__).resolve().parents[2] / "evals" / "profiles.json"
print(f"{'profile':28} {'loc':>4} {'+terms':>6} {'+levels':>7} {'dedup':>5}")
for raw in json.loads(PATH.read_text(encoding="utf-8")):
    f = FormProfile(**{k: v for k, v in raw.items() if k != "id"})
    base = {"query_text": f.wants_text, "location": f.location_pattern()}
    n_loc = len(search(Profile(**base), limit=500, dedupe=False))
    n_terms = len(search(Profile(**base, exclude_terms=f.never_terms),
                         limit=500, dedupe=False))
    full = Profile(**base, exclude_terms=f.never_terms,
                   exclude_levels=f.exclude_levels)
    n_lv = len(search(full, limit=500, dedupe=False))
    n_dd = len(search(full, limit=500, dedupe=True))
    flag = "  <-- under 15" if n_dd < 15 else ""
    print(f"{raw['id']:28} {n_loc:4} {n_terms:6} {n_lv:7} {n_dd:5}{flag}")