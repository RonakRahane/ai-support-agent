import logging
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, require_admin
from app.core.billing import pricing
from app.core.billing.plans import plan_catalogue
from app.core.llm.availability import is_permanent_failure, probe_models
from app.core.security import rate_limit, rate_limit_http
from app.db.base import get_db
from app.db.models import Agent, LLMModel

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["admin"],
    dependencies=[Depends(rate_limit_http.limit_by_user("admin"))],
)


@router.get("/rate-limits")
async def get_rate_limits(user: User = Depends(require_admin)) -> dict:
    """Ceilings and this worker's totals only; a per-tenant breakdown would leak other merchants' volume."""
    return rate_limit.describe_limits()


# Credits one answered message on the model costs; the tier is the label merchants see.
MAX_CREDITS_PER_MESSAGE = 1000
ModelTier = Literal["basic", "pro"]


class ModelCreateRequest(BaseModel):
    model_id: str
    display_name: str
    provider: str
    description: str | None = None
    input_cost_per_1m: float = Field(default=0.0, ge=0)
    output_cost_per_1m: float = Field(default=0.0, ge=0)
    is_enabled: bool = True
    is_default: bool = False
    sort_order: int = 0
    tier: ModelTier = "basic"
    credits_per_message: int = Field(default=2, ge=0, le=MAX_CREDITS_PER_MESSAGE)
    # Plan slugs that may use the model; null is every plan, including plans added later.
    allowed_plans: list[str] | None = None
    # Reasoning effort sent to OpenRouter. "none" disables thinking; "low"/"medium"/"high"/"xhigh"/"max"
    # or any provider-specific string is forwarded verbatim. None = server env default.
    reasoning_effort: str | None = Field(default=None, max_length=50)


class ModelUpdateRequest(BaseModel):
    display_name: str | None = None
    provider: str | None = None
    description: str | None = None
    input_cost_per_1m: float | None = Field(default=None, ge=0)
    output_cost_per_1m: float | None = Field(default=None, ge=0)
    is_enabled: bool | None = None
    is_default: bool | None = None
    sort_order: int | None = None
    tier: ModelTier | None = None
    credits_per_message: int | None = Field(default=None, ge=0, le=MAX_CREDITS_PER_MESSAGE)
    allowed_plans: list[str] | None = None
    # Reasoning effort for this model; None = leave unchanged.
    reasoning_effort: str | None = Field(default=None, max_length=50)


# Columns that cannot be NULL: an explicit null in an update means "leave it", not a refused write.
_REQUIRED_MODEL_FIELDS = frozenset({"display_name", "provider", "tier", "credits_per_message"})

KnowledgeOperation = Literal["crawl_page", "embedding_chunk"]


class CreditPricePatch(BaseModel):
    # A share of a credit is allowed: an indexed chunk costs far less than one (pricing.credits_for_units).
    credits: Decimal = Field(ge=0, le=MAX_CREDITS_PER_MESSAGE, max_digits=10, decimal_places=4)


def _model_dict(model: LLMModel) -> dict:
    return {
        "id": str(model.id),
        "model_id": model.model_id,
        "display_name": model.display_name,
        "provider": model.provider,
        "description": model.description,
        "input_cost_per_1m": model.input_cost_per_1m,
        "output_cost_per_1m": model.output_cost_per_1m,
        "is_enabled": model.is_enabled,
        "is_default": model.is_default,
        "sort_order": model.sort_order,
        "tier": model.tier,
        "credits_per_message": model.credits_per_message,
        "allowed_plans": model.allowed_plans,
        "reasoning_effort": model.reasoning_effort,
        "created_at": model.created_at.isoformat() if model.created_at else None,
        "updated_at": model.updated_at.isoformat() if model.updated_at else None,
    }

async def _checked_plans(db: AsyncSession, slugs: list[str] | None) -> list[str] | None:
    """Refuses an empty checklist and a slug that names no plan; null stays null, every plan."""
    if slugs is None:
        return None
    chosen = list(dict.fromkeys(slug.strip() for slug in slugs if slug.strip()))
    if not chosen:
        raise HTTPException(
            status_code=422,
            detail="Tick at least one plan. To take the model away from everyone, disable it instead.",
        )
    # Retired plans count: their subscribers keep the models they were given.
    known = {slug for slug, _ in (await db.execute(plan_catalogue(on_sale_only=False))).all()}
    unknown = [slug for slug in chosen if slug not in known]
    if unknown:
        raise HTTPException(status_code=422, detail=f"No plan is called {', '.join(map(repr, unknown))}.")
    return chosen


