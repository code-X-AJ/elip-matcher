"""Run each arm on the frozen pools; append results to data/experiments/runs.jsonl."""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app import config  # noqa: E402
from app.cards import store  # noqa: E402
from app.cards.rerank import rerank_cards  # noqa: E402
from app.db import get_connection  # noqa: E402
from app.experiment import append_run, load_pools, read_runs  # noqa: E402
from app.llm import LLMError  # noqa: E402
from app.metrics import Meter  # noqa: E402
from app.rerank import RerankError, fetch_descriptions, rerank  # noqa: E402

REF = "snippet700"


def run_arm(name: str, form: dict, cands: list[dict], descs: dict, cards: dict,
            sentences: dict, label: str):
    wants = form["wants_text"]
    if name.startswith("snippet"):
        return rerank(wants, cands, descs, 5, label=label, use_cache=False,
                      snippet_chars=int(name[len("snippet"):]))
    if name in ("cards_full", "cards_lean"):
        missing = [c["id"] for c in cands if c["id"] not in cards]
        if missing:
            raise RuntimeError(f"{len(missing)} candidates have no card")
        return rerank_cards(wants, cands, cards, sentences, 5, label=label,
                            use_cache=False, profile=name.split("_")[1])
    raise ValueError(f"unknown arm {name}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="snippet700,snippet400,cards_full,cards_lean",
                    help="comma list; add @low or @medium for reasoning effort, e.g. snippet700@low")
    ap.add_argument("--ref-repeats", type=int, default=2)
    ap.add_argument("--model", default="openai/gpt-oss-120b")
    ap.add_argument("--max-fail", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    arms = [x.strip() for x in a.arms.split(",") if x.strip()]
    if REF not in arms:
        arms.insert(0, REF)

    config.LLM_PROVIDER = "groq"
    config.GROQ_MODEL = a.model
    config.GROQ_RPM = 1
    config.MAX_THROTTLE_WAIT = 120.0
    config.RETRY_MAX_WAIT = 120.0

    pools = load_pools()
    done = {(r["arm"], r["profile"], r["repeat"]) for r in read_runs() if not r.get("error")}
    plan = {p["id"]: [(s, rep) for s in arms
                      for rep in range(1, (a.ref_repeats if s == REF else 1) + 1)
                      if (s, p["id"], rep) not in done] for p in pools["profiles"]}
    remaining = sum(len(v) for v in plan.values())
    print(f"{remaining} runs remaining (about {remaining} minutes at one call a minute)")
    if a.dry_run or not remaining:
        return

    fails = 0
    with get_connection() as conn:
        for p in pools["profiles"]:
            todo = plan[p["id"]]
            if not todo:
                continue
            cands = p["cands"]
            ids = [c["id"] for c in cands]
            descs = fetch_descriptions(ids)
            cards = store.get_cards(conn, ids)
            sentences = store.get_sentences(conn, ids)
            for spec, rep in todo:
                name, _, effort = spec.partition("@")
                config.GROQ_REASONING_EFFORT = effort
                res, error = None, None
                with Meter() as meter:
                    try:
                        res = run_arm(name, p["form"], cands, descs, cards, sentences,
                                      f"exp:{spec}")
                    except (LLMError, RerankError, RuntimeError) as exc:
                        error = " ".join(str(exc).split())[:200]
                rec = {"ts": round(time.time()), "arm": spec, "profile": p["id"],
                       "repeat": rep, "model": a.model, "error": error,
                       "tokens": meter.summary(),
                       "order": res.order if res else [], "repaired": bool(res and res.repaired),
                       "top": [{"id": m.id, "score": m.score, "verified": m.quote_verified}
                               for m in res.top] if res else []}
                append_run(rec)
                t = rec["tokens"]
                print(f"{p['id']:26} {spec:16} r{rep} "
                      f"{'ERROR ' + error if error else str(t['total_tokens']) + ' tokens'}")
                fails = fails + 1 if error else 0
                if fails >= a.max_fail:
                    print("Stopping after repeated errors (daily limit?). Re-run later; "
                          "finished runs are kept.")
                    return


if __name__ == "__main__":
    main()