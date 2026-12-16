"""Estimate rerank prompt size for different candidate counts and truncations."""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "data" / "postings_v1.json"
rows = json.loads(PATH.read_text(encoding="utf-8"))
lengths = sorted(len(r["description"]) for r in rows)
print(f"{len(rows)} postings, description chars: "
      f"median {lengths[len(lengths)//2]}, "
      f"p90 {lengths[int(len(lengths)*0.9)]}, max {lengths[-1]}")

OVERHEAD = 900          # instructions and profile, in tokens
OUT_PER_JOB = 90        # score, reason, "might not fit", in tokens
print("\nest. tokens per call (chars/4), and calls per 200K-token day")
print("jobs | desc chars | prompt+output | calls/day")
for jobs in (10, 15, 20):
    for chars in (500, 800, 1200):
        used = sum(min(c, chars) for c in lengths[:0]) or 0
        per_job = min(chars, lengths[len(lengths) // 2]) / 4
        total = OVERHEAD + jobs * (per_job + 40 + OUT_PER_JOB)
        print(f"{jobs:4} | {chars:10} | {int(total):13} | {int(200_000 / total):9}")