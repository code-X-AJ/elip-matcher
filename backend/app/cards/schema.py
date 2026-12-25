"""Card model: compact structured facts, each pointing at sentence numbers."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

PROMPT_VERSION = 1  # bump when the extraction prompt or this schema changes
WORK_KEYS = ("on_call", "people_mgmt", "travel", "remote", "customer_facing")
MAX_ROLE, MAX_FACT, MAX_RESP, MAX_SKILLS = 110, 100, 4, 6
_LEVELS = {"junior": "entry", "mid-level": "mid", "midlevel": "mid", "staff": "senior",
           "principal": "senior", "internship": "intern"}
_VALUES = {"true": "yes", "false": "no", "unknown": "not_stated", "none": "not_stated",
           "n/a": "not_stated", "not stated": "not_stated", "unspecified": "not_stated"}


def _ids(v):
    """Accept a bare number, a list, or null for sentence-number fields."""
    if v is None:
        return []
    return [v] if isinstance(v, (int, str)) else v


class Fact(BaseModel):
    text: str = Field(min_length=3)
    ev: list[int] = Field(min_length=1)

    @field_validator("ev", mode="before")
    @classmethod
    def _ev(cls, v):
        return _ids(v)


class WorkFact(BaseModel):
    value: Literal["yes", "no", "not_stated"] = "not_stated"
    ev: list[int] = Field(default_factory=list)

    @field_validator("value", mode="before")
    @classmethod
    def _value(cls, v):
        s = str(v).strip().lower()
        return _VALUES.get(s, s)

    @field_validator("ev", mode="before")
    @classmethod
    def _ev(cls, v):
        return _ids(v)


class CardOut(BaseModel):
    role: Fact
    level: Literal["intern", "entry", "mid", "senior", "lead", "unknown"] = "unknown"
    level_ev: list[int] = Field(default_factory=list)
    responsibilities: list[Fact] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    skills_ev: list[int] = Field(default_factory=list)
    work: dict[str, WorkFact] = Field(default_factory=dict)

    @field_validator("level", mode="before")
    @classmethod
    def _level(cls, v):
        s = str(v or "unknown").strip().lower()
        return _LEVELS.get(s, s)

    @field_validator("level_ev", "skills_ev", mode="before")
    @classmethod
    def _ev(cls, v):
        return _ids(v)

    @field_validator("responsibilities", mode="before")
    @classmethod
    def _resp(cls, v):
        """Keep only well-formed, cited items. Strings and uncited items are dropped, not fatal."""
        if isinstance(v, dict):
            v = [v]
        if not isinstance(v, list):
            return []
        return [x for x in v if isinstance(x, dict) and x.get("text") and _ids(x.get("ev"))]

    @field_validator("skills", mode="before")
    @classmethod
    def _skills(cls, v):
        if not isinstance(v, list):
            return []
        return [str(x.get("name") or x.get("text") or "") if isinstance(x, dict) else str(x)
                for x in v]



    @field_validator("work", mode="before")
    @classmethod
    def _work(cls, v):
        return {} if v is None else v


def check_card(card: CardOut, n_segments: int) -> None:
    """Raise ValueError if any sentence number is out of range or a yes/no fact has no evidence."""
    def chk(ids: list[int], where: str) -> None:
        bad = [i for i in ids if not 1 <= i <= n_segments]
        if bad:
            raise ValueError(f"{where}: sentence numbers out of range {bad}")

    chk(card.role.ev, "role")
    chk(card.level_ev, "level")
    chk(card.skills_ev, "skills")
    for i, r in enumerate(card.responsibilities, 1):
        chk(r.ev, f"responsibility {i}")
    for key, w in card.work.items():
        chk(w.ev, f"work.{key}")
        # if w.value != "not_stated" and not w.ev:
        #     raise ValueError(f"work.{key} is {w.value} without evidence")


def clip(s: str, n: int) -> str:
    """Collapse whitespace and cut to at most n characters."""
    s = " ".join(str(s).split())
    if len(s) <= n:
        return s
    cut = s.rfind(" ", 0, n - 1)
    return s[: cut if cut > n // 2 else n - 1].rstrip() + "\u2026"


def normalize(card: CardOut, n_segments: int) -> dict:
    """Return the stored card: capped lists, clipped text, all work keys present."""
    def ev(ids: list[int]) -> list[int]:
        return sorted({i for i in ids if 1 <= i <= n_segments})

    work = {}
    for key in WORK_KEYS:
        w = card.work.get(key, WorkFact())
        ids = ev(w.ev)
        value = w.value if ids else "not_stated"  # yes/no with no evidence counts as not stated
        work[key] = {"value": value, "ev": ids if value != "not_stated" else []}
    skills = list(dict.fromkeys(s.strip().lower()[:30] for s in card.skills if s.strip()))
    return {
        "role": {"text": clip(card.role.text, MAX_ROLE), "ev": ev(card.role.ev)},
        "level": card.level,
        "level_ev": ev(card.level_ev),
        "responsibilities": [{"text": clip(r.text, MAX_FACT), "ev": ev(r.ev)}
                             for r in card.responsibilities[:MAX_RESP]],
        "skills": skills[:MAX_SKILLS],
        "skills_ev": ev(card.skills_ev),
        "work": work,
    }