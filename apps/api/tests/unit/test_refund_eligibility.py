from datetime import datetime, timezone

from app.core.inbox.refund_eligibility import (
    RefundPolicy,
    evaluate_refund_eligibility,
    is_refund_request,
    refund_policy_from_config,
    summarize_conversation_for_handoff,
)
from app.integrations.shopify.schemas import ShopifyFulfillment, ShopifyOrder


def _order(
    *,
    created_at: str | None = "2026-11-01T10:00:00Z",
    delivered_at: str | None = "2026-11-05T14:00:00Z",
    cancelled_at: str | None = None,
    financial_status: str = "PAID",
) -> ShopifyOrder:
    fulfillments = []
    if delivered_at is not None:
        fulfillments.append(ShopifyFulfillment(delivered_at=delivered_at))
    return ShopifyOrder(
        id="gid://shopify/Order/1001",
        name="#1001",
        created_at=created_at,
        financial_status=financial_status,
        fulfillments=fulfillments,
        cancelled_at=cancelled_at,
    )


def test_eligible_within_delivery_window():
    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    result = evaluate_refund_eligibility(
        _order(delivered_at="2026-11-05T14:00:00Z"),
        RefundPolicy(window_days=30, anchor="delivery_date"),
        request_at=now,
    )
    assert result.tag == "eligible"
    assert result.days_elapsed == 15
    assert result.anchor_used == "delivery_date"
    assert result.order_name == "#1001"


def test_eligible_exact_boundary_day():
    now = datetime(2026, 12, 5, 23, 59, tzinfo=timezone.utc)
    result = evaluate_refund_eligibility(
        _order(delivered_at="2026-11-05T00:00:00Z"),
        RefundPolicy(window_days=30, anchor="delivery_date"),
        request_at=now,
    )
    assert result.tag == "eligible"
    assert result.days_elapsed == 30


def test_not_eligible_past_delivery_window():
    now = datetime(2026, 12, 6, 0, 1, tzinfo=timezone.utc)
    result = evaluate_refund_eligibility(
        _order(delivered_at="2026-11-05T14:00:00Z"),
        RefundPolicy(window_days=30, anchor="delivery_date"),
        request_at=now,
    )
    assert result.tag == "not_eligible"
    assert result.days_elapsed == 31


def test_order_date_anchor():
    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    result = evaluate_refund_eligibility(
        _order(created_at="2026-11-01T10:00:00Z", delivered_at=None),
        RefundPolicy(window_days=14, anchor="order_date"),
        request_at=now,
    )
    assert result.tag == "not_eligible"
    assert result.anchor_used == "order_date"
    assert result.days_elapsed == 19


def test_missing_delivery_date_requires_review():
    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    result = evaluate_refund_eligibility(
        _order(delivered_at=None),
        RefundPolicy(window_days=30, anchor="delivery_date"),
        request_at=now,
    )
    assert result.tag == "needs_review"
    assert result.days_elapsed is None


def test_unconfigured_window_requires_review():
    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    result = evaluate_refund_eligibility(
        _order(),
        RefundPolicy(window_days=None, anchor="delivery_date"),
        request_at=now,
    )
    assert result.tag == "needs_review"


def test_already_refunded_or_cancelled_is_not_eligible():
    now = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    refunded = evaluate_refund_eligibility(
        _order(financial_status="REFUNDED"),
        RefundPolicy(window_days=30, anchor="delivery_date"),
        request_at=now,
    )
    cancelled = evaluate_refund_eligibility(
        _order(cancelled_at="2026-11-02T00:00:00Z"),
        RefundPolicy(window_days=30, anchor="delivery_date"),
        request_at=now,
    )
    assert refunded.tag == "not_eligible"
    assert cancelled.tag == "not_eligible"


def test_multiple_fulfillments_uses_latest_delivery_date():
    order = ShopifyOrder(
        id="gid://shopify/Order/2002",
        name="#2002",
        created_at="2026-10-01T10:00:00Z",
        financial_status="PAID",
        fulfillments=[
            ShopifyFulfillment(delivered_at="2026-10-05T10:00:00Z"),
            ShopifyFulfillment(delivered_at="2026-11-10T10:00:00Z"),
        ],
    )
    now = datetime(2026, 11, 25, 10, 0, tzinfo=timezone.utc)
    result = evaluate_refund_eligibility(
        order, RefundPolicy(window_days=30, anchor="delivery_date"), request_at=now
    )
    assert result.tag == "eligible"
    assert result.delivery_date == "2026-11-10T10:00:00Z"
    assert result.days_elapsed == 15


def test_policy_from_config_ignores_invalid_values():
    assert refund_policy_from_config(None) == RefundPolicy(window_days=None, anchor="delivery_date")
    assert refund_policy_from_config({"refund_window_days": True}) == RefundPolicy(window_days=None, anchor="delivery_date")
    assert refund_policy_from_config({"refund_window_days": 14, "refund_window_anchor": "order_date"}) == RefundPolicy(
        window_days=14, anchor="order_date"
    )


