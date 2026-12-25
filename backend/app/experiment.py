"""Paths and helpers for the frozen pools and the append-only run log."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXP_DIR = ROOT / "data" / "experiments"
POOLS = EXP_DIR / "pools_v1.json"
RUNS = EXP_DIR / "runs.jsonl"


def load_pools() -> dict:
    return json.loads(POOLS.read_text(encoding="utf-8"))


def pool_job_ids(pools: dict) -> list[int]:
    return sorted({c["id"] for p in pools["profiles"] for c in p["cands"]})


def read_runs() -> list[dict]:
    if not RUNS.exists():
        return []
    return [json.loads(x) for x in RUNS.read_text(encoding="utf-8").splitlines() if x.strip()]


def append_run(rec: dict) -> None:
    EXP_DIR.mkdir(parents=True, exist_ok=True)
    with RUNS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")