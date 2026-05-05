from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.core.improvement import preference_dataset
from app.core.improvement import preferences as prefs
from app.db.base import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/agents", tags=["improvement"])


@router.get("/{agent_id}/preferences")
async def get_preferences(
    agent_id: str,
    limit: int = Query(default=100, ge=1, le=preference_dataset.DEFAULT_MAX_PAIRS),
    signal: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    if signal is not None and signal not in prefs.SIGNALS:
        raise HTTPException(status_code=400, detail=f"signal must be one of {prefs.SIGNALS}")

    dataset = await preference_dataset.build_dataset(db, user_id=user.id, agent_id=agent_id)
    pairs = dataset.pairs
    if signal is not None:
        pairs = [p for p in pairs if p.signal == signal]

    return {
        "summary": prefs.summarise(dataset),
        "pairs": [prefs.serialise_pair(p) for p in pairs[:limit]],
        "returned": min(len(pairs), limit),
        "total": len(pairs),
    }


@router.get("/{agent_id}/preferences/export", response_class=PlainTextResponse)
async def export_preferences(
    agent_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    dataset = await preference_dataset.build_dataset(db, user_id=user.id, agent_id=agent_id)

    try:
        body = prefs.to_jsonl(dataset.pairs)
    except prefs.PIILeak:
        logger.exception("Preference export blocked for agent %s.", agent_id)
        raise HTTPException(
            status_code=500,
            detail="Export blocked: a pair contained personal detail. Nothing was written.",
        )
    return PlainTextResponse(body, media_type="application/x-ndjson")
