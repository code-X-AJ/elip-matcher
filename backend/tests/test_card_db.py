from app.cards import build, extract, store
from app.db import get_connection

CARD = {"role": {"text": "Builds services", "ev": [1]}, "level": "mid", "level_ev": [],
        "responsibilities": [], "skills": [], "skills_ev": [],
        "work": {"on_call": {"value": "yes", "ev": [2]}}}
SEGS = ["First sentence here.", "Second sentence here.", "Third sentence here."]
USAGE = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}

TEXT = ("Build payment APIs for merchants.\nOwn the deployment pipeline end to end.\n"
        "Participate in the on-call rotation weekly.\nWork closely with customers on integrations.")
DATA = {"role": {"text": "Builds payment APIs", "ev": [1]}, "level": "mid", "level_ev": [],
        "responsibilities": [{"text": "Own the deployment pipeline", "ev": [2]}],
        "skills": ["apis"], "skills_ev": [1],
        "work": {"on_call": {"value": "yes", "ev": [3]},
                 "customer_facing": {"value": "yes", "ev": [4]}}}


def _fake(data: dict, calls: list):
    def fake(system, user, **kw):
        calls.append(1)
        kw["validate"](data)  # the real llm layer validates before returning
        return data

    return fake


def _job(job_id: int) -> dict:
    return {"id": job_id, "title": "Test job", "company": "acme", "location": "Pune"}


def test_save_replace_and_token_columns(job_id) -> None:
    conn = get_connection()
    store.save_all(conn, job_id, SEGS, "h1", "m", CARD, {"rate": 1.0}, USAGE)
    assert store.current_hash(conn, job_id) == "h1"
    assert store.get_sentences(conn, [job_id])[job_id][3] == "Third sentence here."
    store.save_all(conn, job_id, SEGS[:2], "h2", "m", CARD, {"rate": 1.0}, USAGE)
    assert len(store.get_sentences(conn, [job_id])[job_id]) == 2
    total = conn.execute("SELECT build_total_tokens FROM job_cards WHERE job_id = %s",
                         (job_id,)).fetchone()[0]
    assert total == 15
    conn.close()


def test_old_prompt_version_is_ignored(job_id) -> None:
    conn = get_connection()
    store.save_all(conn, job_id, SEGS, "h1", "m", CARD, {}, USAGE)
    conn.execute("UPDATE job_cards SET prompt_version = prompt_version + 1 WHERE job_id = %s",
                 (job_id,))
    assert store.get_cards(conn, [job_id]) == {} and store.current_hash(conn, job_id) is None
    conn.close()


def test_build_then_skip_then_rebuild_on_change(job_id, monkeypatch) -> None:
    calls: list = []
    monkeypatch.setattr(extract.llm, "complete_json", _fake(DATA, calls))
    conn = get_connection()
    status, _ = build.build_card_for_job(conn, _job(job_id), TEXT)
    assert status == "built" and len(calls) == 1
    assert store.get_cards(conn, [job_id])[job_id]["work"]["on_call"]["value"] == "yes"
    assert store.get_sentences(conn, [job_id])[job_id][3].startswith("Participate")
    assert build.build_card_for_job(conn, _job(job_id), TEXT)[0] == "skipped" and len(calls) == 1
    changed = TEXT + "\nNew sentence about benefits."
    assert build.build_card_for_job(conn, _job(job_id), changed)[0] == "built"
    conn.close()


def test_invalid_card_is_not_saved(job_id, monkeypatch) -> None:
    bad = dict(DATA, role={"text": "Builds payment APIs", "ev": [99]})
    monkeypatch.setattr(extract.llm, "complete_json", _fake(bad, []))
    conn = get_connection()
    status, info = build.build_card_for_job(conn, _job(job_id), TEXT)
    assert status == "failed" and "out of range" in info["error"]
    assert store.get_cards(conn, [job_id]) == {} and store.get_sentences(conn, [job_id]) == {}
    conn.close()


def test_short_posting_fails_without_a_call(job_id, monkeypatch) -> None:
    calls: list = []
    monkeypatch.setattr(extract.llm, "complete_json", _fake(DATA, calls))
    conn = get_connection()
    assert build.build_card_for_job(conn, _job(job_id), "Only one real sentence here.")[0] == "failed"
    assert calls == []
    conn.close()