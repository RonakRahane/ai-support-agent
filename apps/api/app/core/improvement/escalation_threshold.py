from __future__ import annotations

from datetime import datetime
from fractions import Fraction

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.improvement import measure, readings
from app.core.time import utc_now
from app.db.models import Agent

THRESHOLD_STEP_HUNDREDTHS = 5
MIN_AFFECTED_ANSWERS = 10
MIN_KEPT_ANSWERS = 10
BAD_RATE_TO_SUGGEST = 40
MIN_SEPARATION_POINTS = 15


def _threshold_cuts(current: float) -> list[float]:
    from app.core.agent.tuning import ESCALATION_THRESHOLD_MAX, ESCALATION_THRESHOLD_MIN

    low = int(round(ESCALATION_THRESHOLD_MIN * 100))
    high = int(round(ESCALATION_THRESHOLD_MAX * 100))
    return [
        hundredths / 100
        for hundredths in range(low, high + 1, THRESHOLD_STEP_HUNDREDTHS)
        if hundredths / 100 > current + 1e-9
    ]


def suggest_threshold(samples: list[tuple[float, bool]], *, current: float) -> dict | None:
    """Only ever upwards: refused answers are never seen, so no data can show a lower threshold is safe."""
    if len(samples) < measure.MIN_CALIBRATED:
        return None
    for cut in _threshold_cuts(current):
        band = [bad for confidence, bad in samples if current <= confidence < cut]
        kept = [bad for confidence, bad in samples if confidence >= cut]
        if len(band) < MIN_AFFECTED_ANSWERS or len(kept) < MIN_KEPT_ANSWERS:
            continue
        band_bad, kept_bad = sum(band), sum(kept)
        below = Fraction(band_bad, len(band)) * 100
        above = Fraction(kept_bad, len(kept)) * 100
        if below < BAD_RATE_TO_SUGGEST or below - above < MIN_SEPARATION_POINTS:
            continue
        rate_below = readings.rate(band_bad, len(band))
        rate_above = readings.rate(kept_bad, len(kept))
        return {
            "current": round(current, 2),
            "suggested": cut,
            "failure_rate_below": rate_below,
            "failure_rate_above": rate_above,
            "affected": len(band),
            "affected_bad": band_bad,
            "sample": len(samples),
            "window_days": measure.CALIBRATION_WINDOW_DAYS,
            "message": (
                f"Answers below {cut:.2f} were handed off or disliked {rate_below:g}% of the time "
                f"({band_bad} of {len(band)}), against {rate_above:g}% above it. "
                f"Raise the escalation threshold from {current:.2f} to {cut:.2f}?"
            ),
        }
    return None


def current_threshold(agent: Agent) -> float:
    from app.core.agent.tuning import effective_tuning

    return effective_tuning(None, agent.escalation_threshold).escalation_threshold


async def threshold_suggestion(
    db: AsyncSession, *, user_id: str, agent_id: str, agent: Agent | None = None,
    now: datetime | None = None,
) -> dict | None:
    if agent is None:
        agent = (
            await db.execute(select(Agent).where(Agent.id == agent_id, Agent.user_id == user_id))
        ).scalar_one_or_none()
        if agent is None:
            return None
    samples = await measure.calibration_samples(db, user_id=user_id, agent_id=agent_id, now=now or utc_now())
    return suggest_threshold(samples, current=current_threshold(agent))
