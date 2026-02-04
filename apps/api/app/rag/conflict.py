from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Awaitable

from app.rag.conflict_facts import different_values, opposite_claims, read_claims, read_facts

logger = logging.getLogger(__name__)

LLMFunction = Callable[..., Awaitable[str]]


SEVERITY_NEGATION = 0.9
SEVERITY_NUMERIC = 0.85
SEVERITY_LLM = 0.7


@dataclass
class ConflictResult:
    has_conflict: bool = False
    explanation: str | None = None
    conflicting_chunk_ids: list[str] = field(default_factory=list)
    severity: float = 0.0
    # The model could not be asked: answering treats that as no conflict, a re-check must not.
    failed: bool = False


def _heuristic_conflict(chunks: list[dict]) -> ConflictResult:
    """Fires only on different values for the same thing (see conflict_facts), not on shared words or units."""
    if len(chunks) < 2:
        return ConflictResult()

    read = []
    for i, chunk in enumerate(chunks):
        content = chunk.get("content") or ""
        read.append((str(chunk.get("id", f"chunk_{i}")), read_claims(content), read_facts(content)))

    for i in range(len(read)):
        for j in range(i + 1, len(read)):
            id_a, claims_a, facts_a = read[i]
            id_b, claims_b, facts_b = read[j]

            opposite = opposite_claims(claims_a, claims_b)
            if opposite:
                claim_a, claim_b, about = opposite
                return ConflictResult(
                    has_conflict=True,
                    explanation=(
                        f"Contradictory statements about '{about}': '{claim_a.written}' vs '{claim_b.written}'."
                    ),
                    conflicting_chunk_ids=[id_a, id_b],
                    severity=SEVERITY_NEGATION,
                )

            different = different_values(facts_a, facts_b)
            if different:
                fact_a, fact_b = different
                return ConflictResult(
                    has_conflict=True,
                    explanation=f"Conflicting values for '{fact_a.subject}': {fact_a.written} vs {fact_b.written}.",
                    conflicting_chunk_ids=[id_a, id_b],
                    severity=SEVERITY_NUMERIC,
                )

    return ConflictResult()


CONFLICT_DETECTION_PROMPT = """You are a factual consistency checker. Compare the following two document excerpts and determine if they contradict each other.

A contradiction means the two excerpts make claims that CANNOT both be true at the same time. Minor differences in wording are NOT contradictions.

Excerpt A:
{text_a}

Excerpt B:
{text_b}

Respond with EXACTLY one line:
- CONFLICT: <brief explanation> — if they contradict each other.
- NO_CONFLICT — if they are consistent or simply discuss different topics."""


async def _llm_conflict_check(
    chunk_a: dict,
    chunk_b: dict,
    llm_fn: LLMFunction,
) -> ConflictResult:
    text_a = chunk_a.get("content", "")[:1000]
    text_b = chunk_b.get("content", "")[:1000]

    prompt = CONFLICT_DETECTION_PROMPT.format(text_a=text_a, text_b=text_b)
    messages = [{"role": "user", "content": prompt}]

    try:
        response = await llm_fn(messages=messages, temperature=0.0, max_tokens=100)
        response = response.strip()

        if response.upper().startswith("CONFLICT"):
            explanation = response.split(":", 1)[1].strip() if ":" in response else "LLM detected contradiction."
            return ConflictResult(
                has_conflict=True,
                explanation=explanation,
                severity=SEVERITY_LLM,
                conflicting_chunk_ids=[
                    str(chunk_a.get("id", "unknown")),
                    str(chunk_b.get("id", "unknown")),
                ],
            )

        return ConflictResult()

    except Exception as exc:
        # On LLM failure assume no conflict: escalating every time the model is flaky would be worse.
        logger.warning("LLM conflict check failed, assuming no conflict: %s", exc)
        return ConflictResult(failed=True)


async def detect_conflict(
    chunks: list[dict],
    llm_fn: LLMFunction | None = None,
) -> ConflictResult:
    if len(chunks) < 2:
        return ConflictResult()

    heuristic_result = _heuristic_conflict(chunks)
    if heuristic_result.has_conflict:
        logger.info("Conflict detected by heuristic: %s", heuristic_result.explanation)
        return heuristic_result

    if llm_fn is None:
        return ConflictResult()

    top_chunks = chunks[:3]
    failed = False
    for i in range(len(top_chunks)):
        for j in range(i + 1, len(top_chunks)):
            result = await _llm_conflict_check(top_chunks[i], top_chunks[j], llm_fn)
            if result.has_conflict:
                logger.info("Conflict detected by LLM: %s", result.explanation)
                return result
            failed = failed or result.failed

    return ConflictResult(failed=failed)
