from __future__ import annotations

import logging
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.config import get_settings
from app.core.improvement import refresh_gaps
from app.core.security.rate_limit_http import limit_by_user
from app.workers import enqueue_gap_verification
from app.core.gaps.suggestion import draft_suggestion, take_draft_allowance
from app.core.gaps.detector import FAILURE_PRECEDENCE, STATUS_DISMISSED, STATUS_OPEN, STATUS_RESOLVED
from app.core.gaps.review import UnknownDocument, dismiss_gap, get_gap, list_gaps, resolve_gap
from app.core.gaps.suppression import delete_gap
from app.core.knowledge.staleness import (
    CITATION_WINDOW_DAYS,
    HEAVY_CITATIONS,
    STALE_AFTER_DAYS,
    find_stale_sources,
)
from app.db.base import get_db
from app.db.models import KnowledgeGap

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/gaps", tags=["knowledge-gaps"])

_STATUSES = (STATUS_OPEN, STATUS_RESOLVED, STATUS_DISMISSED)

INLINE_SWEEP_COOLDOWN_SECONDS = 10 * 60


async def _inline_sweep_due(user_id: str, agent_id: str) -> bool:
    from app.core.cache.layer import CACHE_VERSION
    from app.core.memory.short_term import _get_redis

    key = f"{CACHE_VERSION}:gaps:inline-sweep:{user_id}:{agent_id}"
    try:
        return bool(
            await _get_redis().set(key, "1", nx=True, ex=INLINE_SWEEP_COOLDOWN_SECONDS)
        )
    except Exception:  # noqa: BLE001 — Redis being down is the usual cause
        logger.warning(
            "Gap sweep cooldown unreadable for agent %s; not sweeping inline.",
            agent_id, exc_info=True,
        )
        return False


class ResolveRequest(BaseModel):
    document_id: str | None = Field(
        default=None,
        description="The document that answers this question, if one was added.",
    )


