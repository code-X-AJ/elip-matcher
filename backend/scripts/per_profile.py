"""Per-profile tokens and agreement from runs.jsonl: the table behind the headline numbers."""
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.experiment import read_runs  # noqa: E402
from app.metrics import overlap_at_k  # noqa: E402

REF, ARM = "snippet700", "cards_full"
by = {(r["arm"], r["profile"], r["repeat"]): r for r in read_runs() if not r.get("error")}
rows = []
for p in sorted({k[1] for k in by}):
    a, r1, r2 = by.get((ARM, p, 1)), by.get((REF, p, 1)), by.get((REF, p, 2))
    if not (a and r1 and r2):
        continue
    ref = (r1["tokens"]["total_tokens"] + r2["tokens"]["total_tokens"]) / 2
    rows.append((p, ref, a["tokens"]["total_tokens"],
                 (a["tokens"]["total_tokens"] - ref) / ref * 100,
                 overlap_at_k(a["order"], r1["order"]) * 5,
                 overlap_at_k(r1["order"], r2["order"]) * 5))
print(f"{'profile':26}{'old':>7}{'cards':>7}{'change':>9}{'agree/5':>9}{'old-vs-old/5':>14}")
for p, ref, tok, pct, ag, selfag in sorted(rows, key=lambda x: x[3]):
    print(f"{p:26}{ref:7.0f}{tok:7.0f}{pct:+8.1f}%{ag:9.0f}{selfag:14.0f}")
print(f"\nmedian change {median(r[3] for r in rows):+.1f}% | best {min(r[3] for r in rows):+.1f}% "
      f"| worst {max(r[3] for r in rows):+.1f}%")