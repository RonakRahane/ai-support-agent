from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.routes.inbox import _NOT_FOUND, ResolveRequest
from app.core.inbox import ticket_actions, transitions
from app.db.base import get_db
from app.workers import enqueue_ticket_learning

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/inbox", tags=["inbox"])


class AssignRequest(BaseModel):
    assignee: str = Field(default="", max_length=255)


class ReopenRequest(BaseModel):
    reason: str = Field(default="", max_length=2000)


class TransitionRequest(BaseModel):
    """For states without a verb; resolving through here skips the learning job that /resolve enqueues."""

    to_state: str = Field(pattern="^(ASSIGNED|IN_PROGRESS|WAITING_FOR_CUSTOMER|RESOLVED|CLOSED|ESCALATED)$")
    reason: str = Field(default="", max_length=2000)
    assignee: str = Field(default="", max_length=255)


class SentimentOverrideRequest(BaseModel):
    label: str = Field(pattern="^(positive|neutral|negative|frustrated|unknown)$")


@router.post("/{ticket_id}/assign")
async def assign_ticket(
    ticket_id: str,
    body: AssignRequest,
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        ticket = await ticket_actions.assign(
            db, ticket_id, user.id, assignee=body.assignee or user.id, agent_id=agent_id,
            actor=user.id,
        )
    except transitions.IllegalTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if ticket is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)
    return ticket


@router.post("/{ticket_id}/resolve")
async def resolve_ticket(
    ticket_id: str,
    body: ResolveRequest,
    background: BackgroundTasks,
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        ticket = await ticket_actions.resolve(
            db, ticket_id, user.id, resolved_by=user.id, notes=body.notes, agent_id=agent_id,
        )
    except transitions.IllegalTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if ticket is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)

    if ticket.get("agent_id") and await enqueue_ticket_learning(
        user_id=user.id,
        agent_id=ticket["agent_id"],
        conversation_id=ticket["conversation_id"],
        ticket_id=ticket_id,
        notes=body.notes,
    ) is None:
        background.add_task(
            _learn_from_ticket,
            user_id=user.id,
            agent_id=ticket["agent_id"],
            conversation_id=ticket["conversation_id"],
            ticket_id=ticket_id,
            notes=body.notes,
        )
    return ticket


async def _learn_from_ticket(
    *, user_id: str, agent_id: str | None, conversation_id: str,
    ticket_id: str, notes: str,
) -> None:
    if not agent_id:
        return

    from app.db.base import get_session_factory
    from app.workers.improvement_jobs import learn_from_ticket_once

    try:
        async with get_session_factory()() as session:
            await learn_from_ticket_once(
                session, user_id=user_id, agent_id=agent_id,
                conversation_id=conversation_id, ticket_id=ticket_id, notes=notes,
            )
            await session.commit()
    except Exception:
        logger.exception("Background learning failed for ticket %s.", ticket_id)


@router.post("/{ticket_id}/reopen")
async def reopen_ticket(
    ticket_id: str,
    body: ReopenRequest,
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        ticket = await ticket_actions.reopen(
            db, ticket_id, user.id, reopened_by=user.id, reason=body.reason, agent_id=agent_id,
        )
    except transitions.IllegalTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if ticket is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)
    return ticket


@router.post("/{ticket_id}/transition")
async def move_ticket(
    ticket_id: str,
    body: TransitionRequest,
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        ticket = await ticket_actions.transition(
            db, ticket_id, user.id,
            to_state=body.to_state, actor=user.id, reason=body.reason,
            assignee=body.assignee or None, agent_id=agent_id,
        )
    except transitions.IllegalTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if ticket is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)
    return ticket


@router.post("/{ticket_id}/sentiment")
async def override_ticket_sentiment(
    ticket_id: str,
    body: SentimentOverrideRequest,
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        ticket = await ticket_actions.override_sentiment(
            db, ticket_id, user.id, label=body.label, actor=user.id, agent_id=agent_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if ticket is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)
    return ticket
