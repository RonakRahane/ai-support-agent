from __future__ import annotations

import logging
import uuid
from typing import Awaitable, Callable

from sqlalchemy import delete as sql_delete
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.sources import qa_index_source, sync_chunk_count
from app.core.time import utc_now
from app.core.verification.citation_resolution import resolve_citations
from app.db.models import Agent, Document, KnowledgeSource, QAPair
from app.rag.embeddings import embed_texts
from app.core.knowledge.qa_grounding import gate

logger = logging.getLogger(__name__)


class GroundingLost(Exception):
    """Raised when a pair can no longer be shown to be grounded."""


class PairQuarantined(GroundingLost):
    """Raised when a pair is `stale`: quarantined by a re-index of its document."""


QUARANTINED_DETAIL = (
    "This pair was taken out of the index when its document was re-indexed and "
    "is being re-checked against the new version; wait for the re-index to "
    "finish. If it is still stale afterwards, the new version of the document "
    "no longer supports it — reject it, or generate again from the current "
    "version."
)


async def approve(db: AsyncSession, pair: QAPair, *, approved_by: str) -> QAPair:
    if not approved_by:
        raise ValueError("Approving a Q&A pair requires a human in approved_by.")

    # Lock and re-read first: concurrent approvals would each index a chunk; the second waits and finds it approved.
    if isinstance(db, AsyncSession) and pair in db:
        await db.refresh(pair, with_for_update=True)

    if pair.status == "approved":
        return pair

    if pair.status == "stale":
        # Refused while stale: approving mid-quarantine would index old chunk ids and the re-ground would skip it.
        raise PairQuarantined(QUARANTINED_DETAIL)

    verdict = None if pair.origin == TEAM_ORIGIN else await resolve_citations(
        list(pair.citations or []),
        db=db,
        user_id=pair.user_id,
        agent_id=pair.agent_id,
    )
    if verdict is not None and not verdict.passed:
        raise GroundingLost(
            "This pair's sources no longer resolve, so it cannot be indexed: "
            f"{verdict.reason} The document it came from has probably been "
            "re-indexed or deleted. Re-generate from the current version."
        )

    await index_pair(db, pair)

    pair.status = "approved"
    pair.approved_by = approved_by
    pair.approved_at = utc_now()
    pair.stale_reason = None
    pair.stale_from = None
    await db.flush()

    logger.info(
        "Q&A pair %s approved by %s and indexed for agent %s.",
        pair.id, approved_by, pair.agent_id,
    )
    return pair


async def reject(db: AsyncSession, pair: QAPair, *, rejected_by: str, note: str = "") -> QAPair:
    await unindex_pair(db, pair)
    pair.status = "rejected"
    pair.approved_by = None
    pair.approved_at = None
    pair.review_note = (note or f"rejected by {rejected_by}")[:2000]
    await db.flush()
    return pair


async def edit(
    db: AsyncSession,
    pair: QAPair,
    *,
    question: str | None,
    answer: str | None,
    edited_by: str,
    note: str = "",
    judge: Callable[[str, list[dict]], Awaitable[bool | None]] | None = None,
) -> QAPair:
    """Re-checks the edited text and returns the pair to draft, so approved_by always names someone who read it."""
    new_question = (question if question is not None else pair.question).strip()
    new_answer = (answer if answer is not None else pair.answer).strip()
    if not new_question or not new_answer:
        raise ValueError("A Q&A pair needs both a question and an answer.")

    if pair.status == "stale":
        raise PairQuarantined(QUARANTINED_DETAIL)

    if pair.origin == TEAM_ORIGIN:
        confidence = pair.confidence or 1.0
    else:
        cited = await _cited_chunks(db, pair)
        if not cited:
            raise GroundingLost(
                "This pair's sources no longer exist, so an edit cannot be checked "
                "against anything. Re-generate from the current version of the document."
            )

        passed, confidence, reason = await gate(new_answer, cited, judge=judge)
        if not passed:
            raise GroundingLost(
                f"The edited answer is not supported by the passages it cites: {reason}"
            )

    await unindex_pair(db, pair)

    question_changed = new_question != pair.question
    pair.question = new_question
    pair.answer = new_answer
    pair.confidence = min(pair.confidence or 1.0, confidence)
    pair.status = "draft"
    pair.approved_by = None
    pair.approved_at = None
    pair.review_note = (note or f"edited by {edited_by}")[:2000]

    if question_changed:
        try:
            pair.question_embedding = (await embed_texts([new_question]))[0]
        except Exception:  # noqa: BLE001
            logger.warning(
                "Could not re-embed edited question for pair %s; clearing its dedup vector.",
                pair.id,
            )
            pair.question_embedding = None

    await db.flush()
    return pair


