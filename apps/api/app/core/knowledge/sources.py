from __future__ import annotations

import hashlib
import logging
import uuid

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import (
    ObjectNotFound,
    content_type_for,
    get_object_store,
    is_stored_original,
    original_key,
)
from app.core.time import utc_now
from app.db.models import Agent, Document, KnowledgeSource

logger = logging.getLogger(__name__)


async def resolve_owner_agent(db: AsyncSession, agent_id: str | None, user_id: str) -> Agent:
    if agent_id:
        result = await db.execute(
            select(Agent).where(Agent.id == agent_id, Agent.user_id == user_id)
        )
        agent = result.scalars().first()
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found.")
        return agent

    result = await db.execute(
        select(Agent).where(Agent.user_id == user_id).order_by(Agent.created_at)
    )
    agent = result.scalars().first()
    if agent:
        return agent

    from app.api.routes.agent_provisioning import ensure_default_agent

    return await ensure_default_agent(db, user_id)


def checksum_of(payload: bytes | str) -> str:
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


async def find_duplicate_source(
    db: AsyncSession,
    *,
    agent: Agent,
    checksum: str | None = None,
    url: str | None = None,
    crawl_scope: str | None = None,
) -> KnowledgeSource | None:
    """The source on this agent with the same bytes or page; a FAILED row counts only while it still has chunks."""
    if checksum is None and url is None:
        return None

    stmt = select(KnowledgeSource).where(
        KnowledgeSource.agent_id == agent.id,
        KnowledgeSource.user_id == agent.user_id,
        or_(KnowledgeSource.status != "FAILED", KnowledgeSource.chunk_count > 0),
    )
    if checksum is not None:
        stmt = stmt.where(KnowledgeSource.checksum == checksum)
    else:
        stmt = stmt.where(
            KnowledgeSource.source_type == "url",
            KnowledgeSource.original_uri == url,
        )
        if crawl_scope is not None:
            stmt = stmt.where(
                func.coalesce(KnowledgeSource.crawl_scope, "page") == crawl_scope
            )

    result = await db.execute(stmt.order_by(KnowledgeSource.created_at).limit(1))
    return result.scalars().first()


async def open_source(
    db: AsyncSession,
    *,
    agent: Agent,
    title: str,
    source_type: str,
    source_id: uuid.UUID | None = None,
    original_uri: str | None = None,
    checksum: str | None = None,
    size_bytes: int = 0,
) -> KnowledgeSource:
    source = KnowledgeSource(
        id=source_id or uuid.uuid4(),
        user_id=agent.user_id,
        agent_id=agent.id,
        title=title[:500],
        source_type=source_type,
        original_uri=original_uri[:2000] if original_uri else None,
        checksum=checksum,
        size_bytes=size_bytes,
        status="EXTRACTING",
    )
    db.add(source)
    await db.flush()
    return source


async def store_original(
    *, user_id: str, source_id: uuid.UUID, source_type: str, data: bytes
) -> str:
    key = original_key(user_id=user_id, source_id=source_id, source_type=source_type)
    await get_object_store().put(key, data, content_type=content_type_for(source_type))
    return key


async def load_original(original_uri: str | None) -> bytes:
    if not is_stored_original(original_uri):
        raise ObjectNotFound(f"{original_uri!r} does not name a stored original.")
    return await get_object_store().get(original_uri)


async def discard_original(original_uri: str | None, *, ref: str = "") -> bool:
    if not is_stored_original(original_uri):
        return False

    try:
        return await get_object_store().delete(original_uri)
    except Exception:
        logger.exception(
            "Deleted source %s but could not remove its original at %s; "
            "the object is now orphaned and must be swept.",
            ref or "?", original_uri,
        )
        return False


async def finish_source(
    db: AsyncSession,
    source: KnowledgeSource,
    *,
    chunk_count: int,
    page_count: int | None = None,
    page_diagnostics: dict | None = None,
    size_bytes: int | None = None,
) -> None:
    """Clear caches only after the caller commits; until then a search would re-cache the old chunks."""
    source.status = "READY"
    source.chunk_count = chunk_count
    if size_bytes is not None:
        source.size_bytes = size_bytes
    source.page_count = page_count
    if page_diagnostics is not None:
        source.page_diagnostics = page_diagnostics
    source.failure_reason = None
    source.indexed_at = utc_now()
    source.embed_cursor = 0
    await db.flush()


async def fail_source(
    db: AsyncSession,
    source: KnowledgeSource,
    reason: str,
    *,
    surviving_chunks: int = 0,
    page_diagnostics: dict | None = None,
) -> None:
    source.status = "FAILED"
    source.chunk_count = surviving_chunks
    source.failure_reason = reason[:2000]
    if page_diagnostics is not None:
        source.page_diagnostics = page_diagnostics
    await db.flush()


async def list_sources(
    db: AsyncSession, *, user_id: str, agent_id: str | None = None
) -> list[KnowledgeSource]:
    query = select(KnowledgeSource).where(KnowledgeSource.user_id == user_id)
    if agent_id:
        query = query.where(KnowledgeSource.agent_id == agent_id)

    result = await db.execute(query.order_by(KnowledgeSource.created_at.desc()))
    return list(result.scalars().all())


async def recount_chunks(db: AsyncSession, source: KnowledgeSource) -> int:
    result = await db.execute(
        select(func.count(Document.id)).where(Document.parent_doc_id == source.id)
    )
    return result.scalar() or 0


QA_INDEX_TITLE = "Approved Q&A"
NOTES_INDEX_TITLE = "Notes"


async def qa_index_source(db: AsyncSession, *, agent: Agent) -> KnowledgeSource:
    """The source_type='qa' row an approved pair's chunk is parented to, created on first approval."""
    return await _system_source(db, agent=agent, source_type="qa", title=QA_INDEX_TITLE)


async def notes_index_source(db: AsyncSession, *, agent: Agent) -> KnowledgeSource:
    """The source_type='note' row the agent's notes sections are indexed under, created on the first save."""
    return await _system_source(db, agent=agent, source_type="note", title=NOTES_INDEX_TITLE)


async def _system_source(
    db: AsyncSession, *, agent: Agent, source_type: str, title: str
) -> KnowledgeSource:
    """Created at READY on purpose: a working row with no job would be picked up by the stranded sweep."""
    existing = await db.execute(
        select(KnowledgeSource).where(
            KnowledgeSource.agent_id == agent.id,
            KnowledgeSource.user_id == agent.user_id,
            KnowledgeSource.source_type == source_type,
        ).order_by(KnowledgeSource.created_at).limit(1)
    )
    source = existing.scalars().first()
    if source is not None:
        return source

    source = KnowledgeSource(
        id=uuid.uuid4(),
        user_id=agent.user_id,
        agent_id=agent.id,
        title=title,
        source_type=source_type,
        status="READY",
        chunk_count=0,
        indexed_at=utc_now(),
    )
    db.add(source)
    await db.flush()
    logger.info("Opened the %s index source %s for agent %s.", title, source.id, agent.id)
    return source


async def sync_chunk_count(db: AsyncSession, source: KnowledgeSource) -> int:
    """Also re-sizes the source: the Q&A and notes indexes have no file, so their size is their text."""
    count, size = (
        await db.execute(
            select(func.count(Document.id), func.coalesce(func.sum(func.octet_length(Document.content)), 0))
            .where(Document.parent_doc_id == source.id)
        )
    ).one()
    source.chunk_count = int(count or 0)
    source.size_bytes = int(size or 0)
    await db.flush()
    return source.chunk_count
