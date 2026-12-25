from fastapi.testclient import TestClient

from app import main, matcher
from app.rerank import Match, RerankResult
from app.schemas import FormProfile, MatchResponse

FORM = FormProfile(wants_text="applied machine learning engineering", location="India")
client = TestClient(main.app)


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _cands(n: int) -> list[dict]:
    return [{"id": i, "title": f"Job {i}", "company": "c", "location": "Pune",
             "rough_level": "mid", "url": f"http://x/{i}", "matched_location": "Pune",
             "similarity": 0.9} for i in range(1, n + 1)]


def _result() -> RerankResult:
    return RerankResult(order=[1, 2, 3, 4, 5, 6],
                        top=[Match(i, 9.0, "why", "evidence sentence", True) for i in range(1, 6)])


def _setup(monkeypatch, have_cards: set[int]) -> dict:
    used = {"cards": 0, "snippet": 0}

    def fake_cards(*a, **k):
        used["cards"] += 1
        return _result()

    def fake_snippet(*a, **k):
        used["snippet"] += 1
        return _result()

    monkeypatch.setattr(matcher, "search", lambda *a, **k: _cands(6))
    monkeypatch.setattr(matcher, "fetch_descriptions", lambda ids: {i: "t" for i in ids})
    monkeypatch.setattr(matcher, "get_connection", lambda: _Conn())
    monkeypatch.setattr(matcher.store, "get_cards",
                        lambda conn, ids: {i: {} for i in ids if i in have_cards})
    monkeypatch.setattr(matcher.store, "get_sentences", lambda conn, ids: {})
    monkeypatch.setattr(matcher, "rerank_cards", fake_cards)
    monkeypatch.setattr(matcher, "rerank", fake_snippet)
    return used


def test_cards_pipeline_when_every_candidate_has_a_card(monkeypatch) -> None:
    used = _setup(monkeypatch, {1, 2, 3, 4, 5, 6})
    res = matcher.run_match(FORM, pipeline="cards")
    assert res.pipeline == "cards" and used == {"cards": 1, "snippet": 0}
    assert res.matches[0].quote == "evidence sentence" and res.tokens == 0


def test_falls_back_to_snippets_when_a_card_is_missing(monkeypatch) -> None:
    used = _setup(monkeypatch, {1, 2, 3})
    res = matcher.run_match(FORM, pipeline="cards")
    assert res.pipeline == "snippet" and used == {"cards": 0, "snippet": 1}


def test_default_pipeline_is_snippet(monkeypatch) -> None:
    used = _setup(monkeypatch, {1, 2, 3, 4, 5, 6})
    monkeypatch.setattr(matcher.config, "MATCH_PIPELINE", "snippet")
    assert matcher.run_match(FORM).pipeline == "snippet" and used["cards"] == 0


def test_pipeline_query_parameter(monkeypatch) -> None:
    seen: list = []
    monkeypatch.setattr(main, "run_match", lambda form, pipeline=None: (
        seen.append(pipeline) or MatchResponse(mode="empty", candidates_considered=0, matches=[])))
    body = {"wants_text": "backend engineering role"}
    assert client.post("/match?pipeline=cards", json=body).status_code == 200
    assert client.post("/match", json=body).status_code == 200
    assert seen == ["cards", None]
    assert client.post("/match?pipeline=bogus", json=body).status_code == 422