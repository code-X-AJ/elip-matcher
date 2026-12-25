"""Estimate prompt shrinkage: rendered cards vs the traditional 700-char JSON job lines."""
import argparse
import json
import sys
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.cards.rerank import render_card  # noqa: E402
from app.cards.schema import PROMPT_VERSION  # noqa: E402
from app.db import get_connection  # noqa: E402
from app.snippets import build_snippet  # noqa: E402

CHARS_PER_TOKEN = 4.55  # measured: 12,688 prompt characters = 2,786 prompt tokens

ap = argparse.ArgumentParser()
ap.add_argument("--baseline-tokens", type=float, default=4184,
                help="mean total tokens per traditional search (see usage_report.py)")
ap.add_argument("--jobs-per-search", type=int, default=15)
a = ap.parse_args()

with get_connection() as conn:
    rows = conn.execute(
        "SELECT j.id, j.title, j.company, j.rough_level, j.description, c.card "
        "FROM jobs j JOIN job_cards c ON c.job_id = j.id WHERE c.prompt_version = %s",
        (PROMPT_VERSION,)).fetchall()
if not rows:
    sys.exit("No cards yet. Run build_cards.py --trial 10 first.")

trad, full, lean = [], [], []
for jid, title, company, level, desc, card in rows:
    job = {"id": jid, "title": title, "company": company, "rough_level": level}
    trad.append(len(json.dumps({"id": jid, "title": title, "company": company,
                                "level_hint": level, "snippet": build_snippet(desc, 700)[0]},
                               ensure_ascii=False)))
    full.append(len(render_card(job, card, "full")[0]))
    lean.append(len(render_card(job, card, "lean")[0]))

print(f"{len(rows)} cards\n")
print(f"{'format':14}{'chars/job':>10}{'~tokens/job':>12}{'vs traditional':>16}{'saved/search':>14}{'% of baseline':>15}")
for name, sizes in (("traditional", trad), ("cards_full", full), ("cards_lean", lean)):
    m = mean(sizes)
    saved = (mean(trad) - m) * a.jobs_per_search / CHARS_PER_TOKEN
    print(f"{name:14}{m:10.0f}{m / CHARS_PER_TOKEN:12.0f}{m / mean(trad):15.0%}"
          f"{saved:14.0f}{saved / a.baseline_tokens:15.1%}")
print("\nThis counts job text only. Completion and reasoning tokens are not changed by it,")
print("and evidence IDs save a little output. Confirm with compare_modes.py.")