from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.core.inbox import delivery, service, transitions
from app.workers import enqueue_reply_draft, enqueue_sentiment_scan
from app.db.base import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/inbox", tags=["inbox"])

# Same text for 'no such ticket' and 'not your ticket'; a distinct one would confirm existence.
_NOT_FOUND = "No such ticket."


# Lives here, not in inbox_actions, because the OpenAPI schema name includes the module (gaps.py has one too).
class ResolveRequest(BaseModel):
    notes: str = Field(default="", max_length=5000)


class ReplyRequest(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class FeedbackRequest(BaseModel):
    agent_run_id: str
    agent_id: str
    rating: str = Field(pattern="^(up|down)$")
    comment: str = Field(default="", max_length=2000)
    source: str = Field(default="inbox", pattern="^(widget|playground|inbox)$")


@router.get("")
async def list_inbox(
    status: str | None = Query(
        default="open",
        pattern="^(all|open|pending|assigned|resolved|closed)$",
    ),
    state: str | None = Query(
        default=None,
        pattern="^(ESCALATED|ASSIGNED|IN_PROGRESS|WAITING_FOR_CUSTOMER|RESOLVED|CLOSED)$",
    ),
    queue: str | None = Query(default=None, max_length=60),
    agent_id: str | None = Query(default=None),
    priority: str | None = Query(default=None, pattern="^(critical|high|medium|low)$"),
    sentiment: str | None = Query(
        default=None,
        pattern="^(positive|neutral|negative|frustrated|unknown|unscored)$",
    ),
    assignee: str | None = Query(default=None, max_length=255),
    min_age_hours: float | None = Query(default=None, ge=0, le=8760),
    max_age_hours: float | None = Query(default=None, ge=0, le=8760),
    order: str = Query(default="priority", pattern="^(priority|newest)$"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        tickets = await service.list_escalations(
            db, user.id, agent_id=agent_id, status=status, state=state, queue=queue,
            priority=priority, sentiment=sentiment, assignee=assignee,
            min_age_hours=min_age_hours, max_age_hours=max_age_hours,
            limit=limit, offset=offset, order=order,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"tickets": tickets, "count": len(tickets)}


@router.get("/counts")
async def inbox_counts(
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return await service.count_by_status(db, user.id, agent_id=agent_id)


@router.get("/{ticket_id}")
async def get_ticket(
    ticket_id: str,
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    ticket = await service.get_escalation(db, ticket_id, user.id, agent_id=agent_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)

    if ticket.get("agent_id"):
        await enqueue_sentiment_scan(
            user_id=user.id,
            agent_id=ticket["agent_id"],
            conversation_id=ticket["conversation_id"],
        )
    return ticket


def _queue_reply_side_effects(
    background: BackgroundTasks, *, user_id: str, message: dict,
) -> None:
    background.add_task(delivery.publish, message["conversation_id"])
    background.add_task(_draft_from_reply, user_id=user_id, message_id=message["id"])


@router.post("/{ticket_id}/reply")
async def reply_to_customer(
    ticket_id: str,
    body: ReplyRequest,
    background: BackgroundTasks,
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        message = await service.send_human_reply(
            db, ticket_id, user.id, author_id=user.id, body=body.body, agent_id=agent_id,
        )
    except transitions.IllegalTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if message is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)

    _queue_reply_side_effects(background, user_id=user.id, message=message)
    return message


@router.post("/conversations/{conversation_id}/reply")
async def reply_to_conversation(
    conversation_id: str,
    body: ReplyRequest,
    background: BackgroundTasks,
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        message = await service.send_human_reply_to_conversation(
            db, conversation_id, user.id, author_id=user.id, body=body.body, agent_id=agent_id,
        )
    except transitions.IllegalTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if message is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    _queue_reply_side_effects(background, user_id=user.id, message=message)
    return message


async def _draft_from_reply(*, user_id: str, message_id: str) -> None:
    try:
        if await enqueue_reply_draft(user_id=user_id, message_id=message_id) is not None:
            return

        from app.db.base import get_session_factory
        from app.workers.improvement_jobs import draft_from_reply_once

        async with get_session_factory()() as session:
            await draft_from_reply_once(session, user_id=user_id, message_id=message_id)
            await session.commit()
    except Exception:
        logger.exception("Could not draft a suggestion from reply %s.", message_id)


@router.post("/feedback")
async def submit_feedback(
    body: FeedbackRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        recorded = await service.record_feedback(
            db,
            user_id=user.id,
            agent_id=body.agent_id,
            agent_run_id=body.agent_run_id,
            rating=body.rating,
            comment=body.comment,
            source=body.source,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if recorded is None:
        # Not 403: the same answer a nonexistent run gets, so this cannot enumerate another merchant's runs.
        raise HTTPException(status_code=404, detail="Run not found.")
    return recorded


@router.get("/{ticket_id}/history")
async def ticket_history(
    ticket_id: str,
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    ticket = await service.get_escalation(db, ticket_id, user.id, agent_id=agent_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)
    return {"ticket_id": ticket_id, "history": ticket["history"]}
