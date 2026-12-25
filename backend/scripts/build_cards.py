"""Build cards for the pooled jobs. Resumable. Run --trial 10 first, then --all."""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app import config  # noqa: E402
from app.cards.build import build_card_for_job  # noqa: E402
from app.db import get_connection  # noqa: E402
from app.experiment import load_pools, pool_job_ids  # noqa: E402

POSTINGS = Path(__file__).resolve().parents[2] / "data" / "postings_v1.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trial", type=int, default=0, help="build N random pooled jobs")
    ap.add_argument("--all", action="store_true", help="build every pooled job")
    ap.add_argument("--model", default="openai/gpt-oss-20b")
    ap.add_argument("--effort", default="low", help="low, medium, high or default")
    ap.add_argument("--rpm", type=int, default=3)
    ap.add_argument("--max-fail", type=int, default=3)
    ap.add_argument("--rebuild", action="store_true", help="ignore existing cards")
    args = ap.parse_args()
    if not args.trial and not args.all:
        ap.error("use --trial N or --all")

    config.LLM_PROVIDER = "groq"
    config.GROQ_MODEL = args.model
    config.GROQ_REASONING_EFFORT = "" if args.effort == "default" else args.effort
    config.GROQ_RPM = args.rpm
    config.MAX_THROTTLE_WAIT = 120.0
    config.RETRY_MAX_WAIT = 120.0

    ids = pool_job_ids(load_pools())
    if args.trial:
        ids = random.Random(7).sample(ids, min(args.trial, len(ids)))
    texts = {p["url"]: p["description"]
             for p in json.loads(POSTINGS.read_text(encoding="utf-8"))}
    built = skipped = failed = streak = tokens = 0
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, source_url, title, company, location FROM jobs WHERE id = ANY(%s)",
            (ids,)).fetchall()
        jobs = {r[0]: {"id": r[0], "url": r[1], "title": r[2], "company": r[3],
                       "location": r[4]} for r in rows}
        for jid in ids:
            job = jobs[jid]
            text = texts.get(job["url"])
            if text is None:
                print(f"{jid:5} no text in postings file")
                continue
            status, info = build_card_for_job(conn, job, text, force=args.rebuild)
            print(f"{jid:5} {status:8} {job['title'][:48]:48} {info}")
            if status == "built":
                built, streak, tokens = built + 1, 0, tokens + info["tokens"]
            elif status == "skipped":
                skipped, streak = skipped + 1, 0
            else:
                failed, streak = failed + 1, streak + 1
                if streak >= args.max_fail:
                    print("Stopping after repeated failures (daily limit?). Re-run later; "
                          "finished cards are kept.")
                    print("Stopping after repeated failures. If the errors say 'Groq request "
                          "failed', check your internet connection; if they mention limits, wait "
                          "for the daily reset. Re-run later; finished cards are kept.")                    
                    break
        have = conn.execute(
            "SELECT count(*) FROM job_cards WHERE job_id = ANY(%s)",
            (sorted(pool_job_ids(load_pools())),)).fetchone()[0]
    print(f"\nbuilt {built}, skipped {skipped}, failed {failed}; tokens spent {tokens:,}")
    print(f"cards now cover {have} of {len(pool_job_ids(load_pools()))} pooled jobs")


if __name__ == "__main__":
    main()