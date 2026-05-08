"""A self-serve purge keeps the credit ledger; only deleting the Clerk login removes it."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.analytics.scope import TEST_CHATS
from app.core.knowledge.sources import discard_original
from app.core.memory.short_term import ShortTermMemory

logger = logging.getLogger(__name__)


CONVERSATION_PAGE = 500

KNOWLEDGE_PAGE = 100

AGENT_PAGE = 200


@dataclass(frozen=True)
class PurgeResult:
    deleted: int
    remaining: int
    originals_removed: int = 0
    buffers_cleared: int = 0
    orphan_chunks_removed: int = 0

    @property
    def complete(self) -> bool:
        return self.remaining == 0

    def as_dict(self) -> dict:
        return {
            "deleted": self.deleted,
            "remaining": self.remaining,
            "complete": self.complete,
            "originals_removed": self.originals_removed,
            "buffers_cleared": self.buffers_cleared,
            "orphan_chunks_removed": self.orphan_chunks_removed,
        }


def _scope(user_id: str, agent_id: str | None) -> tuple[str, dict]:
    """agent_id only narrows the user_id filter, so a bad agent id can never widen a delete."""
    params: dict = {"user_id": user_id}
    clause = "user_id = :user_id"
    if agent_id is not None:
        clause += " AND agent_id = :agent_id"
        params["agent_id"] = agent_id
    return clause, params


async def _count(db: AsyncSession, table: str, clause: str, params: dict) -> int:
    row = await db.execute(
        text(f"SELECT count(*) FROM {table} WHERE {clause}"), params  # noqa: S608
    )
    return int(row.scalar() or 0)


TRAFFIC_INTERNAL = "internal"

# Privacy: ids stay so a card can say what was deleted; the quoted words go.
_STRIP_QUOTES = (
    "UPDATE improvement_suggestions"
    " SET evidence = evidence || jsonb_build_object("
    "   'replies', COALESCE((SELECT jsonb_agg(reply - 'excerpt') FROM jsonb_array_elements("
    "     CASE WHEN jsonb_typeof(evidence->'replies') = 'array'"
    "          THEN evidence->'replies' ELSE '[]'::jsonb END) AS reply), '[]'::jsonb),"
    "   'customer_questions', '[]'::jsonb)"
    " WHERE (evidence @? '$.replies[*].excerpt'"
    "        OR COALESCE(evidence->'customer_questions', '[]'::jsonb) <> '[]'::jsonb)"
)

# Matches fixes that cite one of the chosen chats or their tickets.
_CITES_CHOSEN = (
    " AND (provenance = ANY(:ticket_refs)"
    "      OR evidence->'taught'->>'ticket_id' = ANY(:tickets)"
    "      OR EXISTS (SELECT 1 FROM jsonb_array_elements("
    "          CASE WHEN jsonb_typeof(evidence->'replies') = 'array'"
    "               THEN evidence->'replies' ELSE '[]'::jsonb END) AS cited"
    "        WHERE cited->>'conversation_id' = ANY(:ids) OR cited->>'ticket_id' = ANY(:tickets)))"
)


async def purge_conversations(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str | None = None,
    ids: Sequence[str] | None = None,
    traffic: str | None = None,
    limit: int = CONVERSATION_PAGE,
) -> PurgeResult:
    """Deletes every chat in scope, or only `ids`, or only the test chats when traffic='internal'."""
    clause, params = _scope(user_id, agent_id)
    chats, chosen = clause, ids is not None or traffic is not None
    if ids is not None:
        chats += " AND id = ANY(CAST(:ids AS uuid[]))"
        params["ids"] = [str(i) for i in ids]
    if traffic == TRAFFIC_INTERNAL:
        chats += f" AND {TEST_CHATS}"
    elif traffic is not None:
        raise ValueError(f"Unknown traffic '{traffic}'.")

    # Read the tickets before the delete cascades them away.
    gone = (
        await db.execute(
            text(
                f"WITH doomed AS (SELECT id FROM conversations WHERE {chats} ORDER BY id LIMIT :limit),"
                " tickets AS (SELECT e.ticket_id FROM escalations e JOIN doomed d ON d.id = e.conversation_id"
                "             WHERE e.user_id = :user_id),"
                " gone AS (DELETE FROM conversations WHERE id IN (SELECT id FROM doomed) RETURNING id)"
                " SELECT ARRAY(SELECT id::text FROM gone) AS ids, ARRAY(SELECT ticket_id FROM tickets) AS tickets"
            ),
            {**params, "limit": limit},
        )
    ).one()
    deleted_ids, tickets = list(gone.ids), list(gone.tickets)

    # A whole scope strips every suggestion (phrasings carry no chat id); a chosen set only the fixes citing it.
    if not chosen:
        await db.execute(text(f"{_STRIP_QUOTES} AND {clause}"), params)  # noqa: S608
    elif deleted_ids:
        await db.execute(
            text(f"{_STRIP_QUOTES} AND {clause}{_CITES_CHOSEN}"),  # noqa: S608
            {**params, "ids": deleted_ids, "tickets": tickets,
             "ticket_refs": [f"ticket:{ticket}" for ticket in tickets]},
        )

    await db.commit()

    buffers = 0
    if deleted_ids:
        buffers = await ShortTermMemory().clear_many(deleted_ids)

    return PurgeResult(
        deleted=len(deleted_ids),
        remaining=await _count(db, "conversations", chats, params),
        buffers_cleared=buffers,
    )


async def purge_knowledge(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str | None = None,
    limit: int = KNOWLEDGE_PAGE,
) -> PurgeResult:
    clause, params = _scope(user_id, agent_id)

    rows = (
        await db.execute(
            text(
                "DELETE FROM knowledge_sources WHERE id IN ("  # noqa: S608
                f"  SELECT id FROM knowledge_sources WHERE {clause} ORDER BY id LIMIT :limit"
                ") RETURNING id, agent_id, original_uri"
            ),
            {**params, "limit": limit},
        )
    ).all()

    team_pairs = (
        await db.execute(
            text(
                "DELETE FROM qa_pairs WHERE id IN ("  # noqa: S608
                f"  SELECT id FROM qa_pairs WHERE {clause} AND origin = 'team' ORDER BY id LIMIT :limit"
                ") RETURNING id"
            ),
            {**params, "limit": limit},
        )
    ).scalars().all()

    # Notes go too: without the Notes source they could no longer be searched.
    notes = (
        await db.execute(text(f"DELETE FROM agent_notes WHERE {clause} RETURNING id"), params)  # noqa: S608
    ).scalars().all()

    orphans = (
        await db.execute(
            text(
                "DELETE FROM documents WHERE id IN ("  # noqa: S608
                "  SELECT id FROM documents"
                f"  WHERE {clause} AND parent_doc_id IS NULL ORDER BY id LIMIT :limit"
                ") RETURNING id"
            ),
            {**params, "limit": limit},
        )
    ).scalars().all()

    await db.commit()
    if team_pairs or notes:
        logger.info(
            "Knowledge purge for %s removed %d team Q&A pair(s) and %d agent notes.", user_id, len(team_pairs), len(notes),
        )

    removed = 0
    for row in rows:
        if await discard_original(row.original_uri, ref=str(row.id)):
            removed += 1

    for touched in {row.agent_id for row in rows}:
        await purge_agent_cache(touched)

    orphan_clause = f"{clause} AND parent_doc_id IS NULL"
    return PurgeResult(
        deleted=len(rows),
        remaining=(
            await _count(db, "knowledge_sources", clause, params)
            + await _count(db, "documents", orphan_clause, params)
            + await _count(db, "qa_pairs", f"{clause} AND origin = 'team'", params)
            + await _count(db, "agent_notes", clause, params)
        ),
        originals_removed=removed,
        orphan_chunks_removed=len(orphans),
    )


async def purge_agent_cache(agent_id: str) -> int:
    from app.core.cache.layer import agent_key_patterns, delete_keys, guidance_key
    from app.core.improvement.measure import measure_key
    from app.core.improvement.proof import proof_key

    removed = 0
    try:
        removed = await delete_keys(
            agent_key_patterns(agent_id), exact=(guidance_key(agent_id), measure_key(agent_id), proof_key(agent_id)),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not purge cached entries for agent %s: %s", agent_id, exc)
    return removed


async def purge_agents(
    db: AsyncSession, *, user_id: str, limit: int = AGENT_PAGE
) -> PurgeResult:
    clause, params = _scope(user_id, None)

    deleted_ids = (
        await db.execute(
            text(
                "DELETE FROM agents WHERE id IN ("  # noqa: S608
                f"  SELECT id FROM agents WHERE {clause} ORDER BY id LIMIT :limit"
                ") RETURNING id"
            ),
            {**params, "limit": limit},
        )
    ).scalars().all()

    await db.commit()

    for agent_id in deleted_ids:
        await purge_agent_cache(str(agent_id))

    return PurgeResult(
        deleted=len(deleted_ids),
        remaining=await _count(db, "agents", clause, params),
    )


async def purge_unbound_connections(db: AsyncSession, *, user_id: str) -> int:
    """agent_id is nullable, so the agent cascade misses this row, which holds an encrypted store token."""
    removed = (
        await db.execute(
            text(
                "DELETE FROM shopify_connections WHERE user_id = :user_id RETURNING id"
            ),
            {"user_id": user_id},
        )
    ).scalars().all()
    await db.commit()
    if removed:
        logger.info(
            "Removed %d Shopify connection(s) for %s that no agent cascade would "
            "have reached.", len(removed), user_id,
        )
    return len(removed)


async def retained_credit_entries(db: AsyncSession, *, user_id: str) -> int:
    row = await db.execute(
        text("SELECT count(*) FROM credit_ledger WHERE user_id = :user_id"),
        {"user_id": user_id},
    )
    return int(row.scalar() or 0)


async def purge_account(db: AsyncSession, *, user_id: str) -> dict:
    """Order matters: originals and Redis buffers go while rows still name them, so agents go last."""
    knowledge = await purge_knowledge(db, user_id=user_id)
    conversations = await purge_conversations(db, user_id=user_id)

    agents = PurgeResult(
        deleted=0,
        remaining=await _count(db, "agents", "user_id = :user_id", {"user_id": user_id}),
    )
    if knowledge.complete and conversations.complete:
        agents = await purge_agents(db, user_id=user_id)
        await purge_unbound_connections(db, user_id=user_id)

    remaining = knowledge.remaining + conversations.remaining + agents.remaining

    return {
        "knowledge": knowledge.as_dict(),
        "conversations": conversations.as_dict(),
        "agents": agents.as_dict(),
        "remaining": remaining,
        "complete": remaining == 0,
        "credit_entries_retained": await retained_credit_entries(db, user_id=user_id),
    }
