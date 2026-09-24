from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.billing.events import REFUND_EVENTS
from app.core.billing.subscription_plans import _resolve_plan_slug, _sellable_slugs
from app.core.billing.plans import INTERNAL_PLAN_SLUG
from app.core.billing.usage import UsageService

pytestmark = pytest.mark.asyncio


def _db(rows: list | None = None, first=None):
    db = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = rows or []
    result.first.return_value = first
    db.execute = AsyncMock(return_value=result)
    return db


class TestThePlanSlugIsNotTheProvidersToChoose:
    async def test_internal_can_never_arrive_from_a_payload(self):
        db = _db(rows=["free", "starter", "growth", "pro"])

        slug = await _resolve_plan_slug(db, {"metadata": {"plan_slug": "internal"}})

        assert slug is None, "the unlimited staff plan is not a product anyone can buy"

    async def test_a_slug_we_do_not_sell_is_refused(self):
        db = _db(rows=["free", "starter", "growth", "pro"])

        assert await _resolve_plan_slug(db, {"metadata": {"plan_slug": "enterprise"}}) is None
        assert await _resolve_plan_slug(db, {"metadata": {"plan_slug": "../../pro"}}) is None

    async def test_a_slug_we_do_sell_is_accepted(self):
        db = _db(rows=["free", "starter", "growth", "pro"])

        assert await _resolve_plan_slug(db, {"metadata": {"plan_slug": "Growth"}}) == "growth"

    async def test_the_product_id_wins_over_the_metadata(self):
        row = MagicMock(slug="starter", kind="plan")
        db = _db(rows=["free", "starter", "growth", "pro"], first=row)

        slug = await _resolve_plan_slug(
            db, {"product_id": "prod_123", "metadata": {"plan_slug": "pro"}}
        )

        assert slug == "starter", "the paid-for product decides the plan, not the metadata"

    async def test_internal_is_not_in_the_sellable_set(self):
        db = _db(rows=["free", "starter", INTERNAL_PLAN_SLUG])

        assert INTERNAL_PLAN_SLUG not in await _sellable_slugs(db)


class TestStaffStatusNeedsAVerifiedAddress:
    def test_an_unverified_allowlisted_address_is_not_staff(self, monkeypatch):
        monkeypatch.setenv("PLATFORM_ADMIN_EMAILS", "ops@company.com")
        from app.config import reset_settings_cache

        reset_settings_cache()

        assert UsageService.is_platform_staff("admin", "ops@company.com", False) is False

    def test_a_verified_allowlisted_address_is_staff(self, monkeypatch):
        monkeypatch.setenv("PLATFORM_ADMIN_EMAILS", "ops@company.com")
        from app.config import reset_settings_cache

        reset_settings_cache()

        assert UsageService.is_platform_staff("admin", "ops@company.com", True) is True

    def test_the_role_needs_no_address_at_all(self):
        assert UsageService.is_platform_staff("super_admin", None, False) is True

    def test_verification_defaults_to_false(self):
        assert UsageService.is_platform_staff("admin", "ops@company.com") is False


def test_every_spelling_of_a_reversal_is_listened_for():
    """Polar sends order.refunded, refund.created and refund.updated; each recomputes the refunded total, so none withdraws twice."""
    assert {"order.refunded", "refund.created", "refund.updated"} <= REFUND_EVENTS
