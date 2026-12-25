"""Summarize data/experiments/runs.jsonl: tokens, agreement with the reference, accept rule."""
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.db import get_connection  # noqa: E402
from app.experiment import EXP_DIR, load_pools, pool_job_ids, read_runs  # noqa: E402
from app.metrics import accept_rule, bootstrap_ci, breakeven, kendall_tau, overlap_at_k  # noqa: E402

REF = "snippet700"
lines: list[str] = []


def out(s: str = "") -> None:
    print(s)
    lines.append(s)


runs = read_runs()
ok = [r for r in runs if not r.get("error")]
by = {(r["arm"], r["profile"], r["repeat"]): r for r in ok}
profiles = sorted({r["profile"] for r in ok})
errors = Counter(r["arm"] for r in runs if r.get("error"))
arms = sorted({r["arm"] for r in runs} - {REF})


def tok(r: dict, key: str = "total_tokens") -> float:
    return r["tokens"][key]


ref_tokens = {p: mean(tok(by[(REF, p, k)]) for k in (1, 2) if (REF, p, k) in by)
              for p in profiles if (REF, p, 1) in by}
ref_self = [overlap_at_k(by[(REF, p, 1)]["order"], by[(REF, p, 2)]["order"])
            for p in profiles if (REF, p, 1) in by and (REF, p, 2) in by]
if not ref_self:
    sys.exit("Need at least one profile with two reference runs (snippet700 repeats 1 and 2).")


def verified_rate(arm: str) -> float:
    items = [t for r in ok if r["arm"] == arm for t in r["top"]]
    return sum(t["verified"] for t in items) / len(items) if items else float("nan")


out("# Experiment report")
out(f"\nProfiles with a reference run: {len(ref_tokens)}. Reference = {REF}, "
    f"self-agreement top-5 overlap = {mean(ref_self):.2f} over {len(ref_self)} profiles.")
out("Agreement with the reference is not correctness. Cards are scored against the old "
    "system's top 5, not against a human judgment of which jobs are best.\n")
out("| arm | n | tokens/search | change vs ref (95% CI) | prompt | completion | reasoning "
    "| latency s | overlap@5 | tau | evidence verified | errors | accept |")
out("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
rows = [(REF, [p for p in profiles if (REF, p, 1) in by])] + [
    (a, [p for p in profiles if (a, p, 1) in by and p in ref_tokens]) for a in arms]
summary = {}
for arm, ps in rows:
    if not ps:
        continue
    tokens = [tok(by[(arm, p, 1)]) for p in ps]
    pct = [(tok(by[(arm, p, 1)]) - ref_tokens[p]) / ref_tokens[p] * 100 for p in ps if p in ref_tokens]
    ov = [overlap_at_k(by[(arm, p, 1)]["order"], by[(REF, p, 1)]["order"]) for p in ps]
    tau = [kendall_tau(by[(arm, p, 1)]["order"], by[(REF, p, 1)]["order"]) for p in ps]
    
    if arm == REF:
        ov = ref_self
        tau = [kendall_tau(by[(REF, p, 1)]["order"], by[(REF, p, 2)]["order"])
               for p in ps if (REF, p, 2) in by] or [1.0]
               
    m, lo, hi = bootstrap_ci(pct)
    verdict = ""
    if arm != REF:
        res = accept_rule(tokens, [ref_tokens[p] for p in ps], ov, ref_self)
        verdict = "yes" if res["accept"] else "no"
        summary[arm] = [ref_tokens[p] - tok(by[(arm, p, 1)]) for p in ps]
    out(f"| {arm} | {len(ps)} | {mean(tokens):.0f} | {m:+.1f}% ({lo:+.1f} to {hi:+.1f}) "
        f"| {mean(tok(by[(arm, p, 1)], 'prompt_tokens') for p in ps):.0f} "
        f"| {mean(tok(by[(arm, p, 1)], 'completion_tokens') for p in ps):.0f} "
        f"| {mean(tok(by[(arm, p, 1)], 'reasoning_tokens') for p in ps):.0f} "
        f"| {mean(by[(arm, p, 1)]['tokens']['latency_ms'] for p in ps) / 1000:.1f} "
        f"| {mean(ov):.2f} | {mean(tau):.2f} | {verified_rate(arm):.0%} "
        f"| {errors.get(arm, 0)} | {verdict} |")

out("\nAccept rule (fixed before running): keep an arm only if mean tokens fall AND its "
    "top-5 overlap with the reference is within one job (0.20) of the reference's own "
    "repeat-run overlap.")

ids = pool_job_ids(load_pools())
with get_connection() as conn:
    build_tokens, n_cards, avg_bytes = conn.execute(
        "SELECT coalesce(sum(build_total_tokens), 0), count(*), "
        "coalesce(avg(pg_column_size(card)), 0) FROM job_cards WHERE job_id = ANY(%s)",
        (ids,)).fetchone()
out(f"\n## Card build cost\n{n_cards} cards cover the pooled jobs; build tokens {build_tokens:,}; "
    f"mean stored card {float(avg_bytes):.0f} bytes.")
for arm in (a for a in summary if a.startswith("cards")):
    saved = mean(summary[arm])
    be = breakeven(build_tokens, saved)
    out(f"- {arm}: saves {saved:.0f} tokens per search; "
        + (f"pays back after about {be:,} searches." if be else "no saving, so it never pays back."))

EXP_DIR.mkdir(parents=True, exist_ok=True)
(EXP_DIR / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nSaved {EXP_DIR / 'report.md'}")