async def _cited_chunks(db: AsyncSession, pair: QAPair) -> list[Document]:
    ids: list[uuid.UUID] = []
    for citation in pair.citations or []:
        try:
            ids.append(uuid.UUID(str(citation.get("chunk_id"))))
        except (ValueError, TypeError, AttributeError):
            continue
    if not ids:
        return []

    rows = (
        await db.execute(
            select(Document).where(
                Document.id.in_(ids),
                Document.user_id == pair.user_id,
                Document.agent_id == pair.agent_id,
            )
        )
    ).scalars().all()
    return list(rows)


def render_pair(pair: QAPair) -> str:
    return f"Q: {pair.question}\nA: {pair.answer}"


async def index_pair(db: AsyncSession, pair: QAPair, *, vector: list[float] | None = None) -> Document:
    """Parented to the agent's Q&A source, not the document, because a re-index swap deletes by parent."""
    await unindex_pair(db, pair)

    agent = await db.get(Agent, pair.agent_id)
    if agent is None:
        raise GroundingLost("The agent this pair belongs to no longer exists.")
    index_source = await qa_index_source(db, agent=agent)

    if vector is None:
        vector = (await embed_texts([render_pair(pair)]))[0]

    next_index = (
        await db.execute(
            select(func.coalesce(func.max(Document.chunk_index), -1) + 1).where(
                Document.parent_doc_id == index_source.id
            )
        )
    ).scalar() or 0

    anchor = (pair.citations or [{}])[0]
    chunk = Document(
        user_id=pair.user_id,
        agent_id=pair.agent_id,
        title=pair.question[:500],
        content=render_pair(pair),
        source_type="qa",
        chunk_index=int(next_index),
        parent_doc_id=index_source.id,
        embedding=vector,
        metadata_={
            "qa_pair_id": str(pair.id),
            "origin_source_id": str(pair.source_id) if pair.source_id else None,
            "origin": pair.origin or "document",
            "origin_citations": list(pair.citations or []),
            "page": pair.page if pair.page is not None else anchor.get("page"),
            "heading_path": pair.heading_path or anchor.get("heading_path") or "",
            "source_id": str(index_source.id),
            "approved_by": pair.approved_by,
        },
    )
    db.add(chunk)
    await db.flush()
    await sync_chunk_count(db, index_source)
    return chunk


async def unindex_pair(db: AsyncSession, pair: QAPair) -> int:
    parent_id = (
        await db.execute(
            select(Document.parent_doc_id).where(
                Document.source_type == "qa",
                Document.metadata_["qa_pair_id"].astext == str(pair.id),
                Document.user_id == pair.user_id,
                Document.agent_id == pair.agent_id,
            )
        )
    ).scalars().first()

    removed = await db.execute(
        sql_delete(Document).where(
            Document.source_type == "qa",
            Document.metadata_["qa_pair_id"].astext == str(pair.id),
            Document.user_id == pair.user_id,
            Document.agent_id == pair.agent_id,
        )
    )
    count = removed.rowcount or 0
    await db.flush()

    if count and parent_id is not None:
        index_source = await db.get(KnowledgeSource, parent_id)
        if index_source is not None:
            await sync_chunk_count(db, index_source)
    return count


TEAM_ORIGIN = "team"
