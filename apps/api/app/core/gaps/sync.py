from __future__ import annotations

import logging
from datetime import datetime
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.gaps.clustering import STICKY_MATCH_SIMILARITY, terms_similarity
from app.core.gaps.detector import (
    FAILURE_ESCALATED,
    MAX_SAMPLE_RUN_IDS,
    STATUS_OPEN,
    STATUS_RESOLVED,
    DetectedGap,
    _precedence,
)
from app.core.gaps.suppression import deleted_clusters
from app.core.time import as_utc
from app.db.models import KnowledgeGap

logger = logging.getLogger(__name__)


async def sync_gaps(
    db: AsyncSession, *, user_id: str, agent_id: str, gaps: Sequence[DetectedGap]
) -> list[KnowledgeGap]:
    known = await _agent_gaps(db, user_id=user_id, agent_id=agent_id)
    # Read after the rows: a delete committed before this read is seen, so its gap is never rebuilt.
    deleted = await deleted_clusters(db, user_id=user_id, agent_id=agent_id)
    gaps = [gap for gap in gaps if failed_since(deleted.get(gap.cluster_key), gap)] if deleted else gaps
    touched: list[KnowledgeGap] = []
    rows: list[KnowledgeGap] = []
    for gap in gaps:
        target = _match_in(known, gap)
        row = await upsert_gap(
            db, user_id=user_id, agent_id=agent_id, gap=gap, known=known,
            first_touch=not any(seen is target for seen in touched),
        )
        rows.append(row)
        touched.append(row)
        if not any(seen is row for seen in known):
            known.append(row)
    return rows


async def _agent_gaps(
    db: AsyncSession, *, user_id: str, agent_id: str
) -> list[KnowledgeGap]:
    return list(
        (
            await db.execute(
                select(KnowledgeGap).where(
                    KnowledgeGap.user_id == user_id,
                    KnowledgeGap.agent_id == agent_id,
                )
            )
        ).scalars().all()
    )


async def upsert_gap(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    gap: DetectedGap,
    known: list[KnowledgeGap] | None = None,
    first_touch: bool = True,
) -> KnowledgeGap:
    existing = (
        _match_in(known, gap)
        if known is not None
        else await _find_existing(db, user_id=user_id, agent_id=agent_id, gap=gap)
    )
    if existing is not None:
        _merge_into(existing, gap, first_touch=first_touch)
        return existing

    row = KnowledgeGap(
        user_id=user_id,
        agent_id=agent_id,
        question_text=gap.question_text,
        cluster_key=gap.cluster_key,
        cluster_terms=list(gap.cluster_terms),
        occurrence_count=gap.occurrences,
        first_seen_at=gap.first_seen_at,
        last_seen_at=gap.last_seen_at,
        sample_run_ids=list(gap.sample_run_ids),
        failure_mode=gap.failure_mode,
        conflicting_sources=list(gap.conflicting_sources),
        status=STATUS_OPEN,
        suggested_content=None,
    )

    try:
        # Savepoint: losing the insert race to a concurrent sweep costs this row, not the whole transaction.
        async with db.begin_nested():
            db.add(row)
            await db.flush()
    except IntegrityError:
        logger.info(
            "Gap cluster %s for agent %s was created concurrently; merging into it.",
            gap.cluster_key, agent_id,
        )
        winner = await _find_by_key(db, user_id=user_id, agent_id=agent_id,
                                    cluster_key=gap.cluster_key)
        if winner is None:
            raise
        _merge_into(winner, gap)
        return winner

    return row


def _merge_into(existing: KnowledgeGap, gap: DetectedGap, *, first_touch: bool = True) -> None:
    """JSONB values are reassigned, never mutated in place: SQLAlchemy does not track changes inside them."""
    # Set across sweeps, add within one: each sweep re-detects the same runs, so += would inflate the count.
    # first_touch is False only for later clusters folding into the same row in one sweep.
    existing.occurrence_count = (
        max(gap.occurrences, 0)
        if first_touch
        else (existing.occurrence_count or 0) + gap.occurrences
    )

    seen = list(existing.sample_run_ids or [])
    merged = gap.sample_run_ids + [run_id for run_id in seen if run_id not in gap.sample_run_ids]
    existing.sample_run_ids = merged[:MAX_SAMPLE_RUN_IDS]

    terms = set(existing.cluster_terms or []) | set(gap.cluster_terms)
    existing.cluster_terms = sorted(terms)

    if gap.last_seen_at and (
        existing.last_seen_at is None or gap.last_seen_at > as_utc(existing.last_seen_at)
    ):
        existing.last_seen_at = gap.last_seen_at
    if gap.first_seen_at and (
        existing.first_seen_at is None or gap.first_seen_at < as_utc(existing.first_seen_at)
    ):
        existing.first_seen_at = gap.first_seen_at

    if _precedence(gap.failure_mode) < _precedence(existing.failure_mode or FAILURE_ESCALATED):
        existing.failure_mode = gap.failure_mode

    if gap.conflicting_sources:
        existing.conflicting_sources = list(gap.conflicting_sources)

    if existing.status == STATUS_RESOLVED and failed_since(existing.resolved_at, gap):
        existing.status = STATUS_OPEN
        existing.verification_passed = False
        logger.info(
            "Gap %s recurred after resolution; reopened with %d new occurrence(s).",
            existing.cluster_key, gap.occurrences,
        )


def failed_since(moment: datetime | None, gap: DetectedGap) -> bool:
    """Whether the question failed after `moment` (its resolution or its delete); with no time to compare, it did."""
    if moment is None or gap.last_seen_at is None:
        return True
    return as_utc(gap.last_seen_at) > as_utc(moment)


def _match_in(rows: list[KnowledgeGap], gap: DetectedGap) -> KnowledgeGap | None:
    exact = next((row for row in rows if row.cluster_key == gap.cluster_key), None)
    if exact is not None:
        return exact

    scored = [
        (terms_similarity(row.cluster_terms or [], gap.cluster_terms), row)
        for row in rows
        if row.status == STATUS_OPEN
    ]
    matches = [
        (score, row) for score, row in scored if score >= STICKY_MATCH_SIMILARITY
    ]
    if not matches:
        return None

    best = max(matches, key=lambda pair: (pair[0], pair[1].occurrence_count or 0))
    return best[1]


async def _find_existing(
    db: AsyncSession, *, user_id: str, agent_id: str, gap: DetectedGap
) -> KnowledgeGap | None:
    return _match_in(
        await _agent_gaps(db, user_id=user_id, agent_id=agent_id), gap
    )


async def _find_by_key(
    db: AsyncSession, *, user_id: str, agent_id: str, cluster_key: str
) -> KnowledgeGap | None:
    return (
        await db.execute(
            select(KnowledgeGap).where(
                KnowledgeGap.user_id == user_id,
                KnowledgeGap.agent_id == agent_id,
                KnowledgeGap.cluster_key == cluster_key,
            )
        )
    ).scalars().first()
