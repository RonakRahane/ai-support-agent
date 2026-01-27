from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User
from app.db.models import KnowledgeSource, QAPair


async def _owned_pair(db: AsyncSession, pair_id: str, user: User) -> QAPair:
    try:
        uuid.UUID(str(pair_id))
    except ValueError:
        raise HTTPException(status_code=404, detail="Q&A pair not found")

    pair = (
        await db.execute(
            select(QAPair).where(QAPair.id == pair_id, QAPair.user_id == user.id)
        )
    ).scalar_one_or_none()
    if pair is None:
        raise HTTPException(status_code=404, detail="Q&A pair not found")
    return pair


async def _owned_source(db: AsyncSession, source_id: str, user: User) -> KnowledgeSource:
    try:
        uuid.UUID(str(source_id))
    except ValueError:
        raise HTTPException(status_code=404, detail="Document not found")

    source = (
        await db.execute(
            select(KnowledgeSource).where(
                KnowledgeSource.id == source_id, KnowledgeSource.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return source
