"""Nothing here can make an entry active."""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.memory.provenance import learned_clause
from app.core.memory.similarity import DUPLICATE_SIMILARITY, similarity
from app.core.memory.store import list_for_agent, propose, record_inclusion
from app.core.time import utc_now
from app.db.models import AgentMemory
from app.llm.completion import async_chat_completion
from app.core.memory.extraction_types import (
    CONTAINS_PII,
    Candidate,
    DAILY_CAP,
    DUPLICATE,
    ExtractionResult,
    LOW_CONFIDENCE,
    MALFORMED,
    Rejection,
    TRUNCATED,
)
from app.core.memory.admission import _admission_test, _find_pii
from app.core.memory.extraction_prompt import _parse_candidates, build_extraction_messages

logger = logging.getLogger(__name__)

MIN_CONFIDENCE = 0.6

MAX_PROPOSALS_PER_AGENT_PER_DAY = 5


# Reasoning tokens count against this budget and are stripped, so a spent budget returns an empty reply.
EXTRACTION_MAX_TOKENS = 8000

EXTRACTION_RETRY_MAX_TOKENS = EXTRACTION_MAX_TOKENS * 2


_similarity = similarity


async def extract_candidates(
    transcript: str, *, human_correction: str | None = None,
) -> tuple[list[Candidate], list[Rejection]]:
    messages = build_extraction_messages(transcript, human_correction)

    for attempt, budget in enumerate(
        (EXTRACTION_MAX_TOKENS, EXTRACTION_RETRY_MAX_TOKENS), start=1
    ):
        try:
            raw = await async_chat_completion(
                messages=messages, temperature=0.1, max_tokens=budget,
            )
        except Exception as exc:
            logger.warning("Memory extraction call failed (%s); proposing nothing.", exc)
            return [], [Rejection(MALFORMED, f"the extractor could not be reached: {exc}")]

        candidates, rejections = _parse_candidates(raw)
        if candidates or not _looks_cut_off(rejections):
            return candidates, rejections

        if attempt == 1:
            logger.warning(
                "Memory extraction was cut off at %d tokens (%s); retrying once at %d.",
                budget, rejections[0].reason, EXTRACTION_RETRY_MAX_TOKENS,
            )

    logger.warning(
        "Memory extraction was cut off at %d tokens on the retry as well; "
        "nothing was proposed and it is not because there was nothing to learn.",
        EXTRACTION_RETRY_MAX_TOKENS,
    )
    return candidates, rejections


def _looks_cut_off(rejections: list[Rejection]) -> bool:
    return any(r.reason in (TRUNCATED, MALFORMED) for r in rejections)


async def _proposals_in_last_day(db: AsyncSession, agent_id: str) -> int:
    """Only what was learned counts: a merchant writing guidance by hand must not switch learning off for a day."""
    count = (
        await db.execute(
            select(func.count())
            .select_from(AgentMemory)
            .where(
                AgentMemory.agent_id == agent_id,
                AgentMemory.created_at >= utc_now() - timedelta(days=1),
                learned_clause(),
            )
        )
    ).scalar()
    return int(count or 0)


async def _find_duplicate(
    db: AsyncSession, agent_id: str, candidate: Candidate,
) -> AgentMemory | None:
    existing = await list_for_agent(db, agent_id)
    claim = f"{candidate.title} {candidate.summary}"
    for entry in existing:
        if entry.section != candidate.section:
            continue
        if _similarity(claim, f"{entry.title} {entry.summary}") >= DUPLICATE_SIMILARITY:
            return entry
    return None


async def extract_and_propose(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    source_thread_id: str,
    source_run_id: str,
    transcript: str,
    human_correction: str | None = None,
) -> ExtractionResult:
    """Provenance is checked before the LLM call, since the database refuses an entry without it."""
    if not source_thread_id or not source_run_id:
        raise ValueError(
            "Memory extraction requires provenance: source_thread_id and source_run_id."
        )

    result = ExtractionResult()

    candidates, parse_rejections = await extract_candidates(
        transcript, human_correction=human_correction
    )
    result.rejected.extend(parse_rejections)
    if not candidates:
        logger.info(
            "Memory extraction for agent %s thread %s: the extractor proposed nothing (%s).",
            agent_id, source_thread_id, ", ".join(sorted({r.reason for r in parse_rejections})) or "no lesson found",
        )
        return result

    remaining = MAX_PROPOSALS_PER_AGENT_PER_DAY - await _proposals_in_last_day(db, agent_id)

    for candidate in candidates:
        failed = _admission_test(candidate)
        if failed is not None:
            result.rejected.append(failed)
            continue

        pii = _find_pii(candidate)
        if pii is not None:
            result.rejected.append(
                Rejection(CONTAINS_PII, f"contains {pii}; memory describes patterns, not people", candidate)
            )
            continue

        if candidate.confidence < MIN_CONFIDENCE:
            result.rejected.append(
                Rejection(
                    LOW_CONFIDENCE,
                    f"confidence {candidate.confidence:.2f} is below {MIN_CONFIDENCE}",
                    candidate,
                )
            )
            continue

        duplicate = await _find_duplicate(db, agent_id, candidate)
        if duplicate is not None:
            # A repeat credits the existing entry; the bump records recurrence and keeps it out of RULE_UNREACHED.
            await record_inclusion(db, [duplicate.id], agent_id=agent_id)
            result.rejected.append(
                Rejection(DUPLICATE, f"already known as {duplicate.title!r}", candidate)
            )
            continue

        if remaining <= 0:
            result.rejected.append(
                Rejection(
                    DAILY_CAP,
                    f"agent {agent_id} has hit {MAX_PROPOSALS_PER_AGENT_PER_DAY} proposals today",
                    candidate,
                )
            )
            continue

        entry = await propose(
            db,
            user_id=user_id,
            agent_id=agent_id,
            section=candidate.section,
            title=candidate.title,
            summary=candidate.summary,
            details_md=candidate.details_md,
            source_thread_id=source_thread_id,
            source_run_id=source_run_id,
            confidence=candidate.confidence,
        )
        result.proposed.append(entry)
        remaining -= 1

    logger.info(
        "Memory extraction for agent %s thread %s: %d proposed, %d rejected (%s) "
        "(%d routed to knowledge gaps).",
        agent_id,
        source_thread_id,
        len(result.proposed),
        len(result.rejected),
        ", ".join(sorted({r.reason for r in result.rejected})) or "none",
        len(result.knowledge_gap_candidates),
    )
    return result
