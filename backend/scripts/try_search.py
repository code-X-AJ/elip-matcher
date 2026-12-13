"""Run hand-written profiles through retrieval and print the top 10."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval import Profile, search  # noqa: E402

PROFILES = {
    "senior backend ic": Profile(
        query_text="senior backend engineer, hands-on, building distributed systems and APIs",
        location="bengaluru|bangalore",
        exclude_terms=["manager", "sales"],
        exclude_levels=[],
    ),
    "ml applied": Profile(
        query_text="applied machine learning or LLM engineering, shipping AI features to production",
        location="india|bengaluru|bangalore",   # in ml_applied
        exclude_terms=["sales"],
    ),
    "early career": Profile(    
        query_text="junior software engineer, learning, strong mentorship, backend or full stack",
        location="bengaluru|bangalore|india",
        exclude_levels=["senior"],
    ),
}

if __name__ == "__main__":
    for name, prof in PROFILES.items():
        print(f"\n=== {name} ===")
        results = search(prof, limit=10)
        if not results:
            print("(no results)")
        for r in results:
            print(f"{r['similarity']:.3f} | {r['company']:11} | {r['rough_level']:10} | "
                f"{r['title'][:45]:45} | {(r['matched_location'] or '')[:22]}")