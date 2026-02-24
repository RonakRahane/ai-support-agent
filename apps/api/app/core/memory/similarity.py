"""Word overlap, not embeddings, so refusing near-duplicates needs no network call."""

from __future__ import annotations

import re

DUPLICATE_SIMILARITY = 0.6

_WORD_RE = re.compile(r"[a-z0-9'\-]+")

_STOPWORDS = frozenset(
    "a an and are as at be but by for from has have if in into is it its of on or "
    "that the their them they this to was were when which who will with you your "
    "we our us not no do does".split()
)


def content_words(text: str) -> set[str]:
    return {w for w in _WORD_RE.findall((text or "").lower()) if w not in _STOPWORDS}


def similarity(left: str, right: str) -> float:
    a, b = content_words(left), content_words(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)
