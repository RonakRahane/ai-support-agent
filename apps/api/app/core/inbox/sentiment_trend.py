from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.inbox import transitions
from app.core.time import utc_now
from app.db.models import Escalation, Message, SupportThreadEvent

# Rare by design: 3+ readings, a one-step drop and a negative latest; 'unknown' is skipped, never neutral.
SENTIMENT_LADDER = {
    "positive": 1.0,
    "neutral": 0.0,
    "negative": -0.5,
    "frustrated": -1.0,
}

TREND_WINDOW = 6

TREND_MIN_READINGS = 3

TREND_RECENT_READINGS = 2

TREND_DELTA = 0.5

TREND_BAD_LABELS = ("negative", "frustrated")

PRIORITY_ESCALATION = {"low": "medium", "medium": "high", "high": "critical"}


def compute_trend(readings: list[tuple[str, float | None]]) -> dict[str, Any]:
    window = [r for r in readings if r[0] in SENTIMENT_LADDER][-TREND_WINDOW:]

    if len(window) < TREND_MIN_READINGS:
        return {
            "current": window[-1][0] if window else None,
            "trend": "insufficient_data",
            "confidence": _mean([c for _, c in window if c is not None]),
            "readings": len(window),
        }

    scores = [SENTIMENT_LADDER[label] for label, _ in window]
    recent = _mean(scores[-TREND_RECENT_READINGS:])
    earlier = _mean(scores[:-TREND_RECENT_READINGS])
    delta = (recent or 0.0) - (earlier or 0.0)
    current = window[-1][0]

    if delta <= -TREND_DELTA and current in TREND_BAD_LABELS:
        trend = "declining"
    elif delta >= TREND_DELTA and current not in TREND_BAD_LABELS:
        trend = "improving"
    else:
        trend = "stable"

    return {
        "current": current,
        "trend": trend,
        "confidence": _mean([c for _, c in window if c is not None]),
        "readings": len(window),
        "delta": round(delta, 3),
    }


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


async def roll_up_sentiment(
    db: AsyncSession, escalation: Escalation, *, actor: str = "sentiment-worker",
) -> dict[str, Any]:
    rows = (
        await db.execute(
            select(Message.sentiment_label, Message.sentiment_confidence)
            .where(
                Message.conversation_id == escalation.conversation_id,
                Message.role == "user",
                Message.sentiment_label.isnot(None),
            )
            .order_by(Message.created_at.asc())
        )
    ).all()

    verdict = compute_trend([(label, confidence) for label, confidence in rows])

    escalation.sentiment_current = verdict["current"]
    escalation.sentiment_trend = verdict["trend"]
    escalation.sentiment_confidence = verdict["confidence"]
    escalation.sentiment_updated_at = utc_now()

    bumped = None
    if (
        verdict["trend"] == "declining"
        and not escalation.sentiment_priority_bumped
        and transitions.current_state(escalation) in transitions.OPEN_STATES
    ):
        bumped = PRIORITY_ESCALATION.get(escalation.priority)
        if bumped:
            escalation.priority = bumped
        escalation.sentiment_priority_bumped = True
        state = transitions.current_state(escalation)
        db.add(
            SupportThreadEvent(
                escalation_id=escalation.id,
                ticket_id=escalation.ticket_id,
                from_state=state,
                to_state=state,
                actor=actor,
                actor_kind="system",
                reason=(
                    f"Sentiment trajectory declining ({verdict['current']}, "
                    f"{verdict['readings']} readings)"
                    + (f"; priority raised to {bumped}." if bumped
                       else "; priority already at the ceiling.")
                ),
                from_assignee=escalation.assigned_to,
                to_assignee=escalation.assigned_to,
            )
        )

    verdict["priority_raised_to"] = bumped
    return verdict
