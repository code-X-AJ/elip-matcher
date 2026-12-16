"""One real rerank call on the ml_applied profile. Costs 1 Groq request."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import llm  # noqa: E402
from app.rerank import fetch_descriptions, rerank  # noqa: E402
from app.retrieval import Profile, search  # noqa: E402

profile = Profile(
    query_text="applied machine learning or LLM engineering, shipping AI features to production",
    location="india|bengaluru|bangalore",
    exclude_terms=["sales"],
)
cands = search(profile, limit=15)
descs = fetch_descriptions([c["id"] for c in cands])
titles = {c["id"]: f"{c['company']} | {c['title'][:50]}" for c in cands}

res = rerank(profile.query_text, cands, descs)
print("repaired ranking:", res.repaired)
for m in res.top:
    print(f"\n{m.score} | {titles[m.id]}\n  verified={m.quote_verified} | quote: {m.quote}\n  {m.reason}")
print("\nusage:", {k: v for k, v in llm.last_usage.items() if k.endswith("tokens")})