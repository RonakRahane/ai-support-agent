from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.improvement.preference_pairs import (
    _exchange_at,
    _exchange_before,
    human_reply_pair,
    memory_pairs,
    thumbs_down_pair,
)
from app.core.improvement.preferences import (
    MIN_TEXT_CHARS,
    DatasetStats,
    PreferenceDataset,
    PreferencePair,
    pii_reason,
)
from app.core.time import utc_now
from app.db.base import get_session_factory
from app.db.models import (
    AgentMemory,
    AgentMemoryVersion,
    AgentRun,
    AnswerFeedback,
    Conversation,
    Message,
)

logger = logging.getLogger(__name__)


DEFAULT_WINDOW_DAYS = 180

DEFAULT_MAX_PAIRS = 500


def admit(pairs: Iterable[PreferencePair], stats: DatasetStats) -> list[PreferencePair]:
    kept: list[PreferencePair] = []
    for pair in pairs:
        stats.considered += 1

        longest = max((len(t) for t in pair.texts()), default=0)
        if longest < MIN_TEXT_CHARS:
            stats.dropped_empty += 1
            continue

        found = pii_reason(pair)
        if found is not None:
            stats.dropped_pii[found] = stats.dropped_pii.get(found, 0) + 1
            # Only the detector label is logged: a log line is a copy of the data without any of its protections.
            logger.info(
                "Preference pair from %s dropped: contains %s.", pair.signal, found
            )
            continue

        kept.append(pair)
        stats.emitted += 1
        stats.by_signal[pair.signal] = stats.by_signal.get(pair.signal, 0) + 1
    return kept


async def build_dataset(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    window_days: int = DEFAULT_WINDOW_DAYS,
    max_pairs: int = DEFAULT_MAX_PAIRS,
) -> PreferenceDataset:
    """Scoped by tenant and agent; rebuilt on every call so deleted conversations leave no stored copy."""
    since = utc_now() - timedelta(days=window_days)
    stats = DatasetStats()
    collected: list[PreferencePair] = []

    kwargs = {"user_id": user_id, "agent_id": agent_id, "since": since, "limit": max_pairs}
    factory = get_session_factory()
    async with factory() as feedback_db, factory() as reply_db:
        memory, feedback, replies = await asyncio.gather(
            _memory_signals(db, **kwargs),
            _feedback_signals(feedback_db, **kwargs),
            _reply_signals(reply_db, **kwargs),
        )
    collected.extend(memory)
    collected.extend(feedback)
    collected.extend(replies)

    collected.sort(key=lambda p: p.occurred_at or since, reverse=True)
    pairs = admit(collected[:max_pairs], stats)

    logger.info(
        "Preference dataset for agent %s: %d pair(s) from %d decision(s), %d dropped for PII.",
        agent_id, stats.emitted, stats.considered, sum(stats.dropped_pii.values()),
    )
    return PreferenceDataset(
        agent_id=agent_id, pairs=pairs, stats=stats, built_at=utc_now()
    )


