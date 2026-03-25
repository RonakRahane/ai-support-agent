from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.gaps.detector import STATUS_DISMISSED, STATUS_OPEN, STATUS_RESOLVED
from app.core.time import utc_now
from app.db.models import KnowledgeGap


async def list_gaps(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str | None = None,
    status: str | None = STATUS_OPEN,
    failure_mode: str | None = None,
    limit: int = 25,
) -> list[KnowledgeGap]:
    query = select(KnowledgeGap).where(KnowledgeGap.user_id == user_id)

    if agent_id:
        query = query.where(KnowledgeGap.agent_id == agent_id)
    if status:
        query = query.where(KnowledgeGap.status == status)
    if failure_mode:
        query = query.where(KnowledgeGap.failure_mode == failure_mode)

    query = query.order_by(
        KnowledgeGap.occurrence_count.desc(), KnowledgeGap.last_seen_at.desc()
    ).limit(limit)

    return list((await db.execute(query)).scalars().all())


async def get_gap(db: AsyncSession, *, user_id: str, gap_id: str) -> KnowledgeGap | None:
    return (
        await db.execute(
            select(KnowledgeGap).where(
                KnowledgeGap.id == gap_id,
                KnowledgeGap.user_id == user_id,
            )
        )
    ).scalars().first()


async def resolve_gap(
    db: AsyncSession,
    *,
    user_id: str,
    gap_id: str,
    resolved_by: str,
    document_id: str | None = None,
) -> KnowledgeGap | None:
    if not resolved_by or not resolved_by.strip():
        raise ValueError("resolve_gap requires resolved_by: a resolution must be attributable")

    gap = await get_gap(db, user_id=user_id, gap_id=gap_id)
    if gap is None:
        return None

    resolved_with = None
    if document_id:
        resolved_with = await _document_for_resolution(db, user_id=user_id, document_id=document_id)
        if resolved_with is None:
            raise UnknownDocument(document_id)

    gap.status = STATUS_RESOLVED
    gap.resolved_by = resolved_by.strip()
    gap.resolved_at = utc_now()
    if resolved_with is not None:
        gap.resolved_by_document_id = resolved_with
    return gap


class UnknownDocument(LookupError):
    """The document a resolution names is not in this merchant's knowledge base."""


async def _document_for_resolution(
    db: AsyncSession, *, user_id: str, document_id: str
) -> uuid.UUID | None:
    """Accepts a chunk id or a knowledge_sources id (mapped to its first chunk), both scoped to the tenant."""
    from app.db.models import Document, KnowledgeSource

    try:
        wanted = uuid.UUID(str(document_id))
    except ValueError:
        return None

    chunk = (
        await db.execute(
            select(Document.id).where(Document.id == wanted, Document.user_id == user_id).limit(1)
        )
    ).scalar_one_or_none()
    if chunk is not None:
        return chunk

    return (
        await db.execute(
            select(Document.id)
            .join(KnowledgeSource, KnowledgeSource.id == Document.parent_doc_id)
            .where(KnowledgeSource.id == wanted, KnowledgeSource.user_id == user_id)
            .order_by(Document.chunk_index, Document.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()


async def dismiss_gap(
    db: AsyncSession, *, user_id: str, gap_id: str, dismissed_by: str
) -> KnowledgeGap | None:
    if not dismissed_by or not dismissed_by.strip():
        raise ValueError("dismiss_gap requires dismissed_by: a dismissal must be attributable")

    gap = await get_gap(db, user_id=user_id, gap_id=gap_id)
    if gap is None:
        return None

    gap.status = STATUS_DISMISSED
    gap.resolved_by = dismissed_by.strip()
    return gap
