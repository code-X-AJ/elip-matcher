"""Summarize data/llm_log.jsonl by label, model and reasoning effort. No network."""
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

LOG = Path(__file__).resolve().parents[2] / "data" / "llm_log.jsonl"
rows = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines()
        if line.strip()]

groups: dict = defaultdict(list)
for r in rows:
    groups[(r["label"] or "-", r["model"], r["effort"])].append(r)

print(f"{'label':20}{'effort':9}{'reqs':>5}{'calls':>6}{'hits':>5}{'bad':>4}"
      f"{'tok/req':>9}{'reason':>8}{'p50ms':>8}")
for (label, model, effort), rs in sorted(groups.items()):
    real = [r for r in rs if not r["cached"]]
    by_req: dict = defaultdict(list)
    for r in real:
        by_req[r["rid"]].append(r)
    with_usage = [r for r in real if r["total_tokens"]]
    per_req = [sum(x["total_tokens"] for x in v) for v in by_req.values()]
    print(f"{label[:19]:20}{effort:9}{len({r['rid'] for r in rs}):5}{len(real):6}"
          f"{sum(r['cached'] for r in rs):5}"
          f"{sum(r['status'] not in ('ok', 'cache_hit') for r in rs):4}"
          f"{mean(per_req) if per_req else 0:9.0f}"
          f"{mean(r['reasoning_tokens'] for r in with_usage) if with_usage else 0:8.0f}"
          f"{median(r['latency_ms'] for r in real) if real else 0:8.0f}")