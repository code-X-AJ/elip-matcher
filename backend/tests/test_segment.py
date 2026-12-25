from backend.app.cards.segment import MAX_SEG_CHARS, segment, segments_hash
from app.cards.segment import MAX_SEG_CHARS, segment, segments_hash


def test_splits_lines_bullets_and_sentences() -> None:
    text = ("Build APIs for payments. Own the deploys.\n"
            "\u2022 Write tests for every change\n\u2022 Mentor two interns this year")
    assert segment(text) == ["Build APIs for payments.", "Own the deploys.",
                             "Write tests for every change", "Mentor two interns this year"]


def test_long_lines_are_capped_without_losing_words() -> None:
    segs = segment("word " * 200)
    assert segs and all(len(s) <= MAX_SEG_CHARS for s in segs)
    assert len(" ".join(segs).split()) == 200


def test_noise_is_dropped() -> None:
    assert segment("Apply now\nok\n12345") == []


def test_empty_and_none() -> None:
    assert segment("") == [] and segment(None) == []


def test_deterministic_and_hash_tracks_text() -> None:
    t = "Build APIs for payments.\nOwn the deploys end to end."
    assert segment(t) == segment(t)
    assert segments_hash(segment(t)) != segments_hash(segment(t + "\nOne more sentence here."))