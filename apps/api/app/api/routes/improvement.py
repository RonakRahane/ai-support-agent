from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.config import get_settings
from app.core.improvement import apply as fixes
from app.core.improvement import learn_views
from app.core.improvement import measure
from app.core.improvement import nav_counts
from app.core.improvement import proof
from app.core.improvement import suggestion_conflicts
from app.core.improvement import suggestion_views
from app.core.improvement import suggestions
from app.db.base import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/agents", tags=["improvement"])


@router.get("/{agent_id}/improvement/measure")
async def improvement_measure(
    agent_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    data = await measure.measure(db, user_id=user.id, agent_id=agent_id)
    # Read outside the measure cache, so a question taught a moment ago shows its state at once.
    questions = data["questions"]
    answers = await learn_views.answers_for_groups(db, user_id=user.id, agent_id=agent_id, groups=questions["groups"])
    groups = [{**group, "answer": answers.get(group["key"])} for group in questions["groups"]]
    return {
        **data, "questions": {**questions, "groups": groups}, "learning": await learn_views.settings_view(db, user.id, agent_id),
        "proof": await proof.proof(db, user_id=user.id, agent_id=agent_id),
    }


class SuggestionEdit(BaseModel):
    question: str | None = Field(default=None, max_length=suggestions.MAX_QUESTION_CHARS)
    proposed_answer: str | None = Field(default=None, max_length=suggestions.MAX_ANSWER_CHARS)


async def _require_self_improvement(db: AsyncSession, user: User) -> None:
    from app.core.billing.limits import self_improvement_allowed

    if not await self_improvement_allowed(db, user.id):
        raise HTTPException(
            status_code=402,
            detail="Fixing what the agent gets wrong is part of the paid plans. Upgrade to review suggested fixes.",
        )


async def _owned_suggestion(db: AsyncSession, agent_id: str, suggestion_id: str, user: User):
    row = await suggestions.owned(db, user_id=user.id, agent_id=agent_id, suggestion_id=suggestion_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Suggestion not found")
    return row


@router.get("/{agent_id}/improvement/suggestions")
async def list_suggestions(
    agent_id: str,
    status: str = Query(default="open", pattern="^(open|applied|dismissed|all)$"),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    from app.core.billing.limits import self_improvement_allowed

    await _owned_agent(db, agent_id, user.id)
    queue = await suggestion_views.list_for_agent(db, user_id=user.id, agent_id=agent_id, status=status)
    live = [item for item in queue["suggestions"] if item["kind"] == "answer" and item["status"] == "applied"]
    if live:
        used = (await proof.proof(db, user_id=user.id, agent_id=agent_id))["answers"]
        for item in live:
            item["uses"] = used.get(item["id"])
    return {"enabled": await self_improvement_allowed(db, user.id), **queue}


@router.patch("/{agent_id}/improvement/suggestions/{suggestion_id}")
async def edit_suggestion(
    agent_id: str,
    suggestion_id: str,
    body: SuggestionEdit,
    background: BackgroundTasks,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    row = await _owned_suggestion(db, agent_id, suggestion_id, user)
    await _require_self_improvement(db, user)
    if body.question is not None and not body.question.strip():
        raise HTTPException(status_code=400, detail="The question cannot be empty.")
    if body.proposed_answer is not None and not body.proposed_answer.strip():
        raise HTTPException(status_code=400, detail="The answer cannot be empty.")
    if body.question is None and body.proposed_answer is None:
        raise HTTPException(status_code=400, detail="Nothing to change.")
    try:
        await suggestions.edit(db, row, editor=user.id, question=body.question,
                               proposed_answer=body.proposed_answer)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    background.add_task(suggestion_conflicts.check_conflicts_in_background, user_id=user.id,
                        agent_id=agent_id, suggestion_id=str(row.id))
    return await suggestion_views.one(db, row)


@router.post("/{agent_id}/improvement/suggestions/{suggestion_id}/dismiss")
async def dismiss_suggestion(
    agent_id: str,
    suggestion_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    row = await _owned_suggestion(db, agent_id, suggestion_id, user)
    await _require_self_improvement(db, user)
    try:
        await suggestions.dismiss(db, row, by=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return await suggestion_views.one(db, row)


def _require_replay() -> None:
    if not get_settings().IMPROVEMENT_REPLAY_ENABLED:
        raise HTTPException(status_code=404, detail="Not found")


@router.get("/{agent_id}/improvement/suggestions/{suggestion_id}/test-plan")
async def suggestion_test_plan(
    agent_id: str,
    suggestion_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    from app.core.improvement import replay_start

    _require_replay()
    await _owned_agent(db, agent_id, user.id)
    row = await _owned_suggestion(db, agent_id, suggestion_id, user)
    return await replay_start.plan_summary(db, row, user_id=user.id)


@router.post("/{agent_id}/improvement/suggestions/{suggestion_id}/test", status_code=202)
async def start_suggestion_test(
    agent_id: str,
    suggestion_id: str,
    background: BackgroundTasks,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    from app.core.improvement import replay_runner, replay_start
    from app.workers.jobs import enqueue_suggestion_test

    _require_replay()
    await _owned_agent(db, agent_id, user.id)
    row = await _owned_suggestion(db, agent_id, suggestion_id, user)
    await _require_self_improvement(db, user)
    try:
        started = await replay_start.start(db, row, user_id=user.id)
    except replay_start.CannotStart as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.reason) from exc

    # Commit before queueing so the worker sees the 'testing' row and the connection is free before slow work.
    await db.commit()

    job = {
        "user_id": user.id, "agent_id": agent_id, "suggestion_id": str(row.id),
        "requested_by": user.id, "run": started.run,
    }
    if await enqueue_suggestion_test(**job) is None:
        logger.warning(
            "Test of suggestion %s was not queued (no live worker, or Redis unreachable); "
            "running it in the API process instead.", row.id,
        )
        background.add_task(replay_runner.run_in_background, **job)
    return {"status": "testing", "max_credits": started.max_credits, "max_replays": started.max_replays}


class RollbackRequest(BaseModel):
    reason: str = Field(default="", max_length=500)


@router.get("/{agent_id}/improvement/suggestions/ready-count")
async def ready_suggestion_count(
    agent_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    counts = await nav_counts.nav_counts(db, user_id=user.id, agent_id=agent_id)
    if counts is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return counts


@router.post("/{agent_id}/improvement/suggestions/{suggestion_id}/apply")
async def apply_suggestion(
    agent_id: str,
    suggestion_id: str,
    background: BackgroundTasks,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """The only path to live. Commits before scheduling the gap re-ask so the check can see the new pair."""
    await _owned_agent(db, agent_id, user.id)
    row = await _owned_suggestion(db, agent_id, suggestion_id, user)
    await _require_self_improvement(db, user)
    try:
        applied = await fixes.apply_suggestion(db, row, applied_by=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    await db.commit()

    gap = applied.gap_to_verify
    if gap is not None:
        from app.api.routes.gaps import _verify_gap_later
        from app.workers import enqueue_gap_verification

        if await enqueue_gap_verification(
            user_id=user.id, agent_id=gap.agent_id, gap_id=str(gap.id), resolved_at=gap.resolved_at,
        ) is None:
            background.add_task(_verify_gap_later, user_id=user.id, agent_id=gap.agent_id, gap_id=str(gap.id))
    return await suggestion_views.one(db, row)


@router.post("/{agent_id}/improvement/suggestions/{suggestion_id}/rollback")
async def roll_back_suggestion(
    agent_id: str,
    suggestion_id: str,
    body: RollbackRequest | None = None,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Deliberately not plan-gated: a fix applied before a downgrade must always be removable."""
    await _owned_agent(db, agent_id, user.id)
    row = await _owned_suggestion(db, agent_id, suggestion_id, user)
    try:
        await fixes.roll_back(db, row, by=user.id, reason=body.reason if body else "")
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return await suggestion_views.one(db, row)
