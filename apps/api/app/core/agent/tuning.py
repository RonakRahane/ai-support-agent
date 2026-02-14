from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import Agent

logger = logging.getLogger(__name__)

# Temperature max 1.0: Anthropic rejects higher with a 400.
# Threshold 0.20-0.90: 0.0 would disable the gate, and 1.00 would hand off about half of all answers.
TEMPERATURE_MIN = 0.0
TEMPERATURE_MAX = 1.0
ESCALATION_THRESHOLD_MIN = 0.20
ESCALATION_THRESHOLD_MAX = 0.90


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def clamp_temperature(value: float) -> float:
    return _clamp(float(value), TEMPERATURE_MIN, TEMPERATURE_MAX)


def clamp_escalation_threshold(value: float) -> float:
    return _clamp(float(value), ESCALATION_THRESHOLD_MIN, ESCALATION_THRESHOLD_MAX)


@dataclass(frozen=True)
class AgentTuning:
    temperature: float
    escalation_threshold: float
    model: str = ""


def default_tuning() -> AgentTuning:
    settings = get_settings()
    return AgentTuning(
        temperature=clamp_temperature(settings.AGENT_TOOL_CHOICE_TEMPERATURE),
        escalation_threshold=clamp_escalation_threshold(
            settings.AGENT_ESCALATION_CONFIDENCE_THRESHOLD
        ),
        model="",
    )


def _resolve(raw: object, fallback: float, clamp) -> float:
    if raw is None:
        return fallback
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        logger.error(
            "Agent tuning column held %r (%s), which is not a number — using the "
            "deployment default. Every agent's setting is being ignored if this "
            "is the column type rather than one bad row.",
            raw, type(raw).__name__,
        )
        return fallback
    return clamp(float(raw))


def effective_tuning(
    temperature: object, escalation_threshold: object, model: object = None,
) -> AgentTuning:
    defaults = default_tuning()
    return AgentTuning(
        temperature=_resolve(temperature, defaults.temperature, clamp_temperature),
        escalation_threshold=_resolve(
            escalation_threshold, defaults.escalation_threshold,
            clamp_escalation_threshold,
        ),
        # Not checked against the model registry: that would silently move an agent off a model an admin disabled.
        model=str(model).strip() if isinstance(model, str) and model.strip() else "",
    )


async def load_agent_tuning(
    db: AsyncSession | None, *, user_id: str, agent_id: str,
) -> AgentTuning:
    if db is None or not user_id or not agent_id:
        return default_tuning()

    try:
        row = (
            await db.execute(
                select(
                    Agent.temperature, Agent.escalation_threshold, Agent.model,
                ).where(Agent.id == agent_id, Agent.user_id == user_id)
            )
        ).one_or_none()
        if row is None:
            return default_tuning()
        return effective_tuning(row[0], row[1], row[2])
    except Exception:
        defaults = default_tuning()
        logger.exception(
            "Could not load tuning for agent %s — answering with the deployment "
            "defaults (temperature=%s, escalation threshold=%s).",
            agent_id, defaults.temperature, defaults.escalation_threshold,
        )
        return defaults
