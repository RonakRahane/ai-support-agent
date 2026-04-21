"""Only a stored, validated draft can be published, never a request body."""

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.core.time import utc_now
from app.core.widget.config import WidgetDesignModel, published_design
from app.core.widget.publishing import (
    PUBLISHED_AT_KEY,
    VERSION_NUMBER_KEY,
    designs_match,
    draft_design,
    publish_draft,
    read_versions,
    store_draft,
    unpublish,
    is_live,
)
from app.db.base import get_db
from app.db.models import Agent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/agents", tags=["widget"])


class RollbackRequest(BaseModel):
    version: int = Field(..., ge=1)


def _state(agent: Agent) -> dict[str, Any]:
    config = agent.config or {}
    published = published_design(config)
    draft = draft_design(config)

    return {
        "published": published,
        "draft": draft,
        "is_dirty": not designs_match(draft, published),
        "published_version": config.get(VERSION_NUMBER_KEY) or 0,
        "published_at": config.get(PUBLISHED_AT_KEY),
        "is_live": is_live(config),
        "versions": read_versions(config),
    }


async def _save(db: AsyncSession, agent: Agent, config: dict[str, Any]) -> dict[str, Any]:
    agent.config = config
    agent.updated_at = utc_now()
    await db.commit()
    return _state(agent)


@router.get("/{agent_id}/widget")
async def get_widget_config(
    agent_id: str,
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return _state(await _owned_agent(db, agent_id, current_user.id))


@router.put("/{agent_id}/widget/draft")
async def save_widget_draft(
    agent_id: str,
    design: WidgetDesignModel,
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Saves the draft under a row lock; config is read-modify-written and also holds the origin allowlist."""
    agent = await _owned_agent(db, agent_id, current_user.id, lock=True)
    return await _save(db, agent, store_draft(agent.config, design.stored()))


@router.post("/{agent_id}/widget/publish")
async def publish_widget_draft(
    agent_id: str,
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, current_user.id, lock=True)
    state = await _save(db, agent, publish_draft(agent.config, draft_design(agent.config)))
    logger.info("Agent %s published widget design v%s.", agent_id, state["published_version"])
    return state


@router.post("/{agent_id}/widget/unpublish")
async def unpublish_widget(
    agent_id: str,
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, current_user.id, lock=True)
    state = await _save(db, agent, unpublish(agent.config))
    logger.info("Agent %s unpublished its widget design.", agent_id)
    return state


@router.post("/{agent_id}/widget/rollback")
async def rollback_widget_config(
    agent_id: str,
    req: RollbackRequest,
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, current_user.id, lock=True)

    target = next(
        (entry for entry in read_versions(agent.config) if entry["version"] == req.version),
        None,
    )
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No published version {req.version} for this agent.",
        )

    state = await _save(db, agent, publish_draft(agent.config, target["design"]))
    logger.info(
        "Agent %s rolled back to widget design v%s, republished as v%s.",
        agent_id, req.version, state["published_version"],
    )
    return state
