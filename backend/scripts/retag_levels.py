"""Recompute rough_level for every job from its title. No re-embedding."""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import get_connection  # noqa: E402
from app.levels import infer_level  # noqa: E402


def main() -> None:
    """Update rows whose tag differs from the title-based tag."""
    conn = get_connection()
    rows = conn.execute("SELECT id, title, rough_level FROM jobs").fetchall()
    print("Before:", Counter(r[2] for r in rows))
    changed = []
    for job_id, title, old in rows:
        new = infer_level(title)
        if new != old:
            conn.execute("UPDATE jobs SET rough_level = %s WHERE id = %s", (new, job_id))
            changed.append((old, new, title))
    after = conn.execute("SELECT rough_level FROM jobs").fetchall()
    print("After: ", Counter(r[0] for r in after))
    print(f"{len(changed)} rows changed:")
    for old, new, title in changed:
        print(f"  {old} -> {new} | {title[:70]}")


if __name__ == "__main__":
    main()