"""Q&A pairs are pulled from search before the chunk swap and re-checked after it."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Awaitable, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.qa import index_pair, unindex_pair
from app.core.knowledge.qa_grounding import citation_for, gate, source_chunks
from app.core.memory.extraction import _similarity
from app.core.time import utc_now
from app.db.models import Document, KnowledgeSource, QAPair

logger = logging.getLogger(__name__)


REGROUND_CANDIDATES = 3


@dataclass
class RegroundResult:
    restored: int = 0
    still_stale: int = 0
    reindexed: int = 0


async def quarantine_source_pairs(
    db: AsyncSession, *, source_id: uuid.UUID, user_id: str, reason: str,
) -> int:
    """Runs before the swap, so a crash leaves pairs out of search, never citing deleted text."""
    # Explicit user_id: a bulk write keyed only by a foreign key is the cross-tenant shape the scope guard misses.
    pairs = (
        await db.execute(
            select(QAPair).where(
                QAPair.source_id == source_id,
                QAPair.user_id == user_id,
                QAPair.status != "rejected",
            )
        )
    ).scalars().all()

    for pair in pairs:
        await unindex_pair(db, pair)
        if pair.status != "stale":
            pair.stale_from = pair.status
        pair.status = "stale"
        pair.stale_reason = reason[:2000]

    await db.flush()
    if pairs:
        logger.info(
            "Quarantined %d Q&A pair(s) for source %s ahead of a re-index.",
            len(pairs), source_id,
        )
    return len(pairs)


def _best_chunks(pair: QAPair, chunks: list[Document], limit: int) -> list[Document]:
    claim = f"{pair.question} {pair.answer}"
    ranked = sorted(chunks, key=lambda c: _similarity(claim, c.content or ""), reverse=True)
    return ranked[:limit]


async def reground_source_pairs(
    db: AsyncSession,
    source: KnowledgeSource,
    *,
    judge: Callable[[str, list[dict]], Awaitable[bool | None]] | None = None,
) -> RegroundResult:
    result = RegroundResult()

    pairs = (
        await db.execute(
            select(QAPair).where(
                QAPair.source_id == source.id,
                QAPair.user_id == source.user_id,
                QAPair.status == "stale",
            )
        )
    ).scalars().all()
    if not pairs:
        return result

    chunks = await source_chunks(
        db, source.id, user_id=source.user_id, agent_id=source.agent_id,
    )
    if not chunks:
        for pair in pairs:
            pair.stale_reason = (
                "The document this pair came from has no indexed content any more, "
                "so nothing supports it."
            )
        result.still_stale = len(pairs)
        await db.flush()
        return result

    for pair in pairs:
        candidates = _best_chunks(pair, chunks, REGROUND_CANDIDATES)
        passed, confidence, reason = await gate(pair.answer, candidates, judge=judge)
        if not passed:
            pair.stale_reason = (
                f"The document changed and this answer is no longer supported by it: {reason}"
            )
            result.still_stale += 1
            continue

        pair.citations = [citation_for(c) for c in candidates]
        anchor = candidates[0].metadata_ or {}
        pair.page = anchor.get("page")
        pair.heading_path = (anchor.get("heading_path") or anchor.get("context") or "")[:500] or None
        pair.confidence = min(pair.confidence or 1.0, confidence)

        restored = pair.stale_from or "draft"
        pair.stale_reason = None
        pair.stale_from = None

        # The approval goes back to its own approver, never minted by the worker; with no approver it returns to draft.
        if restored == "approved" and pair.approved_by:
            await index_pair(db, pair)
            pair.status = "approved"
            pair.approved_at = utc_now()
            result.reindexed += 1
        else:
            pair.status = "draft"
            pair.approved_by = None
            pair.approved_at = None

        result.restored += 1

    await db.flush()
    logger.info(
        "Re-grounded source %s: %d restored (%d re-indexed), %d still stale.",
        source.id, result.restored, result.reindexed, result.still_stale,
    )
    return result
