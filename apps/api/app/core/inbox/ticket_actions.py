from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.inbox import transitions
from app.core.inbox.sentiment_trend import SENTIMENT_LADDER
from app.core.inbox.service import _load_for_write
from app.core.inbox.ticket_summary import _summarise

logger = logging.getLogger(__name__)


async def assign(
    db: AsyncSession, ticket_id: str, user_id: str, *, assignee: str,
    agent_id: str | None = None, actor: str | None = None,
) -> dict[str, Any] | None:
    if not assignee:
        raise ValueError("Assigning a ticket requires an assignee.")

    loaded = await _load_for_write(db, ticket_id, user_id, agent_id)
    if loaded is None:
        return None
    escalation, owning_agent = loaded

    current = transitions.current_state(escalation)
    target = current if current in transitions.OWNED_STATES else transitions.ASSIGNED

    transitions.apply_transition(
        # actor is the authenticated caller, so 'A handed it to B' is not recorded as B's move.
        db, escalation, target, actor=actor or assignee,
        reason="Claimed from the inbox." if (actor or assignee) == assignee else f"Assigned by {actor}.",
        assignee=assignee,
    )
    await db.flush()
    logger.info("Thread %s assigned to %s.", ticket_id, assignee)
    return _summarise(escalation, owning_agent)


async def resolve(
    db: AsyncSession, ticket_id: str, user_id: str, *, resolved_by: str,
    notes: str = "", agent_id: str | None = None,
) -> dict[str, Any] | None:
    if not resolved_by:
        raise ValueError("Resolving a ticket requires the person resolving it.")

    loaded = await _load_for_write(db, ticket_id, user_id, agent_id)
    if loaded is None:
        return None
    escalation, owning_agent = loaded

    transitions.apply_transition(
        db, escalation, transitions.RESOLVED,
        actor=resolved_by, reason=notes or "Resolved from the inbox.",
        assignee=escalation.assigned_to or resolved_by,
    )
    escalation.resolution_notes = notes or escalation.resolution_notes
    await db.flush()
    logger.info("Thread %s resolved by %s.", ticket_id, resolved_by)
    return _summarise(escalation, owning_agent)


async def reopen(
    db: AsyncSession, ticket_id: str, user_id: str, *, reopened_by: str,
    reason: str = "", agent_id: str | None = None,
) -> dict[str, Any] | None:
    loaded = await _load_for_write(db, ticket_id, user_id, agent_id)
    if loaded is None:
        return None
    escalation, owning_agent = loaded

    target = transitions.ASSIGNED if escalation.assigned_to else transitions.ESCALATED
    transitions.apply_transition(
        db, escalation, target, actor=reopened_by,
        reason=reason or "Reopened from the inbox.",
    )
    if reason:
        previous = escalation.resolution_notes or ""
        escalation.resolution_notes = (
            f"{previous}\n\nReopened by {reopened_by}: {reason}".strip()
        )
    await db.flush()
    return _summarise(escalation, owning_agent)


async def transition(
    db: AsyncSession, ticket_id: str, user_id: str, *, to_state: str, actor: str,
    reason: str = "", assignee: str | None = None, agent_id: str | None = None,
) -> dict[str, Any] | None:
    loaded = await _load_for_write(db, ticket_id, user_id, agent_id)
    if loaded is None:
        return None
    escalation, owning_agent = loaded

    transitions.apply_transition(
        db, escalation, to_state, actor=actor, reason=reason, assignee=assignee,
    )
    await db.flush()
    return _summarise(escalation, owning_agent)


async def override_sentiment(
    db: AsyncSession, ticket_id: str, user_id: str, *, label: str, actor: str,
    agent_id: str | None = None,
) -> dict[str, Any] | None:
    if label not in SENTIMENT_LADDER and label != "unknown":
        raise ValueError(f"Unknown sentiment label {label!r}.")
    if not actor:
        raise ValueError("A sentiment override must name the person making it.")

    loaded = await _load_for_write(db, ticket_id, user_id, agent_id)
    if loaded is None:
        return None
    escalation, owning_agent = loaded

    escalation.sentiment_override = label
    escalation.sentiment_override_by = actor
    await db.flush()
    return _summarise(escalation, owning_agent)
