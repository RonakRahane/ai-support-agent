"""Only approval makes a pair searchable."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.api.dependencies.qa_ownership import _owned_pair, _owned_source
from app.config import get_settings
from app.core.cache.allowance import give_back, take_daily
from app.core.knowledge.qa import GroundingLost, approve, edit, reject, unindex_pair
from app.core.knowledge.qa_generation import GENERATION_ALLOWANCE, MAX_PAIRS_PER_SOURCE
from app.core.security.rate_limit_http import limit_by_user
from app.db.base import get_db
from app.db.models import QAPair
from app.db.tables.knowledge import QA_STATUSES
from app.workers.jobs import enqueue_qa_generation

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/qa", tags=["qa"])


class GenerateRequest(BaseModel):
    source_id: str = Field(..., description="The knowledge source to generate from.")


class GenerationAccepted(BaseModel):
    source_id: str
    queued: bool
    pending: int
    cap: int
    message: str


class EditRequest(BaseModel):
    question: str | None = Field(default=None, min_length=1, max_length=2000)
    answer: str | None = Field(default=None, min_length=1, max_length=20000)
    note: str = Field(default="", max_length=500)


class RejectRequest(BaseModel):
    note: str = Field(default="", max_length=500)


@router.get("/pairs")
async def list_pairs(
    agent_id: str = Query(..., description="The agent whose queue to read."),
    status: str | None = Query(default=None),
    source_id: str | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=500),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)

    if status is not None and status not in QA_STATUSES:
        raise HTTPException(status_code=400, detail=f"status must be one of {QA_STATUSES}")

    counts = dict(
        (row.status, row.n)
        for row in (
            await db.execute(
                select(QAPair.status, func.count().label("n"))
                .where(QAPair.agent_id == agent_id)
                .group_by(QAPair.status)
            )
        ).all()
    )

    query = select(QAPair).where(QAPair.agent_id == agent_id)
    if status is not None:
        query = query.where(QAPair.status == status)
    if source_id is not None:
        await _owned_source(db, source_id, user)
        query = query.where(QAPair.source_id == source_id)

    pairs = (
        await db.execute(query.order_by(QAPair.created_at.desc()).limit(limit))
    ).scalars().all()

    return {
        "pairs": [_serialize(pair) for pair in pairs],
        "counts": {name: int(counts.get(name, 0)) for name in QA_STATUSES},
        "cap_per_source": MAX_PAIRS_PER_SOURCE,
    }


@router.post(
    "/generate", response_model=GenerationAccepted, status_code=202,
    dependencies=[Depends(limit_by_user("dashboard"))],
)
async def generate(
    req: GenerateRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    source = await _owned_source(db, req.source_id, user)

    if source.status != "READY":
        raise HTTPException(
            status_code=409,
            detail=(
                f"This document is {source.status.lower()}, not ready. "
                "Generation reads its indexed chunks, so it has to wait until "
                "processing finishes."
            ),
        )
    if source.source_type == "qa":
        raise HTTPException(
            status_code=400,
            detail=(
                "This is the Approved Q&A index, not a document. Generate from "
                "the document the pairs should come from."
            ),
        )
    if source.source_type == "note":
        # Notes chunks are replaced on every save, so pairs drafted from them would cite chunks that vanish.
        raise HTTPException(
            status_code=400,
            detail="These are your agent's notes, not a document. The agent already answers from them directly.",
        )

    pending = int(
        (
            await db.execute(
                select(func.count())
                .select_from(QAPair)
                .where(QAPair.source_id == source.id, QAPair.status != "rejected")
            )
        ).scalar()
        or 0
    )
    if pending >= MAX_PAIRS_PER_SOURCE:
        # The pipeline enforces the cap too; checking here avoids queueing a job that would give up at once.
        raise HTTPException(
            status_code=409,
            detail=(
                f"This document already has {pending} pairs waiting for review "
                f"(the cap is {MAX_PAIRS_PER_SOURCE}). Work through them first."
            ),
        )

    cap = get_settings().QA_GENERATIONS_PER_AGENT_PER_DAY
    if not await take_daily(GENERATION_ALLOWANCE, source.agent_id, cap, what="Q&A generation"):
        raise HTTPException(
            status_code=429,
            detail=f"This agent has generated Q&A {cap} times today. More can be generated after midnight UTC.",
        )

    queued = await enqueue_qa_generation(
        source_id=str(source.id), user_id=user.id, agent_id=source.agent_id,
    )
    if queued is None:
        await give_back(GENERATION_ALLOWANCE, source.agent_id, what="Q&A generation")
        # No inline fallback when the queue is down: a retry beats holding the request open for many model calls.
        raise HTTPException(
            status_code=503,
            detail="The job queue is unavailable. Nothing was started — please try again.",
        )

    return GenerationAccepted(
        source_id=str(source.id),
        queued=True,
        pending=pending,
        cap=MAX_PAIRS_PER_SOURCE,
        message=f"Reading {source.title}. Generated pairs appear here for review.",
    )


@router.get("/pairs/{pair_id}")
async def get_pair(
    pair_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    pair = await _owned_pair(db, pair_id, user)
    return _serialize(pair)


@router.post("/pairs/{pair_id}/approve")
async def approve_pair(
    pair_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    pair = await _owned_pair(db, pair_id, user)
    if pair.status == "rejected":
        raise HTTPException(
            status_code=409,
            detail="This pair was rejected. Edit it if you want to reconsider it.",
        )

    try:
        await approve(db, pair, approved_by=user.id)
    except GroundingLost as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    await db.commit()
    return _serialize(pair)


@router.patch("/pairs/{pair_id}")
async def edit_pair(
    pair_id: str,
    req: EditRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    pair = await _owned_pair(db, pair_id, user)
    if req.question is None and req.answer is None:
        raise HTTPException(status_code=400, detail="Nothing to change.")

    try:
        await edit(
            db, pair,
            question=req.question, answer=req.answer,
            edited_by=user.id, note=req.note,
        )
    except GroundingLost as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await db.commit()
    return _serialize(pair)


@router.post("/pairs/{pair_id}/reject")
async def reject_pair(
    pair_id: str,
    req: RejectRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    pair = await _owned_pair(db, pair_id, user)
    await reject(db, pair, rejected_by=user.id, note=req.note)
    await db.commit()
    return _serialize(pair)


@router.delete("/pairs/{pair_id}")
async def delete_pair(
    pair_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    pair = await _owned_pair(db, pair_id, user)
    if pair.status == "approved":
        raise HTTPException(
            status_code=409,
            detail=(
                "This pair is approved and is answering customers right now. "
                "Reject it first — then it can be deleted."
            ),
        )

    # Explicit although trg_qa_pairs_unindex also unindexes; the trigger covers paths with no code, like cascades.
    await unindex_pair(db, pair)
    question = pair.question
    await db.delete(pair)
    await db.commit()

    logger.warning("Q&A pair %s deleted by %s: %r", pair_id, user.id, question[:120])
    return {"deleted": True, "id": str(pair_id), "question": question}


def _serialize(pair: QAPair) -> dict:
    body = {
        "id": str(pair.id),
        "agent_id": pair.agent_id,
        "origin": pair.origin or "document",
        "source_id": str(pair.source_id) if pair.source_id else None,
        "question": pair.question,
        "answer": pair.answer,
        "citations": list(pair.citations or []),
        "page": pair.page,
        "heading_path": pair.heading_path,
        "confidence": pair.confidence,
        "status": pair.status,
        "indexed": pair.status == "approved",
        "review_note": pair.review_note,
        "stale_reason": pair.stale_reason,
        "stale_from": pair.stale_from,
        "created_at": pair.created_at.isoformat() if pair.created_at else None,
        "updated_at": pair.updated_at.isoformat() if pair.updated_at else None,
        "approved_at": pair.approved_at.isoformat() if pair.approved_at else None,
        "approved_by": pair.approved_by,
    }
    return body
