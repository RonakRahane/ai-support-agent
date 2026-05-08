import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, require_admin
from app.api.routes.admin import _require_uuid
from app.core.security import rate_limit_http
from app.core.time import utc_now
from app.db.base import get_db
from app.db.models import PlatformNotice
from app.db.models import User as UserRow

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["admin"],
    dependencies=[Depends(rate_limit_http.limit_by_user("admin"))],
)


class NoticeRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    level: Literal["info", "warning", "critical"] = "info"
    # Aware datetimes only: asyncpg rejects naive ones for timestamptz, so a missing offset is a 422, not a 500.
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def window_must_be_ordered(self) -> "NoticeRequest":
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at.")
        return self


def _notice_json(notice: PlatformNotice) -> dict:
    return {
        "id": str(notice.id),
        "message": notice.message,
        "level": notice.level,
        "is_active": notice.is_active,
        "starts_at": notice.starts_at.isoformat() if notice.starts_at else None,
        "ends_at": notice.ends_at.isoformat() if notice.ends_at else None,
        "created_by": notice.created_by,
        "created_at": notice.created_at.isoformat() if notice.created_at else None,
    }


@router.get("/notices")
async def list_notices(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(PlatformNotice).order_by(PlatformNotice.created_at.desc()).limit(50)
        )
    ).scalars().all()
    return [_notice_json(n) for n in rows]


@router.post("/notices", status_code=201)
async def create_notice(
    body: NoticeRequest,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    author = await db.scalar(select(UserRow.email).where(UserRow.id == user.id))

    notice = PlatformNotice(
        message=body.message.strip(),
        level=body.level,
        starts_at=body.starts_at,
        ends_at=body.ends_at,
        created_by=author or user.id,
    )
    db.add(notice)
    await db.commit()
    await db.refresh(notice)
    logger.info("Platform notice posted by %s: %s", notice.created_by, notice.message[:80])
    return _notice_json(notice)


@router.post("/notices/{notice_id}/retire")
async def retire_notice(
    notice_id: str,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    _require_uuid(notice_id)
    notice = (
        await db.execute(select(PlatformNotice).where(PlatformNotice.id == notice_id))
    ).scalar_one_or_none()
    if not notice:
        raise HTTPException(status_code=404, detail="Notice not found")

    notice.is_active = False
    notice.updated_at = utc_now()
    await db.commit()
    await db.refresh(notice)
    return _notice_json(notice)


@router.delete("/notices/{notice_id}", status_code=204)
async def delete_notice(
    notice_id: str,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    _require_uuid(notice_id)
    notice = (
        await db.execute(select(PlatformNotice).where(PlatformNotice.id == notice_id))
    ).scalar_one_or_none()
    if not notice:
        raise HTTPException(status_code=404, detail="Notice not found")

    logger.info(
        "Platform notice %s deleted by %s (level=%s, posted %s): %r",
        notice_id, user.id, notice.level, notice.created_at, (notice.message or "")[:120],
    )
    await db.delete(notice)
    await db.commit()
    return Response(status_code=204)
