import pytest
from pydantic import ValidationError

from app.cards.schema import MAX_ROLE, WORK_KEYS, CardOut, check_card, normalize


def good(**over) -> dict:
    base = {"role": {"text": "Builds backend payment services", "ev": [1]},
            "level": "mid", "level_ev": [2],
            "responsibilities": [{"text": "Own the payments API", "ev": [3]}],
            "skills": ["Python", "python", "Postgres"], "skills_ev": [4],
            "work": {"on_call": {"value": "yes", "ev": [5]}, "remote": {"value": "not_stated"}}}
    base.update(over)
    return base


def test_valid_card_passes() -> None:
    check_card(CardOut.model_validate(good()), 6)


def test_sentence_number_out_of_range_is_rejected() -> None:
    with pytest.raises(ValueError):
        check_card(CardOut.model_validate(good()), 4)


def test_yes_or_no_without_evidence_is_treated_as_not_stated() -> None:
    card = CardOut.model_validate(good(work={"on_call": {"value": "yes", "ev": []},
                                              "travel": {"value": "no", "ev": []}}))
    check_card(card, 6)  # no longer raises
    out = normalize(card, 6)
    assert out["work"]["on_call"] == {"value": "not_stated", "ev": []}
    assert out["work"]["travel"] == {"value": "not_stated", "ev": []}        


def test_aliases_and_bare_numbers_are_coerced() -> None:
    card = CardOut.model_validate(good(level="Mid-level",
                                       role={"text": "Builds services", "ev": 3},
                                       work={"on_call": {"value": "TRUE", "ev": 5}}))
    assert card.level == "mid" and card.role.ev == [3] and card.work["on_call"].value == "yes"


def test_unknown_level_is_invalid() -> None:
    with pytest.raises(ValidationError):
        CardOut.model_validate(good(level="wizard"))


def test_normalize_caps_dedupes_and_fills_work_keys() -> None:
    resp = [{"text": f"Responsibility number {i}", "ev": [1]} for i in range(6)]
    card = normalize(CardOut.model_validate(
        good(responsibilities=resp, role={"text": "x " * 200, "ev": [1]})), 6)
    assert len(card["responsibilities"]) == 4
    assert card["skills"] == ["python", "postgres"]
    assert set(card["work"]) == set(WORK_KEYS)
    assert card["work"]["remote"] == {"value": "not_stated", "ev": []}
    assert len(card["role"]["text"]) <= MAX_ROLE
    
def test_string_or_uncited_responsibilities_are_dropped_not_fatal() -> None:
    resp = [{"text": "Own the payments API", "ev": [3]}, "Run the deploys",
            {"text": "No evidence given", "ev": []}, {"text": "Also fine here", "ev": 2}]
    card = CardOut.model_validate(good(responsibilities=resp))
    assert [r.text for r in card.responsibilities] == ["Own the payments API", "Also fine here"]


def test_skills_given_as_objects_are_accepted() -> None:
    card = CardOut.model_validate(good(skills=[{"name": "Python"}, "go"]))
    assert card.skills == ["Python", "go"]