from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.billing.plans import PlanDefinition, is_within_limit
from app.core.billing.usage import UsageService
from app.db.models import Agent, AgentMemory


def _refuse(plan: PlanDefinition, limit: int, noun: str, remedy: str) -> HTTPException:
    return HTTPException(
        status_code=402,
        detail=f"Your {plan.name} plan allows {limit:,} {noun}. {remedy}",
    )


async def plan_for(db: AsyncSession, user_id: str) -> PlanDefinition | None:
    if not get_settings().BILLING_ENABLED:
        return None
    return await UsageService(db).get_plan(user_id)


async def plan_slug_for(db: AsyncSession, user_id: str) -> str | None:
    """plan_for's slug in one read: None when billing is off, so no plan limit applies."""
    if not get_settings().BILLING_ENABLED:
        return None
    return await UsageService(db).get_plan_slug(user_id)


async def self_improvement_allowed(db: AsyncSession, user_id: str) -> bool:
    """Fails open when the plan cannot be read: a billing read must not stop the improvement loop."""
    if not get_settings().BILLING_ENABLED:
        return True
    try:
        return bool((await UsageService(db).get_plan(user_id)).self_improvement)
    except Exception:  # noqa: BLE001
        import logging

        logging.getLogger(__name__).warning(
            "Could not read the plan for %s; allowing self-improvement.", user_id, exc_info=True,
        )
        return True


async def require_room_for_agent(db: AsyncSession, user_id: str) -> None:
    plan = await plan_for(db, user_id)
    if plan is None:
        return
    count = (
        await db.execute(select(func.count()).select_from(Agent).where(Agent.user_id == user_id))
    ).scalar_one()
    if not is_within_limit(int(count), plan.max_agents):
        raise _refuse(plan, plan.max_agents, "agent" if plan.max_agents == 1 else "agents",
                      "Delete an agent or upgrade to add another.")


async def require_room_for_memory(db: AsyncSession, user_id: str, agent_id: str, adding: int = 1) -> None:
    plan = await plan_for(db, user_id)
    if plan is None:
        return
    active = (
        await db.execute(
            select(func.count()).select_from(AgentMemory).where(
                AgentMemory.agent_id == agent_id, AgentMemory.status == "active",
            )
        )
    ).scalar_one()
    if plan.max_memory_entries >= 0 and int(active) + adding > plan.max_memory_entries:
        raise _refuse(plan, plan.max_memory_entries, "active memory entries per agent",
                      "Archive an entry or upgrade to keep more in the prompt.")


def note_chars_allowed(plan: PlanDefinition | None) -> int | None:
    """None when nothing caps the notes: billing is off or the plan is unlimited."""
    if plan is None or plan.max_note_chars < 0:
        return None
    return plan.max_note_chars


def require_room_for_notes(plan: PlanDefinition | None, *, chars: int, current: int) -> None:
    """A downgrade never locks existing notes: only a save that makes them longer than the plan allows is refused."""
    allowed = note_chars_allowed(plan)
    if plan is None or allowed is None:
        return
    if chars > allowed and chars > current:
        raise _refuse(plan, allowed, "characters of notes per agent",
                      "Shorten your notes or upgrade to keep more.")


def require_room_for_domains(plan: PlanDefinition | None, count: int) -> None:
    if plan is None:
        return
    if plan.max_domains >= 0 and count > plan.max_domains:
        raise _refuse(plan, plan.max_domains, "registered domain" if plan.max_domains == 1 else "registered domains",
                      "Remove a domain or upgrade to register more.")
