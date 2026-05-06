from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, require_metrics_reader
from app.core.observability.metrics import (
    DEFAULT_WINDOW_MINUTES,
    MAX_WINDOW_MINUTES,
    MIN_WINDOW_MINUTES,
    collect,
)
from app.core.observability.prometheus import PROMETHEUS_CONTENT_TYPE, render_prometheus
from app.db.base import get_db

router = APIRouter(prefix="/api/v1/metrics", tags=["metrics"])


@router.get("")
async def operational_metrics(
    window_minutes: int = Query(
        default=DEFAULT_WINDOW_MINUTES, ge=MIN_WINDOW_MINUTES, le=MAX_WINDOW_MINUTES
    ),
    user: User = Depends(require_metrics_reader),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await collect(db, window_minutes=window_minutes)


@router.get("/prometheus")
async def prometheus_metrics(
    window_minutes: int = Query(
        default=DEFAULT_WINDOW_MINUTES, ge=MIN_WINDOW_MINUTES, le=MAX_WINDOW_MINUTES
    ),
    user: User = Depends(require_metrics_reader),
    db: AsyncSession = Depends(get_db),
) -> Response:
    snapshot = await collect(db, window_minutes=window_minutes)
    return Response(
        content=render_prometheus(snapshot),
        media_type=PROMETHEUS_CONTENT_TYPE,
    )
