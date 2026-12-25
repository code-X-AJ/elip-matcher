from app.cards import rerank as cr
from app.cards.schema import WORK_KEYS


def _card() -> dict:
    work = {k: {"value": "not_stated", "ev": []} for k in WORK_KEYS}
    work["on_call"] = {"value": "yes", "ev": [3]}
    return {"role": {"text": "Builds services", "ev": [1]}, "level": "unknown", "level_ev": [],
            "responsibilities": [{"text": "Own payments", "ev": [2]}],
            "skills": [], "skills_ev": [], "work": work}


CANDS = [{"id": i, "title": f"Job {i}", "company": "c", "rough_level": "mid"} for i in (1, 2, 3)]
CARDS = {i: _card() for i in (1, 2, 3)}
SENT = {i: {1: f"role sentence {i}", 2: f"payments sentence {i}", 3: f"on-call sentence {i}"}
        for i in (1, 2, 3)}
SENT[1][5] = "a sentence that exists but was never shown to the model"


def _fake(monkeypatch, payload: dict, seen: list | None = None) -> None:
    def fake(system, user, **kw):
        if seen is not None:
            seen.append(user)
        return payload

    monkeypatch.setattr(cr.llm, "complete_json", fake)


def test_evidence_id_resolves_to_stored_sentence(monkeypatch) -> None:
    _fake(monkeypatch, {"ranking": [3, 1, 2], "top": [
        {"id": 3, "score": 9, "ev": 2, "reason": "r3"},
        {"id": 1, "score": 8, "ev": 9, "reason": "r1"},
        {"id": 2, "score": 7, "ev": 3, "reason": "r2"}]})
    res = cr.rerank_cards("wants", CANDS, CARDS, SENT, top_n=3)
    assert res.order == [3, 1, 2]
    assert res.top[0].quote == "payments sentence 3" and res.top[0].quote_verified
    assert res.top[1].quote == "" and not res.top[1].quote_verified
    assert res.top[2].quote == "on-call sentence 2" and res.top[2].score == 7


def test_citing_a_sentence_that_was_not_shown_is_invalid(monkeypatch) -> None:
    _fake(monkeypatch, {"ranking": [1, 2, 3], "top": [
        {"id": 1, "score": 9, "ev": 5, "reason": "r"}]})
    res = cr.rerank_cards("wants", CANDS, CARDS, SENT, top_n=1)
    assert res.top[0].quote == "" and not res.top[0].quote_verified


def test_prompt_contains_cards_and_wants(monkeypatch) -> None:
    seen: list[str] = []
    _fake(monkeypatch, {"ranking": [1, 2, 3], "top": []}, seen)
    cr.rerank_cards("backend please", CANDS, CARDS, SENT, top_n=3)
    assert "CANDIDATE WANTS: backend please" in seen[0] and "#2 Job 2" in seen[0]


def test_bad_ranking_is_repaired_and_missing_entry_is_empty(monkeypatch) -> None:
    _fake(monkeypatch, {"ranking": [3, 3, 99], "top": []})
    res = cr.rerank_cards("w", CANDS, CARDS, SENT, top_n=3)
    assert res.order == [3, 1, 2] and res.repaired
    assert res.top[0].score is None and not res.top[0].quote_verified