from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.improvement import suggestions as queue
from app.core.improvement.learn import STOPPED, WAITING, _stopped
from app.db.models import ImprovementSuggestion

VISIBLE_STATUSES = (*queue.OPEN_STATUSES, "applied")


def answer_view(row: ImprovementSuggestion) -> dict:
    auto = (row.evidence or {}).get("auto") or {}
    status, state, reason = row.status, auto.get("state"), auto.get("reason")
    if _stopped(row, auto):
        # A stalled check offers teaching again instead of a check that never ends.
        status = "draft" if status == "testing" else status
        state, reason = WAITING, STOPPED
    return {
        "id": str(row.id),
        "status": status,
        "answer": row.proposed_answer,
        "auto": state,
        "reason": reason,
        "applied_at": row.applied_at.isoformat() if row.applied_at else None,
    }


def _prefer(current: ImprovementSuggestion | None, row: ImprovementSuggestion) -> ImprovementSuggestion:
    """An open answer (being checked or waiting) says more about the question than an older live one."""
    if current is None:
        return row
    if current.status == "applied" and row.status != "applied":
        return row
    return current


async def _answers(db: AsyncSession, *, user_id: str, agent_id: str, where) -> list[ImprovementSuggestion]:
    return list((
        await db.execute(
            select(ImprovementSuggestion).where(
                ImprovementSuggestion.user_id == user_id,
                ImprovementSuggestion.agent_id == agent_id,
                ImprovementSuggestion.kind == queue.KIND_ANSWER,
                ImprovementSuggestion.status.in_(VISIBLE_STATUSES),
                where,
            )
        )
    ).scalars().all())


async def answers_for_groups(db: AsyncSession, *, user_id: str, agent_id: str, groups: list[dict]) -> dict[str, dict]:
    """By the group's key, or by the gap the group matched: an answer taught from that gap belongs to the row too."""
    from sqlalchemy import or_

    keys = [group["key"] for group in groups]
    if not keys:
        return {}
    gap_ids = [uuid.UUID(group["gap_id"]) for group in groups if group.get("gap_id")]
    where = ImprovementSuggestion.cluster_key.in_(keys)
    if gap_ids:
        where = or_(where, ImprovementSuggestion.gap_id.in_(gap_ids))
    rows = await _answers(db, user_id=user_id, agent_id=agent_id, where=where)
    best: dict[str, ImprovementSuggestion] = {}
    for group in groups:
        for row in rows:
            if row.cluster_key == group["key"] or (group.get("gap_id") and str(row.gap_id) == group["gap_id"]):
                best[group["key"]] = _prefer(best.get(group["key"]), row)
    return {key: answer_view(row) for key, row in best.items()}


async def answers_by_gap(db: AsyncSession, *, user_id: str, agent_id: str, gaps: list) -> dict[str, dict]:
    if not gaps:
        return {}
    from sqlalchemy import or_

    ids = [gap.id for gap in gaps]
    keys = {gap.cluster_key: str(gap.id) for gap in gaps}
    rows = await _answers(
        db, user_id=user_id, agent_id=agent_id,
        where=or_(ImprovementSuggestion.gap_id.in_(ids), ImprovementSuggestion.cluster_key.in_(list(keys))),
    )
    best: dict[str, ImprovementSuggestion] = {}
    for row in rows:
        gap_id = str(row.gap_id) if row.gap_id and row.gap_id in ids else keys.get(row.cluster_key)
        if gap_id:
            best[gap_id] = _prefer(best.get(gap_id), row)
    return {gap_id: answer_view(row) for gap_id, row in best.items()}


async def taught_for_ticket(db: AsyncSession, *, user_id: str, agent_id: str, ticket_id: str) -> dict | None:
    """The answer last taught from this ticket while it is open or live, so the ticket shows what came of it."""
    rows = await _answers(
        db, user_id=user_id, agent_id=agent_id,
        where=ImprovementSuggestion.evidence["taught"]["ticket_id"].astext == ticket_id,
    )
    if not rows:
        return None
    row = max(rows, key=lambda r: r.updated_at or r.created_at)
    return {**answer_view(row), "question": row.question, "key": row.cluster_key}


async def settings_view(db: AsyncSession, user_id: str, agent_id: str | None = None) -> dict:
    """What the teach form needs to say before anything runs: whether fixing is on the plan, and the cost."""
    from app.core.billing.limits import self_improvement_allowed
    from app.core.billing.pricing import agent_message_price, message_price
    from app.core.improvement.checks import checks_charged

    settings = get_settings()
    replays = settings.IMPROVEMENT_REPLAY_TARGETS + settings.IMPROVEMENT_REPLAY_GUARDS
    # Checks answer on the agent's model; with no agent in view, the standard model's price.
    price = (
        await agent_message_price(db, user_id=user_id, agent_id=agent_id) if agent_id
        else await message_price(db, None)
    )
    return {
        "enabled": await self_improvement_allowed(db, user_id),
        "checks_enabled": bool(settings.IMPROVEMENT_REPLAY_ENABLED),
        "checks_charged": checks_charged(),
        "max_check_replays": replays,
        "credits_per_check": price.credits,
        "max_check_credits": replays * price.credits,
    }
