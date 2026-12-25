"""Split a posting into short numbered segments that cards can cite."""
import hashlib
import re

SEGMENT_VERSION = 1
MAX_SEG_CHARS = 280
MIN_SEG_CHARS = 15
_BULLET = re.compile(r"\s*[\u2022\u25cf\u25aa\u2023\u2043]\s*")
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(])")


def _cap(piece: str) -> list[str]:
    """Break a long piece at spaces so no segment exceeds MAX_SEG_CHARS."""
    out: list[str] = []
    while len(piece) > MAX_SEG_CHARS:
        cut = piece.rfind(" ", 0, MAX_SEG_CHARS)
        if cut < MAX_SEG_CHARS // 2:
            cut = MAX_SEG_CHARS
        out.append(piece[:cut].strip())
        piece = piece[cut:].strip()
    out.append(piece)
    return out


def segment(text: str | None) -> list[str]:
    """Return the segments of a posting. Segment numbers are 1-based list positions."""
    segs: list[str] = []
    for line in (text or "").replace("\r", "\n").split("\n"):
        for chunk in _BULLET.split(line):
            for sent in _SENT.split(chunk.strip()):
                for piece in _cap(re.sub(r"\s+", " ", sent).strip()):
                    if len(piece) >= MIN_SEG_CHARS and re.search(r"[A-Za-z]", piece):
                        segs.append(piece)
    return segs


def segments_hash(segs: list[str]) -> str:
    """Hash of the segmented text. A change means the card must be rebuilt."""
    return hashlib.sha256("\x1f".join(segs).encode("utf-8")).hexdigest()