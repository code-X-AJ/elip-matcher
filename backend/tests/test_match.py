import time

import pytest
from fastapi.testclient import TestClient

from app import llm, main, matcher
from app.llm import LLMError
from app.rerank import Match, RerankResult
from app.schemas import FormProfile, MatchResponse

FORM = FormProfile(wants_text="applied machine learning engineering", location="India")
client = TestClient(main.app)  # no "with": startup (model load) is skipped


def _cands(n: int) -> list[dict]:
    return [{"id": i, "title": f"Job {i}", "company": "c", "location": "Bengaluru",
             "rough_level": "mid", "url": f"http://x/{i}", "matched_location": "Bengaluru",
             "similarity": 0.9 - i / 100} for i in range(1, n + 1)]


def _patch(monkeypatch, cands, rerank_fn) -> None:
    monkeypatch.setattr(matcher, "search", lambda *a, **k: cands)
    monkeypatch.setattr(matcher, "fetch_descriptions", lambda ids: {i: "text" for i in ids})
    monkeypatch.setattr(matcher, "rerank", rerank_fn)


def test_llm_path_uses_rerank_order(monkeypatch) -> None:
    def fake(wants, cands, descs, top_n):
        order = [3, 1, 2, 4, 5, 6]
        top = [Match(i, 9.0 - n, "why", "some quote here", True)
               for n, i in enumerate(order[:5])]
        return RerankResult(order=order, top=top)

    _patch(monkeypatch, _cands(6), fake)
    res = matcher.run_match(FORM)
    assert res.mode == "llm"
    assert [m.job_id for m in res.matches] == [3, 1, 2, 4, 5]
    assert res.matches[0].score == 9.0 and res.matches[0].quote_verified
    # in test_llm_path_uses_rerank_order
    assert [m.job_id for m in res.extras] == [6]


def test_llm_failure_falls_back_to_embedding_order(monkeypatch) -> None:
    def boom(*a, **k):
        raise LLMError("rate limited")

    _patch(monkeypatch, _cands(8), boom)
    res = matcher.run_match(FORM)
    assert res.mode == "fallback" and res.fallback_reason == "llm_unavailable"
    assert [m.job_id for m in res.matches] == [1, 2, 3, 4, 5]
    assert all(m.score is None and m.reason == "" for m in res.matches)
    assert [m.job_id for m in res.extras] == [6, 7, 8]
    assert all(m.score is None and m.reason == "" for m in res.extras)

def test_no_candidates_returns_empty(monkeypatch) -> None:
    _patch(monkeypatch, [], lambda *a, **k: None)
    res = matcher.run_match(FORM)
    assert res.mode == "empty" and res.matches == []


def test_throttle_raises_instead_of_sleeping_long(monkeypatch) -> None:
    monkeypatch.setattr(llm, "_last_call", time.monotonic())
    with pytest.raises(LLMError):
        llm._throttle(1, max_wait=5)


def test_endpoint_rejects_invalid_form() -> None:
    assert client.post("/match", json={"wants_text": "short"}).status_code == 422


def test_endpoint_returns_429_when_busy() -> None:
    assert main._busy.acquire(blocking=False)
    try:
        r = client.post("/match", json={"wants_text": "backend engineering role"})
        assert r.status_code == 429 and "retry-after" in r.headers
    finally:
        main._busy.release()


def test_endpoint_ok(monkeypatch) -> None:
    monkeypatch.setattr(main, "run_match", lambda form, pipeline=None: MatchResponse(
        mode="empty", candidates_considered=0, matches=[]))
    r = client.post("/match", json={"wants_text": "backend engineering role"})
    assert r.status_code == 200 and r.json()["mode"] == "empty"


def test_carded_only_adds_the_card_filter(monkeypatch) -> None:
    from app import retrieval
    seen = {}

    class R:
        def fetchall(self):
            return []

    class FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params):
            seen["sql"], seen["params"] = sql, params
            return R()

    monkeypatch.setattr(retrieval, "get_connection", lambda: FakeConn())
    monkeypatch.setattr(retrieval, "embed_query", lambda t: [0.0] * 384)
    retrieval.search(retrieval.Profile(query_text="x"), carded_only=True)
    assert "job_cards" in seen["sql"] and seen["params"]["pv"] >= 1
    retrieval.search(retrieval.Profile(query_text="x"))
    assert "job_cards" not in seen["sql"]