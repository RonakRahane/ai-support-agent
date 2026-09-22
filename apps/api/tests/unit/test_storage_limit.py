from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.config import Settings
from app.core.billing.plans import (
    DEFAULT_PLANS,
    INTERNAL_PLAN,
    UNLIMITED,
    get_default_plan,
    plan_from_row,
)
from app.core.billing.usage import (
    BYTES_PER_MB,
    FEATURE_STORAGE,
    UsageService,
    unmetered_usage_summary,
)
from app.core.knowledge import intake_checks
from app.core.knowledge.intake_checks import (
    _enforce_stock_quotas,
    format_size,
    refuse_if_it_does_not_fit,
    storage_room_refusal,
)

MB = BYTES_PER_MB


def _billing(monkeypatch, enabled: bool = True) -> None:
    monkeypatch.setattr(
        "app.core.billing.usage.get_settings",
        lambda: Settings(LLM_PROVIDER="ollama", LLM_MODEL="t", BILLING_ENABLED=enabled),
    )


def _service(monkeypatch, *, plan: str = "free", sources: int = 0, stored: int = 0) -> UsageService:
    _billing(monkeypatch)
    service = UsageService(AsyncMock())
    service.get_plan_slug = AsyncMock(return_value=plan)
    monkeypatch.setattr(
        "app.core.billing.usage.get_plan", AsyncMock(side_effect=lambda _db, slug: get_default_plan(slug))
    )
    service.count_stock = AsyncMock(return_value=(sources, stored))
    return service


def _intake_uses(monkeypatch, service: UsageService) -> None:
    monkeypatch.setattr(intake_checks, "UsageService", lambda _db: service)


def _plan_row(**limits) -> SimpleNamespace:
    fields = (
        "max_conversations_month", "max_documents", "max_stores", "trace_retention_days",
        "max_crawl_pages", "max_agents", "max_memory_entries", "max_domains", "max_note_chars",
        "max_storage_mb", "self_improvement", "powered_by_badge", "sort_order",
    )
    row = dict.fromkeys(fields)
    row.update(slug="starter", name="Starter", price_usd_month=9.0, **limits)
    return SimpleNamespace(**row)


class TestPlanStorageLimits:
    def test_every_plan_has_its_storage_in_megabytes(self):
        ladder = {plan.slug: (plan.max_documents, plan.max_storage_mb) for plan in DEFAULT_PLANS}
        assert ladder == {
            "free": (10, 50),
            "starter": (100, 500),
            "growth": (500, 2_048),
            "pro": (2_000, 10_240),
        }

    def test_staff_storage_is_unlimited(self):
        assert INTERNAL_PLAN.max_storage_mb == UNLIMITED

    def test_a_catalogue_row_without_the_column_set_takes_the_code_default(self):
        assert plan_from_row("starter", _plan_row(max_storage_mb=None)).max_storage_mb == 500

    def test_an_admin_override_wins_over_the_code_default(self):
        assert plan_from_row("starter", _plan_row(max_storage_mb=750)).max_storage_mb == 750
        assert plan_from_row("starter", _plan_row(max_storage_mb=UNLIMITED)).max_storage_mb == UNLIMITED

    def test_the_plan_shown_to_the_dashboard_carries_the_limit(self):
        assert get_default_plan("growth").to_dict()["limits"]["storage_mb"] == 2_048


class TestSizes:
    @pytest.mark.parametrize(("size", "shown"), [
        (0, "0 KB"), (1, "1 KB"), (1_500, "2 KB"), (500_000, "489 KB"),
        (MB, "1 MB"), (12_900_000, "12.3 MB"), (50 * MB, "50 MB"),
        (2_048 * MB, "2 GB"), (1_536 * MB, "1.5 GB"),
    ])
    def test_sizes_read_the_way_a_merchant_expects(self, size, shown):
        assert format_size(size) == shown


class TestStockCheck:
    async def test_both_limits_come_from_one_plan_read_and_one_count(self, monkeypatch):
        service = _service(monkeypatch, plan="starter", sources=12, stored=40 * MB)

        sources, storage = await service.check_stock("user_1")

        assert (sources.allowed, sources.used, sources.limit) == (True, 12, 100)
        assert (storage.allowed, storage.used, storage.limit) == (True, 40 * MB, 500 * MB)
        service.count_stock.assert_awaited_once()
        service.get_plan_slug.assert_awaited_once()

    async def test_full_storage_is_refused_at_the_limit_not_after_it(self, monkeypatch):
        _, storage = await _service(monkeypatch, stored=50 * MB).check_stock("user_1")

        assert storage.allowed is False
        assert storage.remaining == 0

    async def test_disabled_billing_never_blocks(self, monkeypatch):
        _billing(monkeypatch, enabled=False)
        service = UsageService(AsyncMock())
        service.count_stock = AsyncMock()

        sources, storage = await service.check_stock("user_1")

        assert sources.allowed and storage.allowed
        assert storage.limit == UNLIMITED
        service.count_stock.assert_not_awaited()

    async def test_fails_open_when_the_database_is_unreachable(self, monkeypatch):
        service = _service(monkeypatch)
        service.count_stock = AsyncMock(side_effect=RuntimeError("db down"))

        sources, storage = await service.check_stock("user_1")

        assert sources.allowed and storage.allowed
        assert "failing open" in storage.reason.lower()

    async def test_storage_usage_is_the_sum_of_every_source(self, monkeypatch):
        service = UsageService(AsyncMock())
        service.count_stock = AsyncMock(return_value=(3, 640_000))

        assert await service.get_usage("user_1", FEATURE_STORAGE) == 640_000


