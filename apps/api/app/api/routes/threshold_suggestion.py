from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.api.routes.improvement import _require_self_improvement
from app.core.agent.tuning import ESCALATION_THRESHOLD_MAX, ESCALATION_THRESHOLD_MIN
from app.core.improvement import escalation_threshold
from app.db.base import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/agents", tags=["improvement"])


class ThresholdApplyRequest(BaseModel):
    value: float = Field(..., ge=ESCALATION_THRESHOLD_MIN, le=ESCALATION_THRESHOLD_MAX)


@router.get("/{agent_id}/improvement/threshold-suggestion")
async def get_threshold_suggestion(
    agent_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, user.id)
    return await escalation_threshold.threshold_suggestion(db, user_id=user.id, agent_id=agent_id, agent=agent)


@router.post("/{agent_id}/improvement/threshold-suggestion/apply")
async def apply_threshold_suggestion(
    agent_id: str,
    body: ThresholdApplyRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, user.id)
    await _require_self_improvement(db, user)
    from app.api.routes.agents import AgentUpdateRequest, update_agent

    previous = escalation_threshold.current_threshold(agent)
    updated = await update_agent(
        agent_id, AgentUpdateRequest(escalation_threshold=body.value), db=db, current_user=user,
    )
    logger.info("Agent %s escalation threshold %.2f -> %.2f by %s from the Improvement page.",
                agent_id, previous, updated.escalation_threshold, user.id)
    return {
        "previous": previous,
        "escalation_threshold": updated.escalation_threshold,
        "suggestion": await escalation_threshold.threshold_suggestion(db, user_id=user.id, agent_id=agent_id),
    }
