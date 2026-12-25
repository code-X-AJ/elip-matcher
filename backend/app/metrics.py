"""Measurement helpers: LLM log meter, agreement metrics, bootstrap CI, accept rule."""
import json
import math
import random
from statistics import mean

from app import llm


class Meter:
    """Collects the LLM log records written while the block is open."""

    def __init__(self) -> None:
        self.records: list[dict] = []
        self._offset = 0

    def __enter__(self) -> "Meter":
        path = llm.LOG_PATH
        self._offset = path.stat().st_size if path.exists() else 0
        self.records = []
        return self

    def __exit__(self, *exc) -> bool:
        path = llm.LOG_PATH
        if path.exists():
            with path.open("rb") as f:
                f.seek(self._offset)
                text = f.read().decode("utf-8", errors="replace")
            self.records = [json.loads(x) for x in text.splitlines() if x.strip()]
        return False

    def _sum(self, key: str) -> int:
        return sum(r.get(key, 0) for r in self.records if not r.get("cached"))

    @property
    def total_tokens(self) -> int:
        return self._sum("total_tokens")

    def summary(self) -> dict:
        real = [r for r in self.records if not r.get("cached")]
        return {
            "prompt_tokens": self._sum("prompt_tokens"),
            "completion_tokens": self._sum("completion_tokens"),
            "reasoning_tokens": self._sum("reasoning_tokens"),
            "total_tokens": self._sum("total_tokens"),
            "attempts": len(real),
            "cache_hits": len(self.records) - len(real),
            "latency_ms": sum(r.get("latency_ms", 0) for r in real),
            "statuses": [r.get("status") for r in real],
        }


def overlap_at_k(a: list[int], b: list[int], k: int = 5) -> float:
    """Share of the top k that two rankings have in common."""
    return len(set(a[:k]) & set(b[:k])) / k


def kendall_tau(a: list[int], b: list[int]) -> float:
    """Rank correlation over the items both orders contain (1 = same order, -1 = reversed)."""
    in_b = set(b)
    common = [x for x in a if x in in_b]
    pos = {x: i for i, x in enumerate(b)}
    c = d = 0
    for i in range(len(common)):
        for j in range(i + 1, len(common)):
            if pos[common[i]] < pos[common[j]]:
                c += 1
            else:
                d += 1
    return (c - d) / (c + d) if c + d else 1.0


def bootstrap_ci(values, n_boot: int = 2000, seed: int = 0, alpha: float = 0.05):
    """Return (mean, low, high) from a percentile bootstrap over the values."""
    vals = list(values)
    if not vals:
        return math.nan, math.nan, math.nan
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(vals, k=len(vals))) for _ in range(n_boot))
    lo = means[int(alpha / 2 * n_boot)]
    hi = means[min(n_boot - 1, int((1 - alpha / 2) * n_boot))]
    return mean(vals), lo, hi


def accept_rule(arm_tokens, ref_tokens, arm_overlap, ref_self_overlap,
                tolerance_jobs: int = 1, k: int = 5) -> dict:
    """Keep a change only if tokens fall and agreement is within tolerance of the reference's self-agreement."""
    t_arm, t_ref = mean(arm_tokens), mean(ref_tokens)
    o_arm, o_ref = mean(arm_overlap), mean(ref_self_overlap)
    fewer = t_arm < t_ref
    agree = o_arm >= o_ref - tolerance_jobs / k - 1e-9
    return {"tokens_change_pct": (t_arm - t_ref) / t_ref * 100, "fewer_tokens": fewer,
            "arm_overlap": o_arm, "ref_self_overlap": o_ref,
            "agreement_ok": agree, "accept": fewer and agree}


def breakeven(build_tokens: float, saved_per_search: float) -> int | None:
    """Searches needed before the saving repays the build cost, or None if there is no saving."""
    return None if saved_per_search <= 0 else math.ceil(build_tokens / saved_per_search)