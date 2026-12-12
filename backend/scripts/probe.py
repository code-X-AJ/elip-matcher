"""Probe company names from data/companies.txt against Greenhouse and Lever."""
import re
import time
from pathlib import Path

import requests

from collect import reachable, wanted

ROOT = Path(__file__).resolve().parents[2]
IN_FILE = ROOT / "data" / "companies.txt"
OUT_FILE = ROOT / "data" / "boards_found.txt"
MIN_USABLE = 3
TIMEOUT = 15


def variants(name: str) -> list[str]:
    """Likely board slugs for a company name."""
    base = re.sub(r"[^a-z0-9]", "", name.lower())
    dashed = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return list(dict.fromkeys([base, dashed, base + "hq", base + "inc"]))


def usable_greenhouse(slug: str) -> int | None:
    """Count tech, reachable postings on a Greenhouse board, or None if no board."""
    r = requests.get(
        f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", timeout=TIMEOUT
    )
    if r.status_code != 200:
        return None
    return sum(
        1 for j in r.json().get("jobs", [])
        if wanted(j.get("title", "")) and reachable((j.get("location") or {}).get("name", ""))
    )


def usable_lever(slug: str) -> int | None:
    """Count tech, reachable postings on a Lever board, or None if no board."""
    r = requests.get(f"https://api.lever.co/v0/postings/{slug}?mode=json", timeout=TIMEOUT)
    if r.status_code != 200:
        return None
    return sum(
        1 for j in r.json()
        if wanted(j.get("text", "")) and reachable((j.get("categories") or {}).get("location") or "")
    )


def main() -> None:
    """Probe every company and write boards that have enough usable postings."""
    names = [
        n.strip() for n in IN_FILE.read_text(encoding="utf-8").splitlines() if n.strip()
    ]
    found: dict[str, int] = {}
    for name in names:
        for src, fn in (("greenhouse", usable_greenhouse), ("lever", usable_lever)):
            for slug in variants(name):
                try:
                    n = fn(slug)
                except requests.RequestException:
                    n = None
                time.sleep(0.15)
                if n is not None:
                    if n >= MIN_USABLE:
                        found[f"{src}:{slug}"] = n
                        print(f"{name:20} {src}:{slug}  ->  {n} usable")
                    break  # board exists on this platform; stop trying variants
    OUT_FILE.write_text("\n".join(found) + "\n", encoding="utf-8")
    print(f"\n{len(found)} boards, {sum(found.values())} usable postings in total")
    print(f"Written to {OUT_FILE}")


if __name__ == "__main__":
    main()