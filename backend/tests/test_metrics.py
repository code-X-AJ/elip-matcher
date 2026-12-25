import json

from app import llm
from app.metrics import (Meter, accept_rule, bootstrap_ci, breakeven, kendall_tau,
                         overlap_at_k)


def test_meter_counts_only_new_uncached_records(tmp_path, monkeypatch) -> None:
    log = tmp_path / "log.jsonl"
    log.write_text(json.dumps({"total_tokens": 999, "cached": False}) + "\n", encoding="utf-8")
    monkeypatch.setattr(llm, "LOG_PATH", log)
    with Meter() as m:
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"total_tokens": 100, "prompt_tokens": 70, "completion_tokens": 30,
                                "reasoning_tokens": 10, "cached": False, "latency_ms": 500,
                                "status": "ok"}) + "\n")
            f.write(json.dumps({"total_tokens": 0, "cached": True, "status": "cache_hit"}) + "\n")
    s = m.summary()
    assert s["total_tokens"] == 100 and s["attempts"] == 1
    assert s["cache_hits"] == 1 and s["latency_ms"] == 500 and s["reasoning_tokens"] == 10


def test_meter_without_a_log_file(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(llm, "LOG_PATH", tmp_path / "missing.jsonl")
    with Meter() as m:
        pass
    assert m.summary()["total_tokens"] == 0 and m.summary()["attempts"] == 0


def test_overlap_and_tau() -> None:
    a = [1, 2, 3, 4, 5, 6]
    assert overlap_at_k(a, [1, 2, 3, 4, 9, 8]) == 0.8
    assert overlap_at_k(a, a) == 1.0
    assert kendall_tau(a, a) == 1.0 and kendall_tau(a, a[::-1]) == -1.0


def test_bootstrap_is_deterministic_and_handles_edges() -> None:
    assert bootstrap_ci([5, 5, 5]) == (5, 5, 5)
    assert bootstrap_ci([1, 2, 3, 4]) == bootstrap_ci([1, 2, 3, 4])
    lo, hi = bootstrap_ci([1, 2, 3, 4])[1:]
    assert 1 <= lo <= hi <= 4
    assert bootstrap_ci([])[0] != bootstrap_ci([])[0]  # nan


def test_accept_rule() -> None:
    ok = accept_rule([80, 90], [100, 100], [0.8, 0.8], [0.9, 0.9])
    assert ok["accept"] and ok["tokens_change_pct"] == -15
    assert not accept_rule([80], [100], [0.4], [0.9])["accept"]      # agreement dropped
    assert not accept_rule([110], [100], [0.9], [0.9])["accept"]     # more tokens


def test_breakeven() -> None:
    assert breakeven(1000, 100) == 10 and breakeven(1001, 100) == 11
    assert breakeven(1000, 0) is None and breakeven(1000, -5) is None