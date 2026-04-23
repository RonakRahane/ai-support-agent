from __future__ import annotations

import logging
import time

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Conversation,
    Escalation,
)
from app.workers.jobs import SCORE_SENTIMENT, SWEEP_SENTIMENT
from app.workers.runner import (
    _as_uuid,
    _guarded,
    _session_factory,
)

logger = logging.getLogger(__name__)


# Only the LLM classifier makes a real reading; the other paths hardcode neutral, so they are stored as unknown.
SENTIMENT_READING_CLASSIFIERS = ("llm",)

LLM_SENTIMENT_CONFIDENCE = 0.6

SENTIMENT_WINDOW_DAYS = 14

# Newer messages wait: the classification trace may not be written yet, and an unknown mark sticks.
SENTIMENT_GRACE_SECONDS = 60

SENTIMENT_BATCH = 200

SENTIMENT_MAX_AGENTS_PER_SWEEP = 25

_SENTIMENT_SCORE_SQL = """
    CASE p.reading
        WHEN 'positive'   THEN 1.0
        WHEN 'neutral'    THEN 0.0
        WHEN 'negative'   THEN -0.5
        WHEN 'frustrated' THEN -1.0
        ELSE NULL
    END
"""

_PENDING_AGENTS_SQL = """
SELECT c.user_id, c.agent_id, count(*) AS pending
FROM messages m
JOIN conversations c ON c.id = m.conversation_id
WHERE m.role = 'user'
  AND m.sentiment_label IS NULL
  AND m.created_at >= now() - make_interval(days => :window_days)
  AND m.created_at <= now() - make_interval(secs => :grace_seconds)
GROUP BY c.user_id, c.agent_id
ORDER BY pending DESC
LIMIT :max_agents
"""

# Tenant scope is the join to conversations (messages has no user_id).
# The LEFT JOIN marks a message with no trace unknown once; DISTINCT ON keeps the trace closest in time.
_HARVEST_SQL = f"""
WITH target AS (
    SELECT m.id, m.conversation_id, m.content, m.created_at
    FROM messages m
    JOIN conversations c ON c.id = m.conversation_id
    WHERE c.user_id = :user_id
      AND c.agent_id = :agent_id
      AND m.role = 'user'
      AND m.sentiment_label IS NULL
      AND m.created_at >= now() - make_interval(days => :window_days)
      AND m.created_at <= now() - make_interval(secs => :grace_seconds)
      AND (:all_conversations OR m.conversation_id = ANY(CAST(:conversation_ids AS uuid[])))
    ORDER BY m.created_at DESC
    LIMIT :batch
),
paired AS (
    SELECT DISTINCT ON (tg.id)
        tg.id AS message_id,
        CASE
            WHEN t.output_data->>'classifier' = ANY(CAST(:reading_classifiers AS text[]))
             AND t.output_data->>'sentiment' IN ('positive','neutral','negative','frustrated')
            THEN t.output_data->>'sentiment'
            ELSE 'unknown'
        END AS reading
    FROM target tg
    LEFT JOIN decision_traces t
           ON t.conversation_id = tg.conversation_id
          AND t.action = 'classified'
          AND t.input_data->>'query' = tg.content
    ORDER BY tg.id,
             abs(extract(epoch FROM (t.created_at - tg.created_at))) NULLS LAST
)
UPDATE messages m
SET sentiment_label      = p.reading,
    sentiment_score      = {_SENTIMENT_SCORE_SQL},
    sentiment_confidence = CASE WHEN p.reading = 'unknown' THEN 0.0 ELSE :confidence END,
    sentiment_source     = CASE WHEN p.reading = 'unknown' THEN 'unknown' ELSE 'trace' END,
    sentiment_at         = now()
FROM paired p
WHERE m.id = p.message_id
RETURNING m.conversation_id
"""


async def harvest_message_sentiment(
    session: AsyncSession, *, user_id: str, agent_id: str,
    conversation_ids: list[str] | None = None, batch: int = SENTIMENT_BATCH,
) -> list[str]:
    if not user_id or not agent_id:
        raise ValueError("Sentiment scoring requires a tenant. Refusing an unscoped write.")

    rows = (
        await session.execute(
            text(_HARVEST_SQL),
            {
                "user_id": user_id,
                "agent_id": agent_id,
                "window_days": SENTIMENT_WINDOW_DAYS,
                "grace_seconds": SENTIMENT_GRACE_SECONDS,
                "batch": batch,
                "confidence": LLM_SENTIMENT_CONFIDENCE,
                "reading_classifiers": list(SENTIMENT_READING_CLASSIFIERS),
                "all_conversations": conversation_ids is None,
                "conversation_ids": [str(c) for c in (conversation_ids or [])],
            },
        )
    ).all()
    return sorted({str(row[0]) for row in rows})


async def _roll_up_threads(
    session: AsyncSession, *, user_id: str, agent_id: str, conversation_ids: list[str],
) -> int:
    if not conversation_ids:
        return 0

    from app.core.inbox.sentiment_trend import roll_up_sentiment

    threads = (
        await session.execute(
            select(Escalation)
            .join(Conversation, Conversation.id == Escalation.conversation_id)
            .where(
                Conversation.user_id == user_id,
                Conversation.agent_id == agent_id,
                Escalation.conversation_id.in_([_as_uuid(c) for c in conversation_ids]),
            )
        )
    ).scalars().all()

    for thread in threads:
        await roll_up_sentiment(session, thread)
    return len(threads)


async def score_sentiment_job(
    ctx: dict, *, user_id: str, agent_id: str, conversation_id: str,
) -> int:
    async def work() -> int:
        async with _session_factory()() as session:
            touched = await harvest_message_sentiment(
                session, user_id=user_id, agent_id=agent_id,
                conversation_ids=[conversation_id],
            )
            await _roll_up_threads(
                session, user_id=user_id, agent_id=agent_id,
                conversation_ids=[conversation_id],
            )
            await session.commit()
            return len(touched)

    return await _guarded(
        ctx,
        name=SCORE_SENTIMENT,
        kind="sentiment",
        ref=str(conversation_id),
        work=work,
        detail={"conversation_id": str(conversation_id), "agent_id": agent_id,
                "user_id": user_id},
    )


async def sweep_sentiment_job(ctx: dict) -> int:
    async def work() -> int:
        scored = 0
        async with _session_factory()() as session:
            pending = (
                await session.execute(
                    text(_PENDING_AGENTS_SQL),
                    {
                        "window_days": SENTIMENT_WINDOW_DAYS,
                        "grace_seconds": SENTIMENT_GRACE_SECONDS,
                        "max_agents": SENTIMENT_MAX_AGENTS_PER_SWEEP,
                    },
                )
            ).all()

            for user_id, agent_id, _count in pending:
                touched = await harvest_message_sentiment(
                    session, user_id=user_id, agent_id=agent_id,
                )
                await _roll_up_threads(
                    session, user_id=user_id, agent_id=agent_id,
                    conversation_ids=touched,
                )
                scored += len(touched)

            if scored:
                await session.commit()
                logger.info(
                    "Sentiment sweep scored messages across %d conversation(s) "
                    "for %d agent(s).", scored, len(pending),
                )
        return scored

    return await _guarded(
        ctx,
        name=SWEEP_SENTIMENT,
        kind="sentiment",
        ref=f"sweep:{int(time.time() // 60)}",
        work=work,
        detail={"scope": "per-agent"},
    )
