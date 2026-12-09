"""The account always comes from the resolved agent, never from the request."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.agent.runtime import AgentRuntime
from app.llm.completion import strip_thought_tags
from app.core.chat.request_reads import AgentAndConversation
from app.core.inbox import delivery
from app.core.inbox.email_alert_limits import alert_client_scope
from app.core.memory.short_term import ShortTermMemory
from app.db.models import Agent, Conversation, Message
from app.core.time import utc_now
from app.db.base import after_commit, commits_at_end

logger = logging.getLogger(__name__)

COMPRESSION_THRESHOLD = 10

HISTORY_FALLBACK_LIMIT = COMPRESSION_THRESHOLD * 2


@dataclass
class ChatOutcome:
    conversation_id: str
    message: str
    confidence_score: float = 0.0
    confidence_action: str = "unknown"
    confidence_factors: dict = field(default_factory=dict)
    confidence_reasoning: str = ""
    citations: list[dict] = field(default_factory=list)
    classification: dict = field(default_factory=dict)
    follow_up_question: str | None = None
    faithfulness_verdict: str | None = None
    escalation: dict | None = None
    trace_id: str | None = None
    response_type: str | None = None
    tool_calls: list[dict] | None = None
    runtime_version: str | None = None


async def resolve_agent(db: AsyncSession, agent_id: str | None, user_id: str) -> Agent:
    if agent_id:
        result = await db.execute(select(Agent).where(Agent.id == agent_id))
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


def dashboard_visitor(user_id: str) -> str:
    return f"dashboard:{user_id}"


async def _load_conversation(
    db: AsyncSession, conversation_id: str | None, agent: Agent, source: str,
    visitor_id: str | None, read: AgentAndConversation | None = None,
) -> tuple[Conversation, bool]:
    """Resumes only when account, agent and visitor all match; a foreign id starts a fresh chat, never an error."""
    existing = None
    if read is not None:
        existing = read.conversation
    elif conversation_id and visitor_id:
        try:
            conv_uuid = uuid.UUID(conversation_id)
        except ValueError:
            conv_uuid = None

        if conv_uuid is not None:
            result = await db.execute(
                select(Conversation).where(
                    Conversation.id == conv_uuid,
                    Conversation.user_id == agent.user_id,
                    Conversation.agent_id == agent.id,
                    Conversation.visitor_id == visitor_id,
                )
            )
            existing = result.scalar_one_or_none()
    if existing:
        existing.last_activity = utc_now()
        return existing, False

    conversation = Conversation(
        user_id=agent.user_id, agent_id=agent.id, source=source, visitor_id=visitor_id,
    )
    db.add(conversation)
    await db.flush()
    return conversation, True


async def _load_history(db: AsyncSession, conversation: Conversation, memory: ShortTermMemory) -> list[dict]:
    conv_id = str(conversation.id)
    buffered = await memory.get_messages(conv_id)
    if buffered:
        return buffered

    # Newest first, then reversed: an ascending LIMIT would return the opening turns, not the latest.
    # Bounded: nothing compresses this path and a visitor controls how long a chat grows.
    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.desc())
        .limit(HISTORY_FALLBACK_LIMIT)
    )
    return [
        {"role": m.role, "content": m.content}
        for m in reversed(result.scalars().all())
    ]


async def _compress_if_long(conv_id: str, memory: ShortTermMemory, db: AsyncSession) -> None:
    summary = await _compress_buffer(conv_id, memory)
    if summary:
        from app.core.memory.long_term import save_conversation_summary

        await save_conversation_summary(conv_id, summary, db)


async def _compress_buffer(conv_id: str, memory: ShortTermMemory) -> str | None:
    messages = await memory.get_messages(conv_id)
    if len(messages) <= COMPRESSION_THRESHOLD:
        return None

    from app.core.memory.compression import ConversationCompressor

    compressed = await ConversationCompressor().compress(messages, preserve_last_n=3)
    if not compressed.is_compressed:
        return None
    if not await memory.replace_prefix(conv_id, messages, compressed.to_messages()):
        return None
    return compressed.summary or None


def _compress_after_response(conv_id: str):
    async def _run() -> None:
        from app.core.memory.long_term import save_conversation_summary
        from app.db.base import get_session_factory

        try:
            summary = await _compress_buffer(conv_id, ShortTermMemory())
            if summary:
                async with get_session_factory()() as session:
                    await save_conversation_summary(conv_id, summary, session)
                    await session.commit()
        except Exception:  # noqa: BLE001 — the answer is delivered; this is upkeep
            logger.exception("Could not compress conversation %s after the response.", conv_id)

    return _run


async def answer_question(
    db: AsyncSession,
    *,
    message: str,
    conversation_id: str | None,
    agent: Agent,
    source: str = "widget",
    visitor_id: str | None = None,
    read: AgentAndConversation | None = None,
    client_ip: str | None = None,
) -> ChatOutcome:
    with alert_client_scope(agent.id, client_ip):
        return await _answer_question(
            db,
            message=message,
            conversation_id=conversation_id,
            agent=agent,
            source=source,
            visitor_id=visitor_id,
            read=read,
        )


async def _answer_question(
    db: AsyncSession,
    *,
    message: str,
    conversation_id: str | None,
    agent: Agent,
    source: str = "widget",
    visitor_id: str | None = None,
    read: AgentAndConversation | None = None,
) -> ChatOutcome:
    memory = ShortTermMemory()
    if source == "dashboard":
        visitor_id = dashboard_visitor(agent.user_id)

    conversation, started = await _load_conversation(db, conversation_id, agent, source, visitor_id, read)
    conv_id = str(conversation.id)

    db.add(Message(conversation_id=conversation.id, role="user", content=message))
    await db.flush()

    history = [] if started else await _load_history(db, conversation, memory)

    if not started and conversation.status == "escalated":
        from app.core.inbox.reply import note_customer_reply

        after_commit(db, lambda: note_customer_reply(conv_id, agent.user_id))
    await memory.append_message(conv_id, {"role": "user", "content": message})

    runtime = AgentRuntime(db)
    state = await runtime.run(
        query=message,
        conversation_id=conv_id,
        user_id=agent.user_id,
        messages=history,
        agent_id=agent.id,
        source=source,
        agent=agent,
        visitor_id=visitor_id,
    )

    if state.get("deferred_persist"):
        after_commit(
            db,
            runtime.persist_later(
                state, state.get("halt") or state.get("response_type") or "unknown",
            ),
        )

    clean_answer, extracted_thought = strip_thought_tags(state.get("answer", ""))
    confidence = state.get("confidence", {})
    verdict = state.get("faithfulness_verdict", "UNCHECKED")
    # Only answers carry a confidence; a hand-off or clarification stores none, not its placeholder.
    answer_confidence = confidence.get("score") if state.get("response_type") == "answer" else None

    db.add(
        Message(
            conversation_id=conversation.id,
            role="assistant",
            content=clean_answer,
            sources=state.get("citations", []),
            confidence_score=answer_confidence,
            faithfulness_verdict=verdict,
        )
    )
    # A streamed answer is committed after the response; a flush here adds a round trip the customer waits for.
    if not commits_at_end(db):
        await db.flush()
    # After commit, wake any open reply channel instead of leaving it to its safety poll.
    after_commit(db, lambda: delivery.publish(conv_id))

    await memory.append_message(conv_id, {"role": "assistant", "content": clean_answer})
    if get_settings().AGENT_PERSIST_AFTER_RESPONSE and runtime.has_real_session():
        after_commit(db, _compress_after_response(conv_id))
    else:
        await _compress_if_long(conv_id, memory, db)
    await memory.increment_usage(agent.user_id, "chat_message")

    return ChatOutcome(
        conversation_id=conv_id,
        message=clean_answer,
        confidence_score=confidence.get("score", 0.0),
        confidence_action=confidence.get("action", "unknown"),
        confidence_factors=confidence.get("factors", {}),
        confidence_reasoning=extracted_thought or confidence.get("reasoning", ""),
        citations=state.get("citations", []),
        classification=state.get("classification", {}),
        follow_up_question=state.get("follow_up_question"),
        faithfulness_verdict=verdict,
        escalation=state.get("escalation"),
        trace_id=state.get("trace_id"),
        response_type=state.get("response_type"),
        tool_calls=state.get("tool_calls"),
        runtime_version=state.get("runtime_version"),
    )
