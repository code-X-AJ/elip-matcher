from app.schemas import FormProfile
from app.snippets import build_snippet


def test_section_marker_is_used() -> None:
    intro = "About us. " * 40  # well past 150 chars
    text = intro + "What you'll do: build APIs and own services. Requirements: Python."
    snippet, method = build_snippet(text)
    assert method == "section"
    assert snippet.startswith("What you'll do")


def test_fallback_to_start() -> None:
    snippet, method = build_snippet("We build things. " * 100)
    assert method == "start"
    assert len(snippet) <= 700


def test_snippet_respects_limit() -> None:
    text = "Intro. " * 50 + "Responsibilities: " + "x " * 2000
    assert len(build_snippet(text)[0]) <= 700


def test_form_profile_normalises_never_terms() -> None:
    p = FormProfile(wants_text="backend engineering role", never_terms=[" Sales ", "sales", ""])
    assert p.never_terms == ["sales"]


def test_location_alias_and_unknown_city() -> None:
    assert "bangalore" in FormProfile(wants_text="backend engineering", location="Bengaluru").location_pattern()
    assert FormProfile(wants_text="backend engineering", location="Jaipur").location_pattern() == "jaipur"