import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator

CITY_ALIASES = {
    "bengaluru": "bengaluru|bangalore",
    "bangalore": "bengaluru|bangalore",
    "delhi": "delhi|gurugram|gurgaon|noida",
    "gurugram": "gurugram|gurgaon",
    "mumbai": "mumbai",
    "pune": "pune",
    "hyderabad": "hyderabad",
    "chennai": "chennai",
    "india": "india|bengaluru|bangalore|gurugram|gurgaon|mumbai|pune|hyderabad|delhi|noida|chennai",
    "delhi ncr": "delhi|gurugram|gurgaon|noida",
    "delhi-ncr": "delhi|gurugram|gurgaon|noida",
    "noida": "noida",
    "remote": "remote",
}


class FormProfile(BaseModel):
    """Profile built from the fixed intake form. No LLM involved."""
    wants_text: str = Field(min_length=10, max_length=500)
    location: str = ""                                   # one city name, or empty
    never_terms: list[str] = Field(default_factory=list)
    exclude_levels: list[str] = Field(default_factory=list)

    @field_validator("never_terms")
    @classmethod
    def _clean_terms(cls, v: list[str]) -> list[str]:
        out = [t.strip().lower() for t in v if t.strip()]
        return list(dict.fromkeys(out))[:10]

    @field_validator("exclude_levels")
    @classmethod
    def _check_levels(cls, v: list[str]) -> list[str]:
        allowed = {"internship", "entry", "mid", "senior"}
        bad = set(v) - allowed
        if bad:
            raise ValueError(f"unknown levels: {sorted(bad)}")
        return v

    def location_pattern(self) -> str:
        """Regex for the SQL location filter. Unknown cities match literally."""
        key = self.location.strip().lower()
        return CITY_ALIASES.get(key, re.escape(key)) if key else ""
    
    
class MatchItem(BaseModel):
    """One job in a match response."""
    job_id: int
    title: str
    company: str | None
    location: str | None
    url: str
    rough_level: str | None
    similarity: float | None = None
    score: float | None          # None in fallback mode and for extras
    quote: str                   # empty in fallback mode and for extras
    reason: str                  # empty in fallback mode and for extras
    quote_verified: bool


class MatchResponse(BaseModel):
    """Result of POST /match. mode tells the UI which card style to use."""
    mode: Literal["llm", "fallback", "empty"]
    fallback_reason: str | None = None
    candidates_considered: int
    matches: list[MatchItem]
    extras: list[MatchItem] = Field(default_factory=list)
    pipeline: Literal["snippet", "cards"] = "snippet"
    tokens: int | None = None