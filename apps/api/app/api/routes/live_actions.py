"""Every route needs a widget session, a registered origin and a conversation the visitor owns."""

from __future__ import annotations

import asyncio
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.routes.live import _authorise, _rate_limited, stream_sessions
from app.core.inbox.email_alert_limits import (
    HANDOFF_RATE_LIMITED_MESSAGE,
    alert_client_scope,
    hash_alert_client_ip,
)
from app.core.security import rate_limit, rate_limit_http
from app.db.base import after_commit
from app.db.models import Conversation
from app.workers.jobs import enqueue_escalation_alert

router = APIRouter(prefix="/api/v1/public", tags=["widget"])

# Seconds between looks for a run still being written after its answer went out (about 6 s in all).
RUN_PERSIST_WAITS = (0.25, 0.5, 1.0, 1.5, 2.5)


class FeedbackBody(BaseModel):
    run_ref: str = Field(min_length=6, max_length=100)
    rating: str = Field(pattern="^(up|down)$")
    comment: str = Field(default="", max_length=500)


class HandoffBody(BaseModel):
    email: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=1000)


@router.post("/conversations/{conversation_id}/feedback")
async def rate_answer(
    conversation_id: str,
    body: FeedbackBody,
    http_request: Request,
    authorization: str | None = Header(default=None),
    origin: str | None = Header(default=None),
    session_factory=Depends(stream_sessions),
):
    session, decision = await _authorise(conversation_id, authorization, origin, http_request, session_factory)
    if not decision.allowed:
        return _rate_limited(decision)

    from app.core.inbox.reply import record_feedback
    from app.db.models import AgentRun

    owned_run = select(AgentRun).where(
        AgentRun.trace_id == body.run_ref,
        AgentRun.conversation_id == uuid.UUID(conversation_id),
        AgentRun.agent_id == session.agent_id,
    )
    # The run row is written just after the answer, so a quick rating can arrive first; each look is a short session.
    for delay in (*RUN_PERSIST_WAITS, None):
        async with session_factory() as db:
            run = (await db.execute(owned_run)).scalar_one_or_none()
        if run is not None or delay is None:
            break
        await asyncio.sleep(delay)
    if run is None:
        raise HTTPException(status_code=404, detail="No such answer.")
    async with session_factory() as db:
        recorded = await record_feedback(
            db,
            user_id=run.user_id,
            agent_id=run.agent_id,
            agent_run_id=str(run.id),
            rating=body.rating,
            comment=body.comment.strip(),
            source="widget",
        )
        await db.commit()
    return {"rating": body.rating, "recorded": recorded is not None}


@router.post("/conversations/{conversation_id}/handoff")
async def request_a_person(
    conversation_id: str,
    body: HandoffBody,
    http_request: Request,
    authorization: str | None = Header(default=None),
    origin: str | None = Header(default=None),
    session_factory=Depends(stream_sessions),
):
    session, decision = await _authorise(conversation_id, authorization, origin, http_request, session_factory)
    if not decision.allowed:
        return _rate_limited(decision)

    from app.core.agent.handoff import (
        CUSTOMER_REQUESTED, customer_message, plausible_email, with_contact,
    )
    from app.db.models import Agent, Escalation, Message
    from app.tools.escalation import EscalationHandler, HandoffRateLimited

    contact = body.email.strip()
    if contact and not plausible_email(contact):
        raise HTTPException(status_code=422, detail="That does not look like an email address.")

    client_addr = rate_limit.client_ip(http_request)
    ip_hash = hash_alert_client_ip(session.agent_id, client_addr)

    conversation_uuid = uuid.UUID(conversation_id)
    async with session_factory() as db:
        owned = select(Conversation.id).where(
            Conversation.id == conversation_uuid,
            Conversation.agent_id == session.agent_id,
        )
        available = bool(
            (
                await db.execute(
                    select(Agent.support_available).where(Agent.id == session.agent_id)
                )
            ).scalar()
        )

        existing = (
            await db.execute(
                select(Escalation).where(
                    Escalation.conversation_id.in_(owned),
                    Escalation.status.in_(("pending", "assigned")),
                ).order_by(Escalation.created_at.desc())
            )
        ).scalars().first()
        if existing is not None:
            if contact:
                existing.context, existing.reason = with_contact(
                    existing.context, existing.reason, contact
                )
                if isinstance(getattr(db, "info", None), dict):
                    after_commit(
                        db,
                        lambda tid=existing.ticket_id, iph=ip_hash: enqueue_escalation_alert(
                            tid, client_ip_hash=iph
                        ),
                    )
                await db.commit()
            return {
                "ticket_id": existing.ticket_id,
                "message": customer_message(CUSTOMER_REQUESTED, ticket_id=existing.ticket_id, human_available=available),
                "human_available": available,
                "already_open": True,
            }

        last = (
            await db.execute(
                select(Message.content).where(
                    Message.conversation_id.in_(owned), Message.role == "user",
                ).order_by(Message.created_at.desc()).limit(1)
            )
        ).scalar_one_or_none() or ""
        detail = body.note.strip()
        reason = "The customer asked to speak to a person from the chat widget."
        if detail:
            reason += f" They said: {detail[:500]}"
        if contact:
            reason += f" Contact: {contact}"
        should_notify = available or bool(contact or detail or last)
        try:
            with alert_client_scope(session.agent_id, client_addr):
                ticket = await EscalationHandler(db).create(
                    conversation_id=conversation_id,
                    query=(detail or last)[:2000],
                    reason=reason,
                    confidence_score=0.0,
                    classification={"category": "human_requested", "contact": contact} if contact else {"category": "human_requested"},
                    docs_searched=[],
                    reason_code=CUSTOMER_REQUESTED,
                    notify=should_notify,
                )
        except HandoffRateLimited as exc:
            return rate_limit_http.rate_limited_response(
                exc.decision, HANDOFF_RATE_LIMITED_MESSAGE
            )
        await db.execute(
            Conversation.__table__.update()
            .where(
                Conversation.id == conversation_uuid,
                Conversation.agent_id == session.agent_id,
            )
            .values(status="escalated")
        )
        await db.commit()
    return {
        "ticket_id": ticket.get("ticket_id"),
        "message": customer_message(CUSTOMER_REQUESTED, ticket_id=ticket.get("ticket_id"), human_available=available),
        "human_available": available,
        "already_open": False,
    }
