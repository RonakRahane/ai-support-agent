from __future__ import annotations

import logging
import uuid

from sqlalchemy import func, literal, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.inbox import delivery, transitions
from app.core.memory.short_term import ShortTermMemory
from app.core.time import utc_now
from app.db.models import Conversation, Escalation, Message

logger = logging.getLogger(__name__)

MAX_REPLY_CHARS = 5000


async def send_human_reply(
    db: AsyncSession,
    ticket_id: str,
    user_id: str,
    *,
    author_id: str,
    body: str,
    agent_id: str | None = None,
) -> dict | None:
    if not user_id:
        raise ValueError("Sending a reply requires a tenant. Refusing an unscoped write.")
    if not author_id:
        raise ValueError("A human reply must name its author.")

    text = (body or "").strip()
    if not text:
        raise ValueError("Refusing to send an empty reply.")
    if len(text) > MAX_REPLY_CHARS:
        raise ValueError(f"Reply exceeds {MAX_REPLY_CHARS} characters.")

    # Keep the tenant filter inline: test_query_scoping reads queries statically.
    query = (
        select(Escalation, Conversation)
        .join(Conversation, Conversation.id == Escalation.conversation_id)
        .where(Escalation.ticket_id == ticket_id, Conversation.user_id == user_id)
    )
    if agent_id:
        query = query.where(Conversation.agent_id == agent_id)
    query = query.with_for_update(of=Escalation)

    row = (await db.execute(query)).first()
    if row is None:
        return None

    escalation, conversation = row

    message = Message(
        id=uuid.uuid4(),
        conversation_id=conversation.id,
        role="agent",
        content=text,
        author_id=author_id,
    )
    db.add(message)

    state = transitions.current_state(escalation)
    owner = escalation.assigned_to or author_id

    if state == transitions.ESCALATED:
        transitions.apply_transition(
            db, escalation, transitions.ASSIGNED, actor=author_id,
            reason="Claimed by replying to the customer.", assignee=owner,
        )
        state = transitions.ASSIGNED

    present = await delivery.is_listening(str(conversation.id))

    if state in (transitions.ASSIGNED, transitions.IN_PROGRESS,
                 transitions.WAITING_FOR_CUSTOMER):
        target = (
            transitions.IN_PROGRESS if present else transitions.WAITING_FOR_CUSTOMER
        )
    else:
        target = transitions.ASSIGNED

    transitions.apply_transition(
        db, escalation, target,
        actor=author_id,
        reason="Replied to the customer.",
        assignee=owner,
    )

    first = transitions.record_first_response(escalation)

    conversation.last_activity = utc_now()

    await db.flush()

    await _mirror_into_agent_context(str(conversation.id), text)

    logger.info(
        "Human reply from %s on ticket %s (%d chars)%s — customer %s.",
        author_id, ticket_id, len(text), " — first response" if first else "",
        "is listening" if present else "has left, queued for their return",
    )

    return {
        "id": str(message.id),
        "conversation_id": str(conversation.id),
        "role": "agent",
        "author_id": author_id,
        "content": text,
        "created_at": message.created_at.isoformat() if message.created_at else None,
        "ticket_state": escalation.state,
        "first_response": first,
        "delivery": "live" if present else "queued",
    }