@router.get("")
async def list_knowledge_gaps(
    status: str = Query(default=STATUS_OPEN),
    agent_id: str | None = Query(default=None),
    failure_mode: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    if status != "all" and status not in _STATUSES:
        raise HTTPException(status_code=400, detail=f"Unknown status '{status}'")
    if failure_mode and failure_mode not in FAILURE_PRECEDENCE:
        raise HTTPException(status_code=400, detail=f"Unknown failure_mode '{failure_mode}'")

    # Inline, not queued: the merchant is looking at this list. It reads runs and writes clusters, with no LLM call.
    if agent_id and await _inline_sweep_due(user.id, agent_id):
        swept = await refresh_gaps(db, user_id=user.id, agent_id=agent_id)
        if swept and (db.new or any(db.is_modified(row) for row in db.dirty)):
            await db.commit()

    gaps = await list_gaps(
        db,
        user_id=user.id,
        agent_id=agent_id,
        status=None if status == "all" else status,
        failure_mode=failure_mode,
        limit=limit,
    )

    from app.core.improvement import learn_views

    answers = await learn_views.answers_by_gap(db, user_id=user.id, agent_id=agent_id, gaps=gaps) if agent_id else {}
    from app.core.improvement.loop import DETECTION_WINDOW_HOURS

    return {
        "gaps": [{**_serialize_gap(gap), "answer": answers.get(str(gap.id))} for gap in gaps],
        "learning": await learn_views.settings_view(db, user.id, agent_id),
        # Each gap's occurrence_count is its failing customer questions over this many days.
        "window_days": DETECTION_WINDOW_HOURS // 24,
    }


@router.get("/stale-sources")
async def list_stale_sources(
    agent_id: str = Query(...),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Declared above /{gap_id}: FastAPI matches in declaration order and would read this as a gap id."""
    sources = await find_stale_sources(db, user_id=user.id, agent_id=agent_id)
    return {
        "stale_sources": [
            {
                "source_id": s.source_id,
                "title": s.title,
                "days_since_indexed": s.days_since_indexed,
                "citations": s.citations,
            }
            for s in sources
        ],
        "stale_after_days": STALE_AFTER_DAYS,
        "citation_window_days": CITATION_WINDOW_DAYS,
        "heavy_citations": HEAVY_CITATIONS,
    }


@router.get("/{gap_id}")
async def get_knowledge_gap(
    gap_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    gap = await get_gap(db, user_id=user.id, gap_id=gap_id)
    if gap is None:
        raise HTTPException(status_code=404, detail="Knowledge gap not found")

    return _serialize_gap(gap)


@router.post("/{gap_id}/resolve")
async def resolve_knowledge_gap(
    gap_id: str,
    req: ResolveRequest,
    background: BackgroundTasks,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    try:
        gap = await resolve_gap(
            db,
            user_id=user.id,
            gap_id=gap_id,
            resolved_by=user.id,
            document_id=req.document_id,
        )
    except UnknownDocument:
        raise HTTPException(
            status_code=404,
            detail="That document is not in this knowledge base. Pick one from the Sources tab.",
        ) from None
    if gap is None:
        raise HTTPException(status_code=404, detail="Knowledge gap not found")

    await db.commit()
    logger.info("Gap %s resolved by %s.", gap_id, user.id)

    # Queued because verification runs the full agent; resolved_at in the job id makes a re-resolve verify again.
    if await enqueue_gap_verification(
        user_id=user.id, agent_id=gap.agent_id, gap_id=gap_id, resolved_at=gap.resolved_at,
    ) is None:
        background.add_task(
            _verify_gap_later, user_id=user.id, agent_id=gap.agent_id, gap_id=gap_id,
        )
    return _serialize_gap(gap)


async def _verify_gap_later(*, user_id: str, agent_id: str, gap_id: str) -> None:
    from app.core.improvement import verify_resolved_gap
    from app.db.base import get_session_factory

    try:
        async with get_session_factory()() as session:
            await verify_resolved_gap(
                session, user_id=user_id, agent_id=agent_id, gap_id=gap_id,
            )
            await session.commit()
    except Exception:
        logger.exception("Background verification failed for gap %s.", gap_id)


@router.post("/{gap_id}/draft", dependencies=[Depends(limit_by_user("dashboard"))])
async def draft_gap_suggestion(
    gap_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    gap = await get_gap(db, user_id=user.id, gap_id=gap_id)
    if gap is None:
        raise HTTPException(status_code=404, detail="Knowledge gap not found")
    if not await take_draft_allowance(gap.agent_id):
        cap = get_settings().GAP_DRAFTS_PER_AGENT_PER_DAY
        raise HTTPException(
            status_code=429,
            detail=f"This agent has written its {cap} drafts for today. More can be written after midnight UTC.",
        )

    try:
        gap.suggested_content = await draft_suggestion(db, gap, user_id=user.id)
    except Exception as exc:  # noqa: BLE001 — the provider is the usual cause
        logger.warning("Could not draft a suggestion for gap %s: %s", gap_id, exc)
        raise HTTPException(
            status_code=503,
            detail="The draft could not be written just now. Try again in a moment.",
        ) from exc

    await db.commit()
    return _serialize_gap(gap)


@router.post("/{gap_id}/dismiss")
async def dismiss_knowledge_gap(
    gap_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    gap = await dismiss_gap(db, user_id=user.id, gap_id=gap_id, dismissed_by=user.id)
    if gap is None:
        raise HTTPException(status_code=404, detail="Knowledge gap not found")

    await db.commit()
    logger.info("Gap %s dismissed by %s.", gap_id, user.id)
    return _serialize_gap(gap)


@router.delete("/{gap_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_knowledge_gap(
    gap_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Anyone who may dismiss a gap may delete it. It returns only if the question fails again after the delete."""
    if not await delete_gap(db, user_id=user.id, gap_id=gap_id):
        raise HTTPException(status_code=404, detail="Knowledge gap not found")

    await db.commit()
    logger.info("Gap %s deleted by %s.", gap_id, user.id)


def _asked_in_window(gap: KnowledgeGap) -> int:
    """Zero for a gap last asked before the window: sweeps reset occurrence_count only for gaps they see again."""
    from app.core.improvement.loop import DETECTION_WINDOW_HOURS
    from app.core.time import as_utc, utc_now

    last = as_utc(gap.last_seen_at)
    if last is None or last < utc_now() - timedelta(hours=DETECTION_WINDOW_HOURS):
        return 0
    return gap.occurrence_count or 0


def _serialize_gap(gap: KnowledgeGap) -> dict:
    payload = {
        "id": str(gap.id),
        "agent_id": gap.agent_id,
        "question_text": gap.question_text,
        "cluster_key": gap.cluster_key,
        "cluster_terms": gap.cluster_terms or [],
        "occurrence_count": gap.occurrence_count,
        "asked_in_window": _asked_in_window(gap),
        "failure_mode": gap.failure_mode,
        "conflicting_sources": gap.conflicting_sources or [],
        "status": gap.status,
        "suggested_content": gap.suggested_content,
        "first_seen_at": gap.first_seen_at.isoformat() if gap.first_seen_at else None,
        "last_seen_at": gap.last_seen_at.isoformat() if gap.last_seen_at else None,
        "resolved_by": gap.resolved_by,
        "resolved_by_document_id": (
            str(gap.resolved_by_document_id) if gap.resolved_by_document_id else None
        ),
        "resolved_at": gap.resolved_at.isoformat() if gap.resolved_at else None,
        "verified_at": gap.verified_at.isoformat() if gap.verified_at else None,
        "verification_passed": gap.verification_passed,
        "verification_note": gap.verification_note,
    }
    payload["sample_run_ids"] = gap.sample_run_ids or []
    return payload
