"""Freeze the experiment pools (10 profiles x 15 candidates). Refuses to overwrite."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.experiment import POOLS  # noqa: E402
from app.retrieval import Profile, search  # noqa: E402
from app.schemas import FormProfile  # noqa: E402

PROFILES = Path(__file__).resolve().parents[2] / "evals" / "profiles.json"
IDS = ["p01_senior_backend_ic", "p02_applied_ml", "p03_platform_sre", "p04_security_engineer",
       "p07_forward_deployed", "p08_data_engineering", "p13_fullstack_general",
       "p14_technical_product", "p15_generalist_tech", "p19_sre_reliability"]
POOL = 15


def main() -> None:
    if POOLS.exists() and "--force" not in sys.argv:
        sys.exit(f"{POOLS.name} exists and is frozen. Use --force only before any experiment run.")
    raw = {p["id"]: p for p in json.loads(PROFILES.read_text(encoding="utf-8"))}
    out = {"pool_size": POOL, "profiles": []}
    for pid in IDS:
        form = {k: v for k, v in raw[pid].items() if k != "id"}
        f = FormProfile(**form)
        prof = Profile(query_text=f.wants_text, location=f.location_pattern(),
                       exclude_terms=f.never_terms, exclude_levels=f.exclude_levels)
        rows = search(prof, limit=POOL, dedupe=False)
        if len(rows) < POOL:
            sys.exit(f"{pid} has only {len(rows)} candidates; replace it in IDS")
        out["profiles"].append({"id": pid, "form": form, "cands": rows})
        print(f"{pid:28} {len(rows)}")
    POOLS.parent.mkdir(parents=True, exist_ok=True)
    POOLS.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    union = {c["id"] for p in out["profiles"] for c in p["cands"]}
    print(f"\nWrote {POOLS}: {len(union)} distinct jobs across the pools")


if __name__ == "__main__":
    main()