async def send_human_reply_to_conversation(
    db: AsyncSession,
    conversation_id: str,
    user_id: str,
    *,
    author_id: str,
    body: str,
    agent_id: str | None = None,
) -> dict | None:
    if not user_id:
        raise ValueError("Sending a reply requires a tenant. Refusing an unscoped write.")
    try:
        conv_uuid = uuid.UUID(conversation_id)
    except ValueError:
        return None

    # Keep the tenant filter inline: test_query_scoping reads queries statically.
    conv_query = select(Conversation).where(
        Conversation.id == conv_uuid, Conversation.user_id == user_id,
    )
    if agent_id:
        conv_query = conv_query.where(Conversation.agent_id == agent_id)
    conversation = (await db.execute(conv_query)).scalar_one_or_none()
    if conversation is None:
        return None

    existing = (
        await db.execute(
            select(Escalation)
            .where(Escalation.conversation_id == conversation.id)
            .order_by(Escalation.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if existing is None or transitions.current_state(existing) == transitions.CLOSED:
        from app.tools.escalation import EscalationHandler

        last = (
            await db.execute(
                select(Message.content)
                .where(Message.conversation_id == conversation.id, Message.role == "user")
                .order_by(Message.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none() or ""
        ticket = await EscalationHandler(db).create(
            conversation_id=str(conversation.id),
            query=last[:2000],
            reason="Agent replied from chat logs.",
            confidence_score=0.0,
            classification={"category": "human_takeover"},
            docs_searched=[],
            reason_code="human_takeover",
            notify=False,
        )
        conversation.status = "escalated"
        await db.flush()
        ticket_id = ticket["ticket_id"]
    else:
        ticket_id = existing.ticket_id

    return await send_human_reply(
        db, ticket_id, user_id, author_id=author_id, body=body, agent_id=agent_id,
    )


async def _mirror_into_agent_context(conversation_id: str, text: str) -> None:
    """History reads Redis first: append only to a warm buffer, or it shadows the Postgres fallback."""
    try:
        memory = ShortTermMemory()
        buffered = await memory.get_messages(conversation_id)
        if not buffered:
            return
        buffered.append({"role": "agent", "content": text})
        await memory.save_messages(conversation_id, buffered)
    except Exception:  # noqa: BLE001 - a warm cache is never worth a failed reply
        logger.warning(
            "Could not mirror the human reply into conversation %s's buffer; the "
            "agent's next turn may not see it until the buffer expires.",
            conversation_id, exc_info=True,
        )


async def record_feedback(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    agent_run_id: str,
    rating: str,
    comment: str = "",
    source: str = "widget",
) -> dict:
    if rating not in ("up", "down"):
        raise ValueError(f"Unknown rating {rating!r}; expected 'up' or 'down'.")
    if source not in ("widget", "playground", "inbox"):
        raise ValueError(f"Unknown feedback source {source!r}.")
    if not user_id:
        raise ValueError("Recording feedback requires a tenant. Refusing an unscoped write.")

    from app.db.models import AgentRun, AnswerFeedback

    # Only user_id is verified, so the run is looked up under it; else anyone could rate another merchant's answers.
    owned = (
        await db.execute(
            select(AgentRun.id, AgentRun.conversation_id).where(
                AgentRun.id == agent_run_id,
                AgentRun.user_id == user_id,
                AgentRun.agent_id == agent_id,
            )
        )
    ).one_or_none()
    if owned is None:
        return None

    # One upsert, not read-then-write: a rating and a comment arrive together and would race into a unique violation.
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    stmt = (
        pg_insert(AnswerFeedback.__table__)
        .values(
            user_id=user_id,
            agent_id=agent_id,
            agent_run_id=agent_run_id,
            conversation_id=owned.conversation_id,
            rating=rating,
            comment=comment or None,
            source=source,
        )
        .on_conflict_do_update(
            index_elements=["agent_run_id", "source"],
            set_={"rating": rating, "comment": func.coalesce(literal(comment or None), AnswerFeedback.__table__.c.comment)},
        )
        # xmax = 0 marks a row inserted rather than updated in an upsert's RETURNING.
        .returning(
            AnswerFeedback.__table__.c.id,
            AnswerFeedback.__table__.c.created_at,
            literal_column("xmax = 0").label("inserted"),
        )
    )
    row = (await db.execute(stmt)).one()
    await db.flush()

    if rating == "down":
        logger.info(
            "Thumbs-down on run %s (agent %s, source %s).", agent_run_id, agent_id, source
        )

    return {
        "id": str(row.id),
        "rating": rating,
        "updated": not row.inserted,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


async def note_customer_reply(conversation_id: str, user_id: str) -> None:
    from app.db.base import get_session_factory

    try:
        async with get_session_factory()() as db:
            escalation = (
                await db.execute(
                    select(Escalation)
                    .join(Conversation, Conversation.id == Escalation.conversation_id)
                    .where(
                        Conversation.id == uuid.UUID(conversation_id),
                        Conversation.user_id == user_id,
                        Escalation.state == transitions.WAITING_FOR_CUSTOMER,
                    )
                    .order_by(Escalation.created_at.desc())
                    .limit(1)
                    .with_for_update(of=Escalation)
                )
            ).scalars().first()
            if escalation is None:
                return

            transitions.apply_transition(
                db,
                escalation,
                transitions.IN_PROGRESS,
                actor="customer",
                actor_kind="system",
                reason="The customer replied.",
                assignee=escalation.assigned_to,
            )
            await db.commit()
            logger.info(
                "Ticket %s moved to IN_PROGRESS: the customer replied.", escalation.ticket_id
            )
    except Exception:  # noqa: BLE001
        logger.exception(
            "Could not move the ticket for conversation %s after a customer reply.",
            conversation_id,
        )
