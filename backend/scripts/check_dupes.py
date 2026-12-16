"""Show postings that share company+title and whether their text is identical."""
from collections import defaultdict
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import get_connection  # noqa: E402

with get_connection() as conn:
    rows = conn.execute(
        "SELECT company, lower(title), location, md5(description) FROM jobs"
    ).fetchall()

groups = defaultdict(list)
for company, title, loc, h in rows:
    groups[(company, title)].append((loc, h))

multi = {k: v for k, v in groups.items() if len(v) > 1}
same = {k: v for k, v in multi.items() if len({h for _, h in v}) == 1}
print(f"{len(rows)} postings, {len(groups)} company+title keys")
print(f"{len(multi)} keys have more than one posting; "
      f"{len(same)} of those have identical text, {len(multi) - len(same)} differ")
for (c, t), v in list(multi.items())[:12]:
    tag = "same text" if len({h for _, h in v}) == 1 else "DIFFERENT text"
    print(f"  {c} | {t[:45]} | x{len(v)} | {tag}")
    