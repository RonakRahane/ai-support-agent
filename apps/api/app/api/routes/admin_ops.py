import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, require_admin
from app.core.security import rate_limit_http
from app.db.base import get_db
from app.db.models import Agent, LLMModel

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["admin"],
    dependencies=[Depends(rate_limit_http.limit_by_user("admin"))],
)


@router.get("/failures")
async def recent_failures(
    limit: int = Query(default=25, ge=1, le=100),
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.workers.runner import dead_letters

    jobs = await dead_letters(limit)

    # Platform-owned rows only, never escalations: an admin must not read merchants' support tickets.
    registry = {
        m.model_id: m
        for m in (await db.execute(select(LLMModel))).scalars().all()
    }
    usage = (
        await db.execute(
            select(Agent.model, func.count(Agent.id))
            .where(Agent.is_active.is_(True))
            .group_by(Agent.model)
        )
    ).all()

    # Mirrors the runtime: it never checks is_enabled, and an unlisted model id is still sent.
    stranded = []
    for model_id, count in usage:
        entry = registry.get(model_id or "")
        if entry is None:
            stranded.append({
                "model": model_id, "agents": int(count),
                "problem": "not in the model registry: still sent to the provider under this id and "
                           "priced like the registry's default model",
            })
        elif not entry.is_enabled:
            stranded.append({
                "model": model_id, "agents": int(count),
                "problem": "disabled in the registry: these agents keep answering on it, but nobody can "
                           "newly choose it",
            })

    return {"dead_lettered_jobs": jobs, "stranded_agents": stranded}


@router.delete("/failures/jobs")
async def clear_failed_jobs(user: User = Depends(require_admin)):
    from app.workers.runner import remove_dead_letters

    removed = await _removing(remove_dead_letters)
    logger.info("Dead-letter list cleared by %s (%d entries).", user.id, removed)
    return {"removed": removed}


@router.delete("/failures/jobs/{job_id}")
async def delete_failed_job(job_id: str, user: User = Depends(require_admin)):
    from app.workers.runner import remove_dead_letters

    removed = await _removing(lambda: remove_dead_letters(job_id))
    if removed == 0:
        raise HTTPException(status_code=404, detail="No failed job with that id.")
    logger.info("Dead-lettered job %s removed by %s.", job_id, user.id)
    return {"removed": removed}


async def _removing(remove) -> int:
    try:
        return await remove()
    except Exception:
        logger.exception("Could not change the dead-letter list.")
        raise HTTPException(
            status_code=503, detail="The failure list could not be reached. Try again."
        ) from None


@router.get("/runs")
async def recent_runs_route(
    limit: int = Query(default=50, ge=1, le=200),
    outcome: str | None = Query(default=None, max_length=40),
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.core.observability.fleet import recent_runs

    return {"runs": await recent_runs(db, limit=limit, outcome=outcome)}


@router.get("/logs")
async def recent_logs_route(
    limit: int = Query(default=200, ge=1, le=1000),
    level: Literal["INFO", "WARNING", "ERROR"] = Query(default="WARNING"),
    contains: str = Query(default="", max_length=120),
    user: User = Depends(require_admin),
):
    from app.core.observability.logbuffer import recent_log_lines

    return recent_log_lines(limit=limit, min_level=level, contains=contains)
