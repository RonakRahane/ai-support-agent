# Cached per process for PRICE_TTL_SECONDS: the editing process sees a change at once, others within the TTL.

from __future__ import annotations

import logging
import math
import time
from dataclasses import asdict, dataclass, replace
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import JSON, func, literal, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.billing.credit_entries import CREDITS_PER_MESSAGE
from app.db.models import CreditPrice, LLMModel

logger = logging.getLogger(__name__)

MODEL_TIERS = ("basic", "pro")
PRICE_TTL_SECONDS = 30.0

# Knowledge work, priced per unit as a share of a credit; a missing row falls back to these (the seeded values).
OPERATION_CRAWL_PAGE = "crawl_page"
OPERATION_EMBEDDING_CHUNK = "embedding_chunk"
DEFAULT_OPERATION_PRICES: dict[str, Decimal] = {
    OPERATION_CRAWL_PAGE: Decimal("1"),
    OPERATION_EMBEDDING_CHUNK: Decimal("0.02"),
}
# A crawled page indexes into about this many 2,000-character chunks; used only to estimate before a crawl.
ESTIMATED_CHUNKS_PER_PAGE = 3


@dataclass(frozen=True)
class MessagePrice:
    model: str
    credits: int
    tier: str
    input_cost_per_1m: float
    output_cost_per_1m: float

    def to_state(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class RegisteredModel:
    """A registry row as model access needs it; allowed_plans None is every plan."""
    model_id: str
    display_name: str
    enabled: bool
    is_default: bool
    allowed_plans: frozenset[str] | None


@dataclass(frozen=True)
class _Registry:
    prices: dict[str, MessagePrice]
    default: MessagePrice | None
    loaded_at: float
    # In the order the model pickers list them.
    models: tuple[RegisteredModel, ...] = ()


@dataclass(frozen=True)
class _Operations:
    prices: dict[str, Decimal]
    loaded_at: float


_registry: _Registry | None = None
_operations: _Operations | None = None


def forget() -> None:
    """Drops this process's copies, so the next price is read from the database again."""
    global _registry, _operations
    _registry = None
    _operations = None


def _fresh(cached: _Registry | _Operations | None) -> bool:
    return cached is not None and time.monotonic() - cached.loaded_at < PRICE_TTL_SECONDS


_REGISTRY_COLUMNS = (
    LLMModel.model_id, LLMModel.tier, LLMModel.credits_per_message,
    LLMModel.input_cost_per_1m, LLMModel.output_cost_per_1m, LLMModel.is_default,
    LLMModel.display_name, LLMModel.is_enabled, LLMModel.sort_order, LLMModel.allowed_plans,
)


def registry_is_stale() -> bool:
    return not _fresh(_registry)


def registry_as_json():
    """Every registry row as one JSON array, for a caller reading it inside a larger statement (see remember)."""
    pairs = [part for col in _REGISTRY_COLUMNS for part in (literal(col.key), col)]
    return select(
        func.coalesce(func.json_agg(func.json_build_object(*pairs)), literal_column("'[]'::json"), type_=JSON)
    ).scalar_subquery()


def remember(rows: list[dict]) -> None:
    """Primes this process's registry with rows read elsewhere, in registry_as_json's shape."""
    _store_registry([SimpleNamespace(**row) for row in rows])


async def _registry_of(db: AsyncSession) -> _Registry:
    if _fresh(_registry):
        return _registry
    return _store_registry((await db.execute(select(*_REGISTRY_COLUMNS))).all())


def _store_registry(rows) -> _Registry:
    global _registry
    settings = get_settings()
    prices: dict[str, MessagePrice] = {}
    default: MessagePrice | None = None
    for row in rows:
        price = MessagePrice(
            model=row.model_id,
            credits=max(0, int(row.credits_per_message)),
            tier=row.tier,
            input_cost_per_1m=_rate(row.input_cost_per_1m, settings.LLM_INPUT_COST_PER_1M),
            output_cost_per_1m=_rate(row.output_cost_per_1m, settings.LLM_OUTPUT_COST_PER_1M),
        )
        prices[row.model_id] = price
        if row.is_default:
            default = price
    _registry = _Registry(
        prices=prices, default=default, loaded_at=time.monotonic(), models=_registered(rows),
    )
    return _registry


def _registered(rows) -> tuple[RegisteredModel, ...]:
    ordered = sorted(rows, key=lambda row: (row.sort_order or 0, row.display_name or row.model_id))
    return tuple(
        RegisteredModel(
            model_id=row.model_id,
            display_name=row.display_name or row.model_id,
            enabled=row.is_enabled is not False,
            is_default=bool(row.is_default),
            allowed_plans=None if row.allowed_plans is None else frozenset(row.allowed_plans),
        )
        for row in ordered
    )


async def registered_models(db: AsyncSession) -> tuple[RegisteredModel, ...]:
    """Every registry row, cached like the prices; raises when the registry cannot be read."""
    return (await _registry_of(db)).models


def _rate(value: object, fallback: float) -> float:
    # NULL is "not set"; 0.0 is a free model and stays free.
    return float(value) if isinstance(value, (int, float)) and value >= 0 else float(fallback)


async def message_price(db: AsyncSession, model: str | None) -> MessagePrice:
    """What one answered message on `model` costs; empty means the deployment model, as the agent loop does."""
    settings = get_settings()
    model_id = (model or "").strip() or settings.LLM_MODEL
    try:
        registry = await _registry_of(db)
    except Exception:
        logger.exception("Could not read model prices — pricing %s at the fallback rate.", model_id)
        registry = None

    if registry is not None:
        found = registry.prices.get(model_id)
        if found is not None:
            return found
        if registry.default is not None:
            # An unlisted model (the deployment default, or a removed one) costs what the default model does, never 0.
            return replace(registry.default, model=model_id)
    return MessagePrice(
        model=model_id,
        credits=CREDITS_PER_MESSAGE,
        tier=MODEL_TIERS[0],
        input_cost_per_1m=float(settings.LLM_INPUT_COST_PER_1M),
        output_cost_per_1m=float(settings.LLM_OUTPUT_COST_PER_1M),
    )


async def agent_message_price(db: AsyncSession, *, user_id: str, agent_id: str) -> MessagePrice:
    """The price of a message on the model this agent will answer on, for estimates made before a run:
    its own model, or its plan's default when the plan may not use it (as preflight decides)."""
    from app.core.agent.tuning import load_agent_tuning
    from app.core.billing import model_access
    from app.core.billing.limits import plan_slug_for

    tuning = await load_agent_tuning(db, user_id=user_id, agent_id=agent_id)
    plan_slug = await plan_slug_for(db, user_id)
    replacement = await model_access.replacement_model(db, tuning.model, plan_slug) if plan_slug else None
    return await message_price(db, replacement or tuning.model)


async def read_operation_prices(db: AsyncSession) -> dict[str, Decimal]:
    """Uncached, for the admin page; a missing row is its seeded default."""
    rows = (await db.execute(select(CreditPrice.operation, CreditPrice.credits))).all()
    prices = dict(DEFAULT_OPERATION_PRICES)
    prices.update({row.operation: Decimal(row.credits) for row in rows if row.operation in prices})
    return prices


async def operation_prices(db: AsyncSession) -> dict[str, Decimal]:
    """Credits per crawled page and per indexed chunk; the seeded defaults if the table cannot be read."""
    global _operations
    if _fresh(_operations):
        return dict(_operations.prices)
    try:
        prices = await read_operation_prices(db)
    except Exception:
        logger.exception("Could not read knowledge prices — using the defaults.")
        return dict(DEFAULT_OPERATION_PRICES)
    _operations = _Operations(prices=prices, loaded_at=time.monotonic())
    return dict(prices)


def prices_view(prices: dict[str, Decimal]) -> dict[str, float]:
    return {operation: float(credits) for operation, credits in prices.items()}


def credits_for_units(units: int, price: Decimal) -> int:
    """A source's total, rounded up once: a fraction of a credit per chunk is still charged for the whole job."""
    if units <= 0 or price <= 0:
        return 0
    return math.ceil(Decimal(units) * price)


def page_estimate(prices: dict[str, Decimal]) -> Decimal:
    """What one crawled page will likely cost, crawling and indexing together, for checks made before a crawl."""
    return prices[OPERATION_CRAWL_PAGE] + ESTIMATED_CHUNKS_PER_PAGE * prices[OPERATION_EMBEDDING_CHUNK]
