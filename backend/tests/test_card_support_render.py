from app.cards.rerank import render_card
from app.cards.support import fact_supported, support_report, work_supported

CARD = {
    "role": {"text": "Builds backend payment services", "ev": [1]},
    "level": "unknown", "level_ev": [],
    "responsibilities": [{"text": "Own the payments API", "ev": [2]},
                         {"text": "Run deploys", "ev": [3]},
                         {"text": "Write tests", "ev": [4]}],
    "skills": ["python", "postgres"], "skills_ev": [5],
    "work": {"on_call": {"value": "yes", "ev": [6]}, "people_mgmt": {"value": "no", "ev": [7]},
             "travel": {"value": "not_stated", "ev": []}, "remote": {"value": "not_stated", "ev": []},
             "customer_facing": {"value": "not_stated", "ev": []}},
}
JOB = {"id": 7, "title": "Backend Engineer", "company": "acme", "rough_level": "mid"}


def test_fact_support() -> None:
    assert fact_supported("Builds payments APIs", ["We build payments APIs at scale."])
    assert not fact_supported("Mobile app design", ["We write backend services."])


def test_work_support() -> None:
    assert work_supported("on_call", ["Participate in the on-call rotation"])
    assert not work_supported("on_call", ["Great snacks and coffee"])


def test_support_report_rate() -> None:
    sents = {1: "We build backend payment services", 2: "Own the payments API end to end",
             3: "Run deploys weekly", 4: "Write tests", 5: "Python and Postgres",
             6: "Join the on-call rotation", 7: "Not a people manager role"}
    assert support_report(CARD, sents)["rate"] == 1.0
    sents[6] = "Free lunch on Fridays"
    assert support_report(CARD, sents)["rate"] < 1.0


def test_full_render_hides_not_stated_and_tracks_citable_ids() -> None:
    text, allowed = render_card(JOB, CARD, "full")
    assert text.startswith("#7 Backend Engineer | acme | mid")
    assert "on_call=yes[6]" in text and "people_mgmt=no[7]" in text
    assert "remote" not in text and "travel" not in text
    assert "skills: python, postgres" in text
    assert allowed == {1, 2, 3, 4, 6, 7}


def test_lean_is_shorter_and_drops_skills() -> None:
    full, _ = render_card(JOB, CARD, "full")
    lean, allowed = render_card(JOB, CARD, "lean")
    assert len(lean) < len(full) and "skills:" not in lean and 4 not in allowed


def test_level_falls_back_to_title_tag() -> None:
    assert "| mid" in render_card(JOB, CARD)[0]
    assert "| unknown" in render_card({**JOB, "rough_level": None}, CARD)[0]