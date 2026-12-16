"""Report how often the snippet builder finds a responsibilities section."""
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import get_connection  # noqa: E402
from app.snippets import build_snippet  # noqa: E402

with get_connection() as conn:
    rows = conn.execute("SELECT company, title, description FROM jobs").fetchall()

results = [(c, t, *build_snippet(d)) for c, t, d in rows]
print(Counter(r[3] for r in results))
by_company = Counter(r[0] for r in results if r[3] == "start")
print("Falling back to 'start', by company:", by_company.most_common())

rng = random.Random(7)
for method in ("section", "start"):
    pool = [r for r in results if r[3] == method]
    print(f"\n--- {method}: {len(pool)} ---")
    for company, title, snip, _ in rng.sample(pool, min(3, len(pool))):
        print(f"[{company}] {title[:60]}\n  {snip[:260]}\n")