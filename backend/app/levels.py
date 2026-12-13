"""Rough seniority tag from a job title. A hint only, never a hard filter."""
import re

INTERN_RE = re.compile(r"\bintern(ship)?s?\b", re.IGNORECASE)
SENIOR_RE = re.compile(
    r"senior|\bsr\b|staff|principal|\blead\b|head of|director|engineering manager|\bvp\b"
    r"|\b(engineer|developer|sde|sdet|architect)\s*(iii|iv|v|3|4|5)\b",
    re.IGNORECASE,
)
ENTRY_RE = re.compile(
    r"junior|\bjr\b|associate|graduate|new grad|fresher|entry|sde[- ]?1|\bsde i\b",
    re.IGNORECASE,
)


def infer_level(title: str) -> str:
    """Return internship, senior, entry or mid, judged from the title only."""
    if INTERN_RE.search(title):
        return "internship"
    if SENIOR_RE.search(title):
        return "senior"
    if ENTRY_RE.search(title):
        return "entry"
    return "mid"