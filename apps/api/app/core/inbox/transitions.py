"""apply_transition is the only writer of state, status, owner and resolution fields."""

from __future__ import annotations

import logging
from typing import Any

from app.core.time import utc_now
from app.db.models import Escalation, SupportThreadEvent
from app.db.tables.inbox import STATE_TO_STATUS, THREAD_STATES

logger = logging.getLogger(__name__)


ESCALATED = "ESCALATED"
ASSIGNED = "ASSIGNED"
IN_PROGRESS = "IN_PROGRESS"
WAITING_FOR_CUSTOMER = "WAITING_FOR_CUSTOMER"
RESOLVED = "RESOLVED"
CLOSED = "CLOSED"

OPEN_STATES = (ESCALATED, ASSIGNED, IN_PROGRESS, WAITING_FOR_CUSTOMER)


OWNED_STATES = (ASSIGNED, IN_PROGRESS, WAITING_FOR_CUSTOMER)


LEGAL_TRANSITIONS: dict[str, frozenset[str]] = {
    ESCALATED: frozenset({ASSIGNED, RESOLVED, CLOSED}),
    ASSIGNED: frozenset({IN_PROGRESS, WAITING_FOR_CUSTOMER, ESCALATED, RESOLVED, CLOSED}),
    IN_PROGRESS: frozenset({WAITING_FOR_CUSTOMER, ASSIGNED, RESOLVED, CLOSED}),
    WAITING_FOR_CUSTOMER: frozenset({IN_PROGRESS, RESOLVED, CLOSED}),
    RESOLVED: frozenset({ASSIGNED, ESCALATED, CLOSED}),
    CLOSED: frozenset(),
}

assert set(LEGAL_TRANSITIONS) == set(THREAD_STATES), (
    "the transition table and the schema's state vocabulary disagree"
)


class IllegalTransition(ValueError):
    def __init__(self, ticket_id: str, from_state: str, to_state: str) -> None:
        allowed = sorted(LEGAL_TRANSITIONS.get(from_state, frozenset()))
        self.from_state = from_state
        self.to_state = to_state
        super().__init__(
            f"Ticket {ticket_id} is {from_state} and cannot move to {to_state}. "
            + (f"Allowed from {from_state}: {', '.join(allowed)}." if allowed
               else f"{from_state} is terminal.")
        )


def is_legal(from_state: str, to_state: str) -> bool:
    if from_state == to_state:
        return True
    return to_state in LEGAL_TRANSITIONS.get(from_state, frozenset())


def status_for(state: str) -> str:
    return STATE_TO_STATUS[state]


def state_for(status: str | None) -> str:
    return {
        "pending": ESCALATED,
        "assigned": ASSIGNED,
        "resolved": RESOLVED,
        "closed": CLOSED,
    }.get(status or "pending", ESCALATED)


def current_state(thread: Escalation) -> str:
    return getattr(thread, "state", None) or state_for(getattr(thread, "status", None))


def apply_transition(
    db: Any,
    thread: Escalation,
    to_state: str,
    *,
    actor: str,
    actor_kind: str = "human",
    reason: str = "",
    assignee: str | None = None,
    clear_assignee: bool = False,
) -> SupportThreadEvent | None:
    """Single writer of state, status, resolved_at and queue; returns None for a no-op, with no audit row."""
    if not actor:
        raise ValueError("A thread transition must name the person or system making it.")
    if actor_kind not in ("human", "system"):
        raise ValueError(f"Unknown actor kind {actor_kind!r}; expected 'human' or 'system'.")
    if to_state not in THREAD_STATES:
        raise ValueError(f"Unknown thread state {to_state!r}.")

    from_state = current_state(thread)
    if not is_legal(from_state, to_state):
        raise IllegalTransition(thread.ticket_id, from_state, to_state)

    from_assignee = thread.assigned_to
    to_assignee = from_assignee
    if clear_assignee or to_state == ESCALATED:
        to_assignee = None
    elif assignee:
        to_assignee = assignee

    if to_state in OWNED_STATES and not to_assignee:
        raise ValueError(
            f"Moving ticket {thread.ticket_id} to {to_state} requires an assignee."
        )

    state_changed = to_state != from_state
    owner_changed = to_assignee != from_assignee
    if not state_changed and not owner_changed:
        return None

    thread.state = to_state
    thread.status = status_for(to_state)
    thread.assigned_to = to_assignee
    if thread.queue in (None, "unassigned", "assigned"):
        thread.queue = "assigned" if to_assignee else "unassigned"

    if to_state in (RESOLVED, CLOSED):
        thread.resolved_at = thread.resolved_at or utc_now()
        if actor_kind == "human":
            thread.resolved_by = thread.resolved_by or actor
    elif from_state in (RESOLVED, CLOSED):
        thread.resolved_at = None
        thread.resolved_by = None

    event = SupportThreadEvent(
        escalation_id=thread.id,
        ticket_id=thread.ticket_id,
        from_state=from_state,
        to_state=to_state,
        actor=actor,
        actor_kind=actor_kind,
        reason=reason or None,
        from_assignee=from_assignee,
        to_assignee=to_assignee,
    )
    db.add(event)

    logger.info(
        "Thread %s: %s -> %s by %s (%s)%s",
        thread.ticket_id, from_state, to_state, actor, actor_kind,
        f", owner {from_assignee} -> {to_assignee}" if owner_changed else "",
    )
    return event


def record_creation(
    db: Any,
    thread: Escalation,
    *,
    actor: str,
    actor_kind: str = "system",
    reason: str = "",
) -> SupportThreadEvent:
    """Creation event with NULL from_state, attached via the relationship: thread.id is unset before flush."""
    if not actor:
        raise ValueError("A thread's creation must name the person or system making it.")
    if actor_kind not in ("human", "system"):
        raise ValueError(f"Unknown actor kind {actor_kind!r}; expected 'human' or 'system'.")

    state = current_state(thread)
    event = SupportThreadEvent(
        thread=thread,
        ticket_id=thread.ticket_id,
        from_state=None,
        to_state=state,
        actor=actor,
        actor_kind=actor_kind,
        reason=reason or "Thread created.",
        from_assignee=None,
        to_assignee=thread.assigned_to,
    )
    db.add(event)
    logger.info("Thread %s created at %s by %s (%s).", thread.ticket_id, state, actor, actor_kind)
    return event


def record_first_response(thread: Escalation) -> bool:
    if thread.first_response_at is not None:
        return False
    thread.first_response_at = utc_now()
    return True