@router.get("/credit-prices")
async def list_credit_prices(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Credits per crawled page and per indexed chunk: what adding knowledge costs a merchant."""
    return pricing.prices_view(await pricing.read_operation_prices(db))


@router.patch("/credit-prices/{operation}")
async def update_credit_price(
    operation: KnowledgeOperation,
    body: CreditPricePatch,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await db.execute(
        text(
            "INSERT INTO credit_prices (operation, credits) VALUES (:operation, :credits) "
            "ON CONFLICT (operation) DO UPDATE SET credits = EXCLUDED.credits, updated_at = now()"
        ),
        {"operation": operation, "credits": body.credits},
    )
    await db.commit()
    pricing.forget()
    logger.info("Platform admin %s set %s to %s credits.", user.id, operation, body.credits)
    return pricing.prices_view(await pricing.read_operation_prices(db))


@router.get("/models")
async def list_models(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LLMModel).order_by(LLMModel.sort_order, LLMModel.display_name)
    )
    models = result.scalars().all()
    return [_model_dict(m) for m in models]


@router.post("/models", status_code=201)
async def create_model(
    body: ModelCreateRequest,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(LLMModel).where(LLMModel.model_id == body.model_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"Model '{body.model_id}' already exists")
    allowed_plans = await _checked_plans(db, body.allowed_plans)

    if body.is_default:
        await db.execute(
            update(LLMModel).where(LLMModel.is_default.is_(True)).values(is_default=False)
        )

    model = LLMModel(
        model_id=body.model_id,
        display_name=body.display_name,
        provider=body.provider,
        description=body.description,
        input_cost_per_1m=body.input_cost_per_1m,
        output_cost_per_1m=body.output_cost_per_1m,
        is_enabled=body.is_enabled,
        is_default=body.is_default,
        sort_order=body.sort_order,
        tier=body.tier,
        credits_per_message=body.credits_per_message,
        allowed_plans=allowed_plans,
        reasoning_effort=body.reasoning_effort or None,
    )
    db.add(model)
    await db.commit()
    pricing.forget()
    await db.refresh(model)

    return _model_dict(model)


@router.put("/models/{model_uuid}")
async def update_model(
    model_uuid: str,
    body: ModelUpdateRequest,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    _require_uuid(model_uuid)

    result = await db.execute(
        select(LLMModel).where(LLMModel.id == model_uuid)
    )
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    if body.is_default is True and not model.is_default:
        await db.execute(
            update(LLMModel).where(
                LLMModel.is_default == True, LLMModel.id != model.id  # noqa: E712
            ).values(is_default=False)
        )

    update_fields = body.model_dump(exclude_unset=True)
    if "allowed_plans" in update_fields:
        update_fields["allowed_plans"] = await _checked_plans(db, update_fields["allowed_plans"])
    for field, value in update_fields.items():
        if value is None and field in _REQUIRED_MODEL_FIELDS:
            continue
        setattr(model, field, value)

    await db.commit()
    pricing.forget()
    await db.refresh(model)

    return _model_dict(model)


@router.post("/models/check")
async def check_models(
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    models = (
        await db.execute(select(LLMModel).order_by(LLMModel.sort_order, LLMModel.display_name))
    ).scalars().all()
    if not models:
        return {"checked": 0, "results": []}

    results = await probe_models([m.model_id for m in models])
    in_use = dict(
        (
            await db.execute(
                select(Agent.model, func.count(Agent.id)).group_by(Agent.model)
            )
        ).all()
    )

    return {
        "checked": len(results),
        "results": [
            {
                "model_id": r.model_id,
                "display_name": m.display_name,
                "is_enabled": m.is_enabled,
                "is_default": m.is_default,
                "agents_using": int(in_use.get(m.model_id, 0)),
                "reachable": r.reachable,
                "supports_tools": r.supports_tools,
                "usable": r.usable,
                "permanent": is_permanent_failure(r),
                "detail": r.detail,
            }
            for m, r in zip(models, results)
        ],
    }


@router.delete("/models/{model_uuid}", status_code=204)
async def delete_model(
    model_uuid: str,
    user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    _require_uuid(model_uuid)

    result = await db.execute(
        select(LLMModel).where(LLMModel.id == model_uuid)
    )
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    in_use = await db.scalar(
        select(func.count(Agent.id)).where(Agent.model == model.model_id)
    ) or 0
    if in_use:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{in_use} agent{'s' if in_use != 1 else ''} still use "
                f"'{model.model_id}'. Disable it instead — that removes it from "
                "every dropdown and leaves those agents working."
            ),
        )

    await db.delete(model)
    await db.commit()
    pricing.forget()


def _require_uuid(value: str) -> None:
    import uuid as _uuid

    try:
        _uuid.UUID(value)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid model UUID")
