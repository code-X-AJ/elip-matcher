"""Pick the most informative text from a posting for the reranker. Deterministic."""
import re

SNIPPET_CHARS = 700

# Phrases that usually open the responsibilities part of a posting.
_START_RE = re.compile(
    r"(what you['’]?ll do|what you will do|what you['’]?ll be doing|"
    r"responsibilities|the role|your role|in this role|you will|"
    r"key responsibilities|day[- ]to[- ]day)",
    re.IGNORECASE,
)


def build_snippet(description: str, max_chars: int = SNIPPET_CHARS) -> tuple[str, str]:
    """Return (snippet, method). Method is 'section' or 'start'.

    Takes text from the first responsibilities-style marker onward. If the
    marker sits in the first 150 characters, the text already begins there,
    so it counts as 'start'. No marker means the first max_chars characters.
    """
    text = re.sub(r"\s+", " ", description or "").strip()
    m = _START_RE.search(text)
    if m and m.start() > 150:
        return text[m.start():m.start() + max_chars].strip(), "section"
    return text[:max_chars].strip(), "start"