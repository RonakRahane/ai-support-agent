from __future__ import annotations


from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.core.time import utc_now
from app.db.base import get_db
from app.db.models import PlatformNotice


router = APIRouter(prefix="/api/v1", tags=["platform"])


@router.get("/notice")
async def current_notice(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    now = utc_now()
    notice = (
        await db.execute(
            select(PlatformNotice)
            .where(
                PlatformNotice.is_active.is_(True),
                or_(PlatformNotice.starts_at.is_(None), PlatformNotice.starts_at <= now),
                or_(PlatformNotice.ends_at.is_(None), PlatformNotice.ends_at > now),
            )
            .order_by(PlatformNotice.created_at.desc())
            .limit(1)
        )
    ).scalars().first()

    if notice is None:
        return {"notice": None}

    return {
        "notice": {
            "id": str(notice.id),
            "message": notice.message,
            "level": notice.level,
            "created_at": notice.created_at.isoformat() if notice.created_at else None,
        }
    }
