from __future__ import annotations

from typing import Any

from app.core.inbox import transitions
from app.core.inbox.refund_eligibility import VALID_REFUND_TAGS
from app.core.time import utc_now
from app.db.models import Escalation, Message


def _message_sentiment(message: Message) -> dict[str, Any] | None:
    label = getattr(message, "sentiment_label", None)
    if not label:
        return None
    return {
        "label": label,
        "score": getattr(message, "sentiment_score", None),
        "confidence": getattr(message, "sentiment_confidence", None),
        "inferred": True,
        "at": (
            message.sentiment_at.isoformat()
            if getattr(message, "sentiment_at", None) else None
        ),
    }


def _refund_eligibility(escalation: Escalation) -> dict[str, Any] | None:
    ctx = getattr(escalation, "context", None)
    if not isinstance(ctx, dict):
        return None
    eligibility = ctx.get("refund_eligibility")
    if not isinstance(eligibility, dict) or eligibility.get("tag") not in VALID_REFUND_TAGS:
        return None
    return eligibility


def _summarise(escalation: Escalation, agent_id: Any) -> dict[str, Any]:
    now = utc_now()
    eligibility = _refund_eligibility(escalation)
    return {
        "ticket_id": escalation.ticket_id,
        "conversation_id": str(escalation.conversation_id),
        "agent_id": agent_id if isinstance(agent_id, str) else None,
        "state": transitions.current_state(escalation),
        "status": escalation.status,
        "priority": escalation.priority,
        "queue": getattr(escalation, "queue", None) or "unassigned",
        "reason": escalation.reason,
        "reason_code": getattr(escalation, "reason_code", None),
        "assigned_to": escalation.assigned_to,
        "resolved_by": getattr(escalation, "resolved_by", None),
        "created_at": _iso(escalation.created_at),
        "updated_at": _iso(getattr(escalation, "updated_at", None)),
        "resolved_at": _iso(escalation.resolved_at),
        "first_response_at": _iso(getattr(escalation, "first_response_at", None)),
        "sla": _sla(escalation, now),
        "sentiment": _thread_sentiment(escalation),
        "refund_tag": eligibility["tag"] if eligibility else None,
        "refund_eligibility": eligibility,
    }


def _iso(value: Any) -> str | None:
    return value.isoformat() if hasattr(value, "isoformat") else None


def _sla(escalation: Escalation, now: Any) -> dict[str, Any]:
    first_due = getattr(escalation, "sla_first_response_due_at", None)
    resolve_due = getattr(escalation, "sla_resolution_due_at", None)
    responded = getattr(escalation, "first_response_at", None)
    resolved = getattr(escalation, "resolved_at", None)

    def _breached(due: Any, met_at: Any) -> bool:
        if not hasattr(due, "isoformat"):
            return False
        return (met_at or now) > due

    return {
        "first_response_due_at": _iso(first_due),
        "resolution_due_at": _iso(resolve_due),
        "first_response_breached": _breached(first_due, responded),
        "resolution_breached": _breached(resolve_due, resolved),
    }


def _thread_sentiment(escalation: Escalation) -> dict[str, Any]:
    override = getattr(escalation, "sentiment_override", None)
    return {
        "current": getattr(escalation, "sentiment_current", None),
        "trend": getattr(escalation, "sentiment_trend", None) or "insufficient_data",
        "confidence": getattr(escalation, "sentiment_confidence", None),
        "updated_at": _iso(getattr(escalation, "sentiment_updated_at", None)),
        "inferred": True,
        "override": override,
        "override_by": getattr(escalation, "sentiment_override_by", None),
        "effective": override or getattr(escalation, "sentiment_current", None),
    }
