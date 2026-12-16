"""Check the LLM wrapper returns valid JSON."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.llm import complete_json  # noqa: E402

out = complete_json(
    "Reply with a JSON object only.",
    'Return {"ok": true, "word": "hello"}.',
)
print(out)