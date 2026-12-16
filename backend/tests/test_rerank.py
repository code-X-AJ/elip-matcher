from app import rerank as rr


def test_clean_ranking_drops_unknown_and_duplicates_then_fills_missing() -> None:
    order, repaired = rr.clean_ranking([3, 99, 3, 1], [1, 2, 3, 4])
    assert order == [3, 1, 2, 4]
    assert repaired


def test_clean_ranking_untouched_when_valid() -> None:
    order, repaired = rr.clean_ranking([2, 1], [1, 2])
    assert order == [2, 1] and not repaired


def test_quote_verification_ignores_punctuation_and_dashes() -> None:
    snippet = "You will build end\u2011to\u2011end LLM pipelines, at scale."
    assert rr.quote_is_verified("end-to-end LLM pipelines", snippet)
    assert not rr.quote_is_verified("build mobile apps for iOS", snippet)
    assert not rr.quote_is_verified("LLM", snippet)  # too short to prove anything


def test_rerank_end_to_end_with_fake_llm(monkeypatch) -> None:
    cands = [
        {"id": i, "title": f"Job {i}", "company": "c", "rough_level": "mid"}
        for i in range(1, 8)
    ]
    descs = {i: f"Intro text. " * 20 + f"Responsibilities: build search systems number {i}"
             for i in range(1, 8)}
    fake = {
        "ranking": [7, 7, 3, 99, 1],  # duplicate, unknown id, missing ids
        "top": [
            {"id": 7, "score": 9, "quote": "build search systems number 7", "reason": "fits"},
            {"id": 3, "score": 8, "quote": "totally invented words here", "reason": "fits"},
        ],
    }
    monkeypatch.setattr(rr.llm, "complete_json", lambda s, u, **k: fake)
    res = rr.rerank("search engineering", cands, descs, top_n=5)
    assert res.order[:3] == [7, 3, 1] and len(res.order) == 7
    assert res.repaired
    assert res.top[0].quote_verified is True
    assert res.top[1].quote_verified is False       # invented quote is flagged
    assert res.top[2].score is None                 # model gave no entry for id 1