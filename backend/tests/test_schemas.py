from app.schemas import FormProfile


def _loc(city: str) -> str:
    return FormProfile(wants_text="backend engineering role", location=city).location_pattern()


def test_delhi_ncr_alias() -> None:
    assert "noida" in _loc("Delhi NCR") and "gurugram" in _loc("Delhi NCR")


def test_remote_and_blank_location() -> None:
    assert _loc("Remote") == "remote"
    assert _loc("") == ""