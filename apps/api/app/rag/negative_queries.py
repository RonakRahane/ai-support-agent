from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass

from app.config import get_settings
from app.core.observability.rag_stages import record as record_stage
from app.rag.reranker import RerankUnavailable, rerank_documents

logger = logging.getLogger(__name__)

STAGE_CATEGORY_PROBE = "s2b_category_probe"


@dataclass(frozen=True)
class CategoryProbe:
    probe: str
    subject: str
    rule: str


_HAVE_VERBS = "have|offer|provide|run|operate|maintain|stock|carry|list|sell"
_SCOPE_VERBS = "ship|deliver"

_FRAMES: tuple[re.Pattern[str], ...] = (
    re.compile(
        rf"^(?:do|does)\s+(?:you|your\s+\w+|they)\s+"
        rf"(?P<verb>{_HAVE_VERBS}|{_SCOPE_VERBS})\b",
        re.IGNORECASE,
    ),
    re.compile(r"^have\s+you\s+got\b", re.IGNORECASE),
    re.compile(r"^(?:is|are)\s+there\b", re.IGNORECASE),
)

_VERB_CATEGORY = {"ship": "shipping", "deliver": "delivery"}

_SCOPE_PREPOSITIONS = re.compile(
    r"\b(?:in|into|at|near|to|for|from|within|outside|across)\b", re.IGNORECASE
)

_DETERMINERS = frozenset(
    {"a", "an", "the", "any", "some", "my", "our", "your", "their", "its"}
)

_EMPTY_HEADS = frozenset(
    {"it", "one", "them", "us", "me", "you", "that", "this", "those", "these",
     "anything", "something", "there"}
)

_MAX_PHRASE_WORDS = 5


def detect_category_probe(query: str) -> CategoryProbe | None:
    text = _normalise(query)

    for pattern in _FRAMES:
        match = pattern.match(text)
        if match is None:
            continue

        remainder = text[match.end():].strip()
        category, subject = _split_on_scope(remainder)
        if subject is None:
            return None

        category = _strip_determiners(category)
        if category:
            probe, rule = category, "category_noun"
        else:
            verb = (match.groupdict().get("verb") or "").lower()
            mapped = _VERB_CATEGORY.get(verb)
            if mapped is None:
                return None
            probe, rule = mapped, "scope_verb"

        subject = _strip_determiners(subject)
        if not _is_searchable(probe) or not _is_searchable(subject):
            return None

        return CategoryProbe(probe=probe, subject=subject, rule=rule)

    return None


async def probe_for_absent_category(
    *,
    query: str,
    candidates: list[dict],
    top_k: int,
    agent_id: str,
    telemetry: dict | None = None,
) -> list[dict]:
    """Re-grades the pool against the category; uses its own threshold since scores sit below the gate."""
    if not candidates:
        return []

    probe = detect_category_probe(query)
    if probe is None:
        return []

    t_probe = time.time()
    settings = get_settings()

    try:
        reranked = await rerank_documents(
            query=probe.probe,
            documents=candidates,
            top_n=max(top_k, settings.RAG_RERANK_TOP_N),
            agent_id=agent_id,
        )
    except RerankUnavailable:
        record_stage(
            telemetry, STAGE_CATEGORY_PROBE,
            probe=probe.probe, subject=probe.subject, rule=probe.rule,
            candidates_in=0, passed=0, outage=True,
        )
        return []

    graded = [doc for doc in reranked if "rerank_score" in doc]
    threshold = settings.RAG_CATEGORY_PROBE_THRESHOLD
    passed = [doc for doc in graded if doc["rerank_score"] >= threshold]

    for doc in passed:
        doc["category_probe"] = probe.probe
        doc["probe_subject"] = probe.subject

    record_stage(
        telemetry, STAGE_CATEGORY_PROBE,
        probe=probe.probe,
        subject=probe.subject,
        rule=probe.rule,
        threshold=threshold,
        candidates_in=len(graded),
        passed=len(passed),
        degraded=len(graded) != len(reranked),
        top_score=round(max((d["rerank_score"] for d in graded), default=0.0), 3),
        latency_ms=int((time.time() - t_probe) * 1000),
    )

    logger.info(
        "Category probe '%s' (subject '%s'): %d of %d candidates passed threshold %.2f.",
        probe.probe, probe.subject, len(passed), len(graded), threshold,
    )
    return passed[:top_k]


def _normalise(query: str) -> str:
    return re.sub(r"\s+", " ", query.strip().lower()).strip("?.!,")


def _split_on_scope(remainder: str) -> tuple[str, str | None]:
    split: tuple[str, str] | None = None

    for match in _SCOPE_PREPOSITIONS.finditer(remainder):
        tail = remainder[match.end():].strip()
        if tail:
            split = (remainder[: match.start()].strip(), tail)

    return split if split is not None else (remainder, None)


def _strip_determiners(phrase: str) -> str:
    words = [w for w in phrase.split() if w]
    while words and words[0] in _DETERMINERS:
        words.pop(0)
    return " ".join(words)


def _is_searchable(phrase: str) -> bool:
    words = phrase.split()
    if not words or len(words) > _MAX_PHRASE_WORDS:
        return False
    if len(phrase) < 3:
        return False
    return any(word not in _EMPTY_HEADS for word in words)