def test_is_refund_request_and_summary():
    assert is_refund_request(query="I want a refund for order #1001")
    assert is_refund_request(classification={"category": "refund_request"})
    assert not is_refund_request(query="Where is my package?")

    summary = summarize_conversation_for_handoff({
        "query": "Can I get a refund for #1001?",
        "memory": {
            "active_messages": [
                {"role": "user", "content": "Hi, my email is a@b.com"},
                {"role": "assistant", "content": "Thanks, what is your order number?"},
            ]
        },
    })
    assert summary is not None
    assert "Customer: Hi, my email is a@b.com" in summary
    assert "Customer: Can I get a refund for #1001?" in summary


def test_verified_refund_eligibility_ignores_unverified_calls():
    from app.core.agent.handoff_ticket import _verified_refund_eligibility

    unverified = [
        {
            "tool_name": "shopify_get_order",
            "result": {
                "identity_verified": False,
                "refund_eligibility": {"tag": "eligible"},
            },
        }
    ]
    assert _verified_refund_eligibility(unverified) is None

    verified = [
        {
            "tool_name": "shopify_get_order",
            "result": {
                "identity_verified": True,
                "refund_eligibility": {"tag": "not_eligible", "reason": "Past 30 days"},
            },
        }
    ]
    assert _verified_refund_eligibility(verified) == {
        "tag": "not_eligible",
        "reason": "Past 30 days",
    }


def test_ticket_summary_handles_legacy_and_refund_tickets():
    from types import SimpleNamespace
    from app.core.inbox.ticket_summary import _summarise

    legacy = SimpleNamespace(
        ticket_id="T-1",
        conversation_id="conv-1",
        state="ESCALATED",
        status="pending",
        priority="medium",
        queue="unassigned",
        reason="Need help",
        reason_code="no_result",
        assigned_to=None,
        resolved_by=None,
        created_at=None,
        updated_at=None,
        resolved_at=None,
        first_response_at=None,
        sla_first_response_due_at=None,
        sla_resolution_due_at=None,
        sentiment_current=None,
        sentiment_trend=None,
        sentiment_confidence=None,
        sentiment_updated_at=None,
        sentiment_override=None,
        sentiment_override_by=None,
        context={"query": "Help"},
    )
    out_legacy = _summarise(legacy, "agent-1")
    assert out_legacy["refund_tag"] is None
    assert out_legacy["refund_eligibility"] is None

    legacy.context = {
        "query": "I want a refund",
        "refund_eligibility": {"tag": "eligible", "reason": "5 days since delivery"},
    }
    out_refund = _summarise(legacy, "agent-1")
    assert out_refund["refund_tag"] == "eligible"
    assert out_refund["refund_eligibility"]["reason"] == "5 days since delivery"


def test_ensure_ticket_enriches_precreated_escalation():
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock
    from app.core.agent.handoff_ticket import ensure_ticket

    existing_row = SimpleNamespace(reason_code=None, context={"query": "Refund #1005"})
    scalars = MagicMock()
    scalars.scalar_one_or_none.return_value = existing_row
    db = AsyncMock()
    db.execute.return_value = scalars

    state = {
        "conversation_id": "conv-1",
        "user_id": "user-1",
        "agent_id": "agent-1",
        "query": "yes the order number is #1005",
        "escalation": {
            "ticket_id": "ESC-123456",
            "reason": "Customer requested a refund for order #1005.",
            "reason_code": "agent_requested",
        },
        "tool_calls": [
            {
                "tool_name": "shopify_get_order",
                "result": {
                    "identity_verified": True,
                    "refund_eligibility": {"tag": "eligible", "reason": "0 day(s) since order date"},
                },
            }
        ],
        "memory": {"active_messages": [{"role": "user", "content": "I want a refund"}]},
    }

    res = asyncio.run(ensure_ticket(db, state))
    assert res["ticket_id"] == "ESC-123456"
    assert existing_row.reason_code == "agent_requested"
    assert existing_row.context["refund_eligibility"]["tag"] == "eligible"
    assert "Customer: I want a refund" in existing_row.context["conversation_summary"]


def test_ensure_ticket_detects_multiturn_refund_from_history():
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock
    from app.core.agent.handoff_ticket import ensure_ticket

    existing_row = SimpleNamespace(reason_code=None, context={"query": "yes #1005"})
    scalars = MagicMock()
    scalars.scalar_one_or_none.return_value = existing_row
    db = AsyncMock()
    db.execute.return_value = scalars

    state = {
        "conversation_id": "conv-2",
        "user_id": "user-1",
        "agent_id": "agent-1",
        "query": "yes the order number is #1005 and the email address is a@b.com",
        "answer": "I found your order #1005, you're eligible for a refund.",
        "escalation": {
            "ticket_id": "ESC-6BDEFB",
            "reason": "The answer told the customer a person would follow up; this ticket is that follow-up.",
            "reason_code": "agent_requested",
        },
        "tool_calls": [
            {
                "tool_name": "shopify_get_order",
                "result": {
                    "identity_verified": True,
                    "refund_eligibility": {"tag": "eligible", "reason": "0 day(s) since order date"},
                },
            }
        ],
        "memory": {
            "active_messages": [
                {"role": "user", "content": "hey i want to have a refund for my order"},
            ]
        },
    }

    asyncio.run(ensure_ticket(db, state))
    assert existing_row.context["refund_eligibility"]["tag"] == "eligible"
    assert "hey i want to have a refund" in existing_row.context["conversation_summary"]
