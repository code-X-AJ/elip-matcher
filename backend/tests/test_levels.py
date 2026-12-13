import pytest

from app.levels import infer_level


@pytest.mark.parametrize("title,expected", [
    ("Software Development Engineer III DevOps", "senior"),
    ("SDE III", "senior"),
    ("Engineering Manager -Backend", "senior"),
    ("Senior Software Engineer II", "senior"),
    ("Software Engineer, Core Technology", "mid"),
    ("Product Manager II - Voice AI", "mid"),
    ("Machine Learning Engineer (L3)", "mid"),
    ("Product Management - Paytm Insurance I Exp - 3 to 6 Years", "mid"),
    ("SDE I", "entry"),
    ("Associate SDE", "entry"),
    ("Software Engineer, New Grad", "entry"),
    ("Associate Software Development Engineer (SDE) Intern", "internship"),
])
def test_infer_level(title: str, expected: str) -> None:
    assert infer_level(title) == expected