"""Lexical support check: does a card fact share content with the sentences it cites?"""
import re

_STOP = frozenset("""with that this from your will have team work working experience using
build building role teams across their they them into over about more most also such other than
then when where which while within without our you are the and for who what how can should would
could strong ability years year skills skill knowledge related including plus well good great
new able""".split())
_WORK = {
    "on_call": r"on[- ]?call|pager|incident|rotation|24\s*[x/]\s*7",
    "people_mgmt": r"manag|lead|mentor|direct report|individual contributor|team of|hiring",
    "travel": r"travel|on[- ]?site|visit",
    "remote": r"remote|hybrid|on[- ]?site|office|work from|location|relocat",
    "customer_facing": r"customer|client|stakeholder|partner|user",
}


def _words(s: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z][a-z0-9+#.\-]{3,}", s.lower()):
        w = w.strip(".-")
        if len(w) >= 4 and w not in _STOP:
            out.add(w)
    return out


def fact_supported(text: str, cited: list[str]) -> bool:
    """True if any content word of the fact appears in the cited sentences."""
    words = _words(text)
    blob = " ".join(cited).lower()
    return True if not words else any(w in blob for w in words)


def work_supported(key: str, cited: list[str]) -> bool:
    """True if the cited sentences mention the topic of the work fact."""
    return bool(re.search(_WORK[key], " ".join(cited).lower()))


def support_report(card: dict, sentences: dict[int, str]) -> dict:
    """Per-fact support flags and their overall rate."""
    def cited(ids):
        return [sentences[i] for i in ids if i in sentences]

    checks = {"role": fact_supported(card["role"]["text"], cited(card["role"]["ev"]))}
    for i, r in enumerate(card["responsibilities"], 1):
        checks[f"resp{i}"] = fact_supported(r["text"], cited(r["ev"]))
    if card["skills"]:
        checks["skills"] = fact_supported(" ".join(card["skills"]), cited(card["skills_ev"]))
    for key, w in card["work"].items():
        if w["value"] != "not_stated":
            checks[f"work.{key}"] = work_supported(key, cited(w["ev"]))
    rate = sum(checks.values()) / len(checks) if checks else 1.0
    return {"checks": checks, "rate": round(rate, 3)}