async def _memory_signals(
    db: AsyncSession, *, user_id: str, agent_id: str, since: datetime, limit: int,
) -> list[PreferencePair]:
    entries = (
        await db.execute(
            select(AgentMemory)
            .where(
                AgentMemory.agent_id == agent_id,
                AgentMemory.user_id == user_id,
                AgentMemory.status.in_(("active", "archived")),
                AgentMemory.updated_at >= since,
            )
            .order_by(AgentMemory.updated_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    if not entries:
        return []

    versions = (
        await db.execute(
            select(AgentMemoryVersion)
            .where(AgentMemoryVersion.memory_id.in_([e.id for e in entries]))
            .order_by(AgentMemoryVersion.version.asc())
        )
    ).scalars().all()

    grouped: dict[str, list[AgentMemoryVersion]] = {}
    for version in versions:
        grouped.setdefault(str(version.memory_id), []).append(version)

    pairs: list[PreferencePair] = []
    for entry in entries:
        pairs.extend(memory_pairs(entry, grouped.get(str(entry.id), [])))
    return pairs


async def _feedback_signals(
    db: AsyncSession, *, user_id: str, agent_id: str, since: datetime, limit: int,
) -> list[PreferencePair]:
    rows = (
        await db.execute(
            select(AnswerFeedback, AgentRun)
            .join(AgentRun, AnswerFeedback.agent_run_id == AgentRun.id)
            .where(
                AnswerFeedback.agent_id == agent_id,
                AnswerFeedback.user_id == user_id,
                AnswerFeedback.rating == "down",
                AnswerFeedback.created_at >= since,
            )
            .order_by(AnswerFeedback.created_at.desc())
            .limit(limit)
        )
    ).all()
    if not rows:
        return []

    transcripts = await _transcripts(
        db, [run.conversation_id for _, run in rows], user_id=user_id, agent_id=agent_id,
    )

    pairs: list[PreferencePair] = []
    for feedback, run in rows:
        exchange = _exchange_at(
            transcripts.get(str(run.conversation_id), []),
            at=run.created_at,
            conversation_id=str(run.conversation_id),
            run_id=str(run.id),
            rag_stages=run.rag_stages,
        )
        if exchange is None:
            continue
        pairs.append(
            thumbs_down_pair(
                exchange,
                comment=feedback.comment or "",
                source=feedback.source or "widget",
                feedback_id=str(feedback.id),
            )
        )
    return pairs


async def _reply_signals(
    db: AsyncSession, *, user_id: str, agent_id: str, since: datetime, limit: int,
) -> list[PreferencePair]:
    replies = (
        await db.execute(
            select(Message)
            .join(Conversation, Message.conversation_id == Conversation.id)
            .where(
                Conversation.agent_id == agent_id,
                Conversation.user_id == user_id,
                Message.role == "agent",
                Message.author_id.isnot(None),
                Message.created_at >= since,
            )
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    if not replies:
        return []

    conversation_ids = {r.conversation_id for r in replies}
    transcripts = await _transcripts(
        db, list(conversation_ids), user_id=user_id, agent_id=agent_id,
    )
    runs = await _runs_for(db, list(conversation_ids), user_id=user_id, agent_id=agent_id)

    pairs: list[PreferencePair] = []
    for reply in replies:
        messages = transcripts.get(str(reply.conversation_id), [])
        exchange = _exchange_before(
            messages,
            reply=reply,
            conversation_id=str(reply.conversation_id),
            runs=runs.get(str(reply.conversation_id), []),
        )
        if exchange is None:
            continue
        pairs.append(
            human_reply_pair(
                exchange,
                reply=reply.content or "",
                author_id=reply.author_id or "",
                message_id=str(reply.id),
            )
        )
    return pairs


async def _transcripts(
    db: AsyncSession, conversation_ids: Sequence, *, user_id: str, agent_id: str,
) -> dict[str, list[Message]]:
    """Scoped through conversations even for pre-scoped ids; kept inline so the scoping test sees it."""
    unique = list({str(cid): cid for cid in conversation_ids if cid}.values())
    if not unique:
        return {}

    rows = (
        await db.execute(
            select(Message)
            .join(Conversation, Message.conversation_id == Conversation.id)
            .where(
                Message.conversation_id.in_(unique),
                Conversation.user_id == user_id,
                Conversation.agent_id == agent_id,
            )
            .order_by(Message.created_at.asc())
        )
    ).scalars().all()

    grouped: dict[str, list[Message]] = {}
    for message in rows:
        grouped.setdefault(str(message.conversation_id), []).append(message)
    return grouped


async def _runs_for(
    db: AsyncSession, conversation_ids: Sequence, *, user_id: str, agent_id: str,
) -> dict[str, list[AgentRun]]:
    unique = list({str(cid): cid for cid in conversation_ids if cid}.values())
    if not unique:
        return {}

    rows = (
        await db.execute(
            select(AgentRun)
            .where(
                AgentRun.conversation_id.in_(unique),
                AgentRun.user_id == user_id,
                AgentRun.agent_id == agent_id,
            )
            .order_by(AgentRun.created_at.asc())
        )
    ).scalars().all()

    grouped: dict[str, list[AgentRun]] = {}
    for run in rows:
        grouped.setdefault(str(run.conversation_id), []).append(run)
    return grouped
