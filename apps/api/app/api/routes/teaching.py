"""An answer goes live by itself once automatic checks pass; the checks run after the response."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.api.routes.improvement import _owned_suggestion, _require_self_improvement
from app.core.improvement import (
    learn,
    learn_checks,
    learn_views,
    suggestion_views,
    suggestions,
)
from app.db.base import get_db

router = APIRouter(prefix="/api/v1/agents", tags=["improvement"])


class TeachRequest(BaseModel):
    question: str = Field(..., max_length=suggestions.MAX_QUESTION_CHARS)
    answer: str = Field(..., max_length=suggestions.MAX_ANSWER_CHARS)
    gap_id: str | None = Field(default=None, max_length=100)
    ticket_id: str | None = Field(default=None, max_length=100)
    key: str | None = Field(default=None, max_length=200)
    customer_question: str | None = Field(default=None, max_length=2000)


class TeachDraftRequest(BaseModel):
    ticket_id: str = Field(..., max_length=100)
    answer: str = Field(..., max_length=suggestions.MAX_ANSWER_CHARS)


async def _ticket_belongs(db: AsyncSession, *, user_id: str, agent_id: str, ticket_id: str) -> bool:
    from app.db.models import Escalation

    return (
        await db.execute(
            select(Escalation.id).where(
                Escalation.ticket_id == ticket_id, Escalation.user_id == user_id, Escalation.agent_id == agent_id,
            ).limit(1)
        )
    ).scalar_one_or_none() is not None


async def _run_checks(db: AsyncSession, row, *, agent_id: str, user: User, background: BackgroundTasks) -> dict:
    await learn_checks.mark_checking(db, row)
    await db.commit()
    background.add_task(learn_checks.start_checks_soon, user_id=user.id, agent_id=agent_id, suggestion_id=str(row.id))
    return await suggestion_views.one(db, row)


@router.post("/{agent_id}/improvement/teach")
async def teach_answer(
    agent_id: str,
    body: TeachRequest,
    background: BackgroundTasks,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    await _require_self_improvement(db, user)
    if body.ticket_id and not await _ticket_belongs(db, user_id=user.id, agent_id=agent_id, ticket_id=body.ticket_id):
        raise HTTPException(status_code=404, detail="Ticket not found")
    try:
        row = await learn.teach(
            db, user_id=user.id, agent_id=agent_id, question=body.question, answer=body.answer,
            taught_by=user.id, gap_id=body.gap_id, ticket_id=body.ticket_id, key=body.key,
            customer_question=body.customer_question,
        )
    except learn.TeachRefused as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.reason) from exc
    return await _run_checks(db, row, agent_id=agent_id, user=user, background=background)


@router.get("/{agent_id}/improvement/teach")
async def teaching_for_ticket(
    agent_id: str,
    ticket_id: str = Query(..., max_length=100),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """For the ticket card: whether teaching is on the plan, and what became of an answer taught from it."""
    await _owned_agent(db, agent_id, user.id)
    learning = await learn_views.settings_view(db, user.id, agent_id)
    taught = None
    if learning["enabled"]:
        taught = await learn_views.taught_for_ticket(db, user_id=user.id, agent_id=agent_id, ticket_id=ticket_id)
    return {"learning": learning, "taught": taught}


@router.post("/{agent_id}/improvement/teach/draft")
async def draft_teaching(
    agent_id: str,
    body: TeachDraftRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """From a ticket: what the team told the customer, rewritten as a general question and answer to approve."""
    await _owned_agent(db, agent_id, user.id)
    await _require_self_improvement(db, user)
    try:
        return await learn.draft_for_ticket(
            db, user_id=user.id, agent_id=agent_id, ticket_id=body.ticket_id, answer=body.answer,
        )
    except learn.TeachRefused as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.reason) from exc


@router.post("/{agent_id}/improvement/suggestions/{suggestion_id}/learn")
async def learn_suggestion(
    agent_id: str,
    suggestion_id: str,
    background: BackgroundTasks,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    row = await _owned_suggestion(db, agent_id, suggestion_id, user)
    await _require_self_improvement(db, user)
    try:
        await learn.learn_existing(db, row, by=user.id)
    except learn.TeachRefused as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.reason) from exc
    return await _run_checks(db, row, agent_id=agent_id, user=user, background=background)
