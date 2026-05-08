import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, require_admin
from app.core.billing.plans import DEFAULT_PLANS as _DEFAULT_PLANS
from app.core.billing.plans import INTERNAL_PLAN as _INTERNAL_PLAN
from app.core.billing.plans import get_default_plan as _get_default_plan
from app.core.security import rate_limit_http
from app.core.time import utc_now
from app.db.base import get_db
from app.db.models import Plan as PlanRow

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["admin"],
    dependencies=[Depends(rate_limit_http.limit_by_user("admin"))],
)


# Plan edits: -1 means unlimited; null resets to the code default, never to unlimited.
# Prices here are display only: Polar charges its own product price, so change both.


class PlanPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    price_usd_month: float | None = Field(default=None, ge=0)
    price_usd: float | None = Field(default=None, ge=0)
    credits: int | None = Field(default=None, ge=0)
    polar_product_id: str | None = Field(default=None, max_length=255)
    max_conversations_month: int | None = Field(default=None, ge=-1)
    max_documents: int | None = Field(default=None, ge=-1)
    max_stores: int | None = Field(default=None, ge=-1)
    trace_retention_days: int | None = Field(default=None, ge=-1)
    max_crawl_pages: int | None = Field(default=None, ge=-1)
    max_agents: int | None = Field(default=None, ge=-1)
    max_memory_entries: int | None = Field(default=None, ge=-1)
    max_domains: int | None = Field(default=None, ge=-1)
    max_note_chars: int | None = Field(default=None, ge=-1)
    max_storage_mb: int | None = Field(default=None, ge=-1)
    self_improvement: bool | None = None
    powered_by_badge: bool | None = None
    sort_order: int | None = None
    is_active: bool | None = None


_LIMIT_FIELDS = (
    "max_conversations_month", "max_documents", "max_stores", "trace_retention_days",
    "max_crawl_pages", "max_agents", "max_memory_entries", "max_domains", "max_note_chars",
    "max_storage_mb",
)


def _plan_json(row: PlanRow) -> dict:
    default = _get_default_plan(row.slug) if row.kind == "plan" else None
    return {
        "id": str(row.id),
        "slug": row.slug,
        "kind": row.kind,
        "name": row.name,
        "price_usd_month": row.price_usd_month,
        "price_usd": row.price_usd,
        "credits": row.credits,
        "polar_product_id": row.polar_product_id,
        "limits": {field: getattr(row, field) for field in _LIMIT_FIELDS},
        "defaults": (
            {field: getattr(default, field) for field in _LIMIT_FIELDS} if default else None
        ),
        "self_improvement": row.self_improvement,
        "powered_by_badge": row.powered_by_badge,
        "sort_order": row.sort_order,
        "is_active": bool(row.is_active),
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.get("/plans")
async def list_plans_admin(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(PlanRow).order_by(PlanRow.kind, PlanRow.sort_order.nulls_last(), PlanRow.slug))
    ).scalars().all()
    return {
        "plans": [_plan_json(r) for r in rows],
        "internal": _INTERNAL_PLAN.to_dict(),
        "builtin_slugs": [p.slug for p in _DEFAULT_PLANS],
    }


@router.patch("/plans/{slug}")
async def patch_plan(
    slug: str,
    body: PlanPatch,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    row = (await db.execute(select(PlanRow).where(PlanRow.slug == slug))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="No such plan.")
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Nothing to change.")
    if row.kind == "topup" and "credits" in changes and not changes["credits"]:
        raise HTTPException(status_code=422, detail="A pack must grant at least one credit.")
    for field, value in changes.items():
        setattr(row, field, value)
    row.updated_at = utc_now()
    await db.commit()
    await db.refresh(row)
    logger.info("Plan %s edited by %s: %s", slug, user.id, ", ".join(sorted(changes)))
    return _plan_json(row)
