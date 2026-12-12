"""Collect internship postings from public Greenhouse and Lever job APIs."""
import html
import json
import re
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
import random

import requests

ROOT = Path(__file__).resolve().parents[2]
BOARDS_FILE = ROOT / "data" / "boards.txt"
OUT_FILE = ROOT / "data" / "postings.json"

INTERN_RE = re.compile(r"\bintern(ship)?s?\b", re.IGNORECASE)
MIN_DESC_CHARS = 200
TIMEOUT = 20

# //////////////////////////////////
TECH_RE = re.compile(
    r"engineer|developer|sde|software|data|machine learning|\bml\b|\bai\b|"
    r"scientist|analyst|product|design|devops|sre|qa|security|backend|frontend|full.?stack",
    re.IGNORECASE,
)
SENIOR_RE = re.compile(
    r"senior|\bsr\b|staff|principal|\blead\b|head of|director|engineering manager|\bvp\b",
    re.IGNORECASE,
)
ENTRY_RE = re.compile(
    r"junior|\bjr\b|associate|graduate|new grad|fresher|entry|sde[- ]?1|\bsde i\b",
    re.IGNORECASE,
)
MAX_PER_BOARD = 30

# ////////////////////////////////////////////////////////////

INDIA_RE = re.compile(
    r"india|bengaluru|bangalore|gurugram|gurgaon|mumbai|pune|hyderabad|delhi|noida|chennai",
    re.IGNORECASE,
)
OTHER_REGION_RE = re.compile(
    r"\b(us|usa|united states|emea|europe|canada|uk|united kingdom|latam|apac|mexico|"
    r"japan|singapore|spain|germany|france|australia|brazil|ireland|poland|netherlands)\b",
    re.IGNORECASE,
)
NON_TECH_RE = re.compile(
    r"people|payroll|accounts? payable|\bAP\b|billing|marketing|sales|legal|counsel|"
    r"recruit|sourcer|finance|accounting|customer success|account executive|"
    r"operations analyst|seller|executive|partner|strategist|\bwriter\b",
    re.IGNORECASE,
)

REMOTE_ANY = {"remote", "anywhere", "remote - anywhere", "global remote"}


def reachable(location: str) -> bool:
    """True for India locations, or fully unrestricted remote roles."""
    if INDIA_RE.search(location):
        return True
    return location.strip().lower() in REMOTE_ANY

# //////////////////////////////////////////////////////////////


def infer_level(title: str) -> str:
    """Guess seniority from the title. Rough by design; fix labels by hand later."""
    if INTERN_RE.search(title):
        return "internship"
    if SENIOR_RE.search(title):
        return "senior"
    if ENTRY_RE.search(title):
        return "entry"
    return "mid"


def wanted(title: str) -> bool:
    """Keep tech-family roles, drop obvious non-tech ones."""
    return bool(TECH_RE.search(title)) and not NON_TECH_RE.search(title)

# //////////////////////////////////

class _TextExtractor(HTMLParser):
    """Collect visible text from HTML, with newlines at block boundaries."""

    BLOCK = {"p", "br", "li", "div", "h1", "h2", "h3", "h4", "ul", "ol"}

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def html_to_text(raw: str) -> str:
    """Convert (possibly entity-escaped) HTML to clean plain text."""
    parser = _TextExtractor()
    parser.feed(html.unescape(raw or ""))
    text = "".join(parser.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def fetch_greenhouse(slug: str) -> list[dict]:
    """Return intern postings from a Greenhouse board."""
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    resp = requests.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    rows = []
    for job in resp.json().get("jobs", []):
        title = job.get("title", "")
        if not wanted(title): continue
        rows.append({
            "title": title,
            "company": slug,
            "location": (job.get("location") or {}).get("name", ""),
            "type": infer_level(title),
            "description": html_to_text(job.get("content", "")),
            "url": job.get("absolute_url", ""),
            "source": "greenhouse",
        })
    return rows


def fetch_lever(slug: str) -> list[dict]:
    """Return intern postings from a Lever board."""
    url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
    resp = requests.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    rows = []
    for job in resp.json():
        title = job.get("text", "")
        cats = job.get("categories") or {}
        commitment = cats.get("commitment") or ""
        if not wanted(title):
            continue
        parts = [job.get("descriptionPlain", "")]
        for item in job.get("lists", []):
            parts.append(item.get("text", ""))
            parts.append(html_to_text(item.get("content", "")))
        parts.append(job.get("additionalPlain", ""))
        rows.append({
            "title": title,
            "company": slug,
            "location": cats.get("location") or "",
            "type": infer_level(title),
            "description": "\n".join(p for p in parts if p).strip(),
            "url": job.get("hostedUrl", ""),
            "source": "lever",
        })
    return rows


FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever}


def main() -> None:
    """Read boards.txt, fetch each board, and write data/postings.json."""

    boards = [
        line.strip() for line in BOARDS_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]

    seen: set[str] = set()
    rows: list[dict] = []
    for entry in boards:
        source, _, slug = entry.partition(":")
        fetch = FETCHERS.get(source)
        if fetch is None or not slug:
            print(f"SKIP  bad entry: {entry}")
            continue
        
        try:
            found = fetch(slug)
            random.Random(42).shuffle(found)  
        except requests.RequestException as exc:
            print(f"FAIL  {entry}: {exc}")
            continue
        kept = 0
        for row in found:
            
            if not re.search(
                r"india|remote|bengaluru|bangalore|gurugram|gurgaon|"
                r"mumbai|pune|hyderabad|delhi|noida|chennai",
                row["location"], re.IGNORECASE
            ):
                continue
                    
            if not row["url"] or row["url"] in seen:
                continue
            if len(row["description"]) < MIN_DESC_CHARS:
                continue
            if kept >= MAX_PER_BOARD:
                break
            if not reachable(row["location"]):
                continue
            
            seen.add(row["url"])
            rows.append(row)
            kept += 1
        print(f"OK    {entry}: {kept} postings")
        time.sleep(0.5)

    OUT_FILE.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    india_or_remote = sum(
        1 for r in rows
        if re.search(r"india|remote", r["location"], re.IGNORECASE)
    )
    print(f"\nTotal: {len(rows)} postings saved to {OUT_FILE}")
    print(f"India or remote locations: {india_or_remote}")

    from collections import Counter
    print(Counter(r["type"] for r in rows))

if __name__ == "__main__":
    if not BOARDS_FILE.exists():
        sys.exit(f"Missing {BOARDS_FILE}")
    main()