class TestUsageSummary:
    async def test_the_billing_page_gets_a_storage_meter_in_bytes(self, monkeypatch):
        service = _service(monkeypatch, plan="growth", sources=40, stored=512 * MB)
        monkeypatch.setattr(
            "app.core.billing.usage.CreditLedger",
            lambda _db: SimpleNamespace(summary=AsyncMock(return_value=SimpleNamespace(
                consumed=10, balance=90, unlimited=False, period="2026-10", to_dict=lambda: {},
            ))),
        )

        usage = (await service.get_usage_summary("user_1"))["usage"]

        assert usage["documents"]["used"] == 40
        assert (usage["storage"]["used"], usage["storage"]["limit"]) == (512 * MB, 2_048 * MB)
        assert usage["storage"]["percent_used"] == 25.0
        service.count_stock.assert_awaited_once()

    async def test_unmetered_accounts_still_see_what_they_store(self, monkeypatch):
        _billing(monkeypatch, enabled=False)
        service = UsageService(AsyncMock())
        service.count_stock = AsyncMock(return_value=(5, 321_000))

        storage = (await service.get_usage_summary("user_1"))["usage"]["storage"]

        assert (storage["used"], storage["unlimited"]) == (321_000, True)

    def test_the_static_unmetered_summary_has_the_block_too(self):
        assert unmetered_usage_summary("user_1")["usage"]["storage"]["unlimited"] is True


class TestIntakeRefusal:
    async def test_a_full_source_count_keeps_its_existing_message(self, monkeypatch):
        _intake_uses(monkeypatch, _service(monkeypatch, sources=10, stored=0))

        with pytest.raises(HTTPException) as refused:
            await _enforce_stock_quotas(AsyncMock(), "user_1")

        assert refused.value.status_code == 402
        assert refused.value.detail.startswith("Knowledge source limit reached (10/10)")

    async def test_full_storage_refuses_a_new_source(self, monkeypatch):
        _intake_uses(monkeypatch, _service(monkeypatch, sources=3, stored=50 * MB))

        with pytest.raises(HTTPException) as refused:
            await _enforce_stock_quotas(AsyncMock(), "user_1")

        assert refused.value.status_code == 402
        assert "Knowledge storage is full (50 MB of 50 MB)" in refused.value.detail

    async def test_text_that_does_not_fit_is_refused_with_its_size(self, monkeypatch):
        _intake_uses(monkeypatch, _service(monkeypatch, stored=50 * MB - 100_000))

        with pytest.raises(HTTPException) as refused:
            await _enforce_stock_quotas(AsyncMock(), "user_1", adding_bytes=200_000)

        assert "This is 196 KB, and the account has 98 KB of its 50 MB" in refused.value.detail

    async def test_room_under_both_limits_returns_the_storage_decision(self, monkeypatch):
        _intake_uses(monkeypatch, _service(monkeypatch, sources=9, stored=10 * MB))

        storage = await _enforce_stock_quotas(AsyncMock(), "user_1", adding_bytes=MB)

        assert storage.used == 10 * MB

    def test_a_file_is_measured_against_what_is_left(self):
        storage = SimpleNamespace(used=45 * MB, limit=50 * MB)

        refuse_if_it_does_not_fit(storage, 5 * MB, what="handbook.pdf")
        with pytest.raises(HTTPException) as refused:
            refuse_if_it_does_not_fit(storage, 5 * MB + 1, what="handbook.pdf")

        assert refused.value.detail.startswith("handbook.pdf is 5 MB, and the account has 5 MB of its 50 MB")

    def test_unlimited_storage_takes_any_file(self):
        refuse_if_it_does_not_fit(SimpleNamespace(used=10**12, limit=UNLIMITED), 10**9)


class TestRoomForAReadSource:
    async def test_a_source_that_fits_is_allowed(self, monkeypatch):
        _intake_uses(monkeypatch, _service(monkeypatch, stored=40 * MB))

        assert await storage_room_refusal(AsyncMock(), "user_1", adding=10 * MB) is None

    async def test_one_byte_over_is_refused_with_what_is_left(self, monkeypatch):
        _intake_uses(monkeypatch, _service(monkeypatch, stored=40 * MB))

        reason = await storage_room_refusal(AsyncMock(), "user_1", adding=10 * MB + 1)

        assert reason is not None
        assert "has 10 MB of its 50 MB left" in reason
        assert "no credits were charged" in reason

    async def test_a_reindex_only_counts_the_difference(self, monkeypatch):
        _intake_uses(monkeypatch, _service(monkeypatch, stored=50 * MB))

        assert await storage_room_refusal(AsyncMock(), "user_1", adding=3 * MB, replacing=3 * MB) is None
        assert await storage_room_refusal(AsyncMock(), "user_1", adding=3 * MB + 1, replacing=3 * MB) is not None

    async def test_an_account_already_over_its_limit_reports_none_left(self, monkeypatch):
        _intake_uses(monkeypatch, _service(monkeypatch, stored=60 * MB))

        reason = await storage_room_refusal(AsyncMock(), "user_1", adding=1)

        assert "has 0 KB of its 50 MB left" in reason

    async def test_unlimited_plans_are_never_refused(self, monkeypatch):
        _intake_uses(monkeypatch, _service(monkeypatch, plan="internal", stored=10**12))

        assert await storage_room_refusal(AsyncMock(), "user_1", adding=10**9) is None
