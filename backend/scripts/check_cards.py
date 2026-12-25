"""Hand-check card facts. --sample writes a CSV to fill in (verdict 1 or 0); --score reads it."""
import argparse
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.cards import store  # noqa: E402
from app.cards.schema import PROMPT_VERSION  # noqa: E402
from app.db import get_connection  # noqa: E402
from app.experiment import EXP_DIR  # noqa: E402

CSV_PATH = EXP_DIR / "cards_review.csv"
FIELDS = ["job_id", "title", "fact_kind", "fact", "cited_sentences", "verdict"]
PER_CARD = 3
BAD_CARD_LIMIT = 0.20


def facts_of(card: dict):
    yield "role", card["role"]["text"], card["role"]["ev"]
    if card["level_ev"]:
        yield "level", card["level"], card["level_ev"]
    for i, r in enumerate(card["responsibilities"], 1):
        yield f"responsibility {i}", r["text"], r["ev"]
    if card["skills"] and card["skills_ev"]:
        yield "skills", ", ".join(card["skills"]), card["skills_ev"]
    for k, w in card["work"].items():
        if w["value"] != "not_stated":
            yield f"work {k}", w["value"], w["ev"]


def sample(n_cards: int, seed: int, force: bool) -> None:
    if CSV_PATH.exists() and not force:
        sys.exit(f"{CSV_PATH.name} exists (your verdicts?). Use --force to overwrite.")
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT c.job_id, j.title, c.card FROM job_cards c JOIN jobs j ON j.id = c.job_id "
            "WHERE c.prompt_version = %s ORDER BY c.job_id", (PROMPT_VERSION,)).fetchall()
        rng = random.Random(seed)
        picked = rng.sample(rows, min(n_cards, len(rows)))
        sents = store.get_sentences(conn, [r[0] for r in picked])
    out = []
    for job_id, title, card in picked:
        facts = list(facts_of(card))
        for kind, text, ev in rng.sample(facts, min(PER_CARD, len(facts))):
            cited = " || ".join(f"[{i}] {sents[job_id].get(i, '?')}" for i in ev)
            out.append({"job_id": job_id, "title": title, "fact_kind": kind, "fact": text,
                        "cited_sentences": cited, "verdict": ""})
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)
    print(f"Wrote {len(out)} facts from {len(picked)} cards to {CSV_PATH}")
    print("Put 1 in the verdict column if the cited sentences support the fact, else 0.")


def score() -> None:
    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    blank = [r for r in rows if r["verdict"].strip() not in ("0", "1")]
    if blank:
        sys.exit(f"{len(blank)} rows still need a 1 or 0 verdict")
    bad_facts = [r for r in rows if r["verdict"].strip() == "0"]
    cards = {r["job_id"] for r in rows}
    bad_cards = {r["job_id"] for r in bad_facts}
    print(f"{len(rows)} facts checked, {len(bad_facts)} unsupported")
    print(f"{len(bad_cards)} of {len(cards)} cards have at least one unsupported fact")
    verdict = "switch to openai/gpt-oss-120b (rebuild with --rebuild)" \
        if len(bad_cards) / len(cards) > BAD_CARD_LIMIT else "keep this model"
    print(f"Rule: more than {BAD_CARD_LIMIT:.0%} of cards with an error means switch -> {verdict}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, metavar="N_CARDS")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.sample:
        sample(a.sample, a.seed, a.force)
    elif a.score:
        score()
    else:
        ap.error("use --sample N or --score")