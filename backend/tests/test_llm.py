import json
import time

import pytest

from app import llm


class FakeResp:
    def __init__(self, status=200, content='{"ok": true}', headers=None):
        self.status_code = status
        self._content = content
        self.text = content
        self.headers = headers or {}

    def json(self):
        if self.status_code != 200:
            return json.loads(self._content)
        usage = {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120,
                 "completion_tokens_details": {"reasoning_tokens": 5}}
        return {"choices": [{"message": {"content": self._content}}], "usage": usage}

@pytest.fixture
def sleeps(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(llm, "LOG_PATH", tmp_path / "log.jsonl")
    monkeypatch.setattr(llm, "_last_call", float("-inf"))
    for name, value in [("LLM_PROVIDER", "groq"), ("GROQ_API_KEY", "test"),
                        ("GROQ_RPM", 1), ("MAX_THROTTLE_WAIT", 15.0),
                        ("RETRY_MAX_WAIT", 75.0), ("GROQ_REASONING_EFFORT", "")]:
        monkeypatch.setattr(llm.config, name, value)
    recorded: list[float] = []
    monkeypatch.setattr(llm.time, "sleep", recorded.append)
    return recorded


def _script(monkeypatch, responses):
    calls: list[dict] = []
    queue = iter(responses)

    def fake_post(url, json=None, headers=None, timeout=None):
        calls.append(json)
        return next(queue)

    monkeypatch.setattr(llm.requests, "post", fake_post)
    return calls


def need_ok(data: dict) -> None:
    if "ok" not in data:
        raise ValueError("missing ok")


def test_invalid_output_is_never_cached(sleeps, monkeypatch) -> None:
    calls = _script(monkeypatch, [FakeResp(content='{"bad": 1}'), FakeResp()])
    assert llm.complete_json("sys", "user", validate=need_ok) == {"ok": True}
    assert len(calls) == 2
    assert "previous output was invalid" in calls[1]["messages"][1]["content"]
    assert llm.complete_json("sys", "user", validate=need_ok) == {"ok": True}
    assert len(calls) == 2  # second search came from the cache


def test_two_invalid_outputs_raise_and_cache_nothing(sleeps, monkeypatch) -> None:
    _script(monkeypatch, [FakeResp(content='{"bad": 1}'), FakeResp(content='{"bad": 2}')])
    with pytest.raises(llm.LLMError):
        llm.complete_json("sys", "user", validate=need_ok)
    assert not llm.CACHE_DIR.exists() or not list(llm.CACHE_DIR.glob("*.json"))


def test_retry_waits_out_the_rate_window(sleeps, monkeypatch) -> None:
    calls = _script(monkeypatch, [FakeResp(content='{"bad": 1}'), FakeResp()])
    assert llm.complete_json("s", "u", validate=need_ok) == {"ok": True}
    assert len(calls) == 2
    assert sleeps and max(sleeps) > 15  # waited instead of raising


def test_first_attempt_inside_window_raises_throttled(sleeps, monkeypatch) -> None:
    calls = _script(monkeypatch, [FakeResp()])
    monkeypatch.setattr(llm, "_last_call", time.monotonic())
    with pytest.raises(llm.Throttled):
        llm.complete_json("s", "u")
    assert calls == []


def test_429_waits_retry_after_then_succeeds(sleeps, monkeypatch) -> None:
    _script(monkeypatch, [FakeResp(status=429, headers={"retry-after": "7"}), FakeResp()])
    assert llm.complete_json("s", "u") == {"ok": True}
    assert 7.0 in sleeps


def test_every_attempt_and_cache_hit_is_logged(sleeps, monkeypatch) -> None:
    _script(monkeypatch, [FakeResp()])
    llm.complete_json("s", "u", label="t")
    llm.complete_json("s", "u", label="t")
    lines = [json.loads(x) for x in llm.LOG_PATH.read_text(encoding="utf-8").splitlines()]
    assert [r["status"] for r in lines] == ["ok", "cache_hit"]
    assert lines[0]["total_tokens"] == 120 and lines[0]["reasoning_tokens"] == 5
    assert lines[1]["cached"] is True and lines[1]["total_tokens"] == 0
    assert lines[0]["rid"] != lines[1]["rid"]


def test_reasoning_effort_changes_cache_key_and_payload(sleeps, monkeypatch) -> None:
    calls = _script(monkeypatch, [FakeResp(), FakeResp()])
    llm.complete_json("s", "u")
    monkeypatch.setattr(llm.config, "GROQ_REASONING_EFFORT", "low")
    monkeypatch.setattr(llm, "_last_call", float("-inf"))
    llm.complete_json("s", "u")
    assert len(calls) == 2
    assert "reasoning_effort" not in calls[0] and calls[1]["reasoning_effort"] == "low"
    
    
def test_network_errors_are_retried(sleeps, monkeypatch) -> None:
    attempts: list[int] = []

    def flaky(url, json=None, headers=None, timeout=None):
        attempts.append(1)
        if len(attempts) < 3:
            raise llm.requests.ConnectionError("boom")
        return FakeResp()

    monkeypatch.setattr(llm.requests, "post", flaky)
    assert llm.complete_json("s", "u") == {"ok": True}
    assert len(attempts) == 3 and 5 in sleeps and 15 in sleeps


def test_persistent_network_failure_raises_llm_error(sleeps, monkeypatch) -> None:
    def down(*a, **k):
        raise llm.requests.ConnectionError("down")

    monkeypatch.setattr(llm.requests, "post", down)
    with pytest.raises(llm.LLMError):
        llm.complete_json("s", "u")    
        
def test_groq_json_failure_is_retried_as_invalid_output(sleeps, monkeypatch) -> None:
    body = ('{"error": {"code": "json_validate_failed", "message": "Failed to generate JSON.",'
            ' "failed_generation": "{not json"}}')
    calls = _script(monkeypatch, [FakeResp(status=400, content=body), FakeResp()])
    assert llm.complete_json("s", "u") == {"ok": True}
    assert len(calls) == 2


def test_long_retry_after_does_not_waste_a_second_request(sleeps, monkeypatch) -> None:
    calls = _script(monkeypatch, [FakeResp(status=429, headers={"retry-after": "3600"}),
                                  FakeResp()])
    with pytest.raises(llm.RateLimited):
        llm.complete_json("s", "u")
    assert len(calls) == 1        