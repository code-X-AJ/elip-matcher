"""Print corpus stats for spot-checking the collected postings."""
import json
import random
import re
from collections import Counter
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "data" / "postings.json"
rows = json.loads(PATH.read_text(encoding="utf-8"))

print("By company:", Counter(r["company"] for r in rows).most_common())

india = re.compile(r"india|bengaluru|bangalore|gurugram|mumbai|pune|hyderabad|delhi|noida|chennai", re.I)
us_remote = [
    r for r in rows
    if re.search(r"\b(us|usa|united states|emea|europe|canada|uk)\b", r["location"], re.I)
    and not india.search(r["location"])
]
print("Explicit India location:", sum(1 for r in rows if india.search(r["location"])))
print("Remote with a non-India region named:", len(us_remote))

rng = random.Random(1)
for level in ("entry", "mid", "senior"):
    pool = [r for r in rows if r["type"] == level]
    print(f"\n--- {level} ({len(pool)}) ---")
    for r in rng.sample(pool, min(8, len(pool))):
        print(f"{r['company']:12} | {r['title'][:55]:55} | {r['location'][:30]}")