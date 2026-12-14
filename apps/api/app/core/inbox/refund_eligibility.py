"""Deterministic refund-eligibility evaluation for verified Shopify orders."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from app.core.time import utc_now

RefundTag = Literal["eligible", "not_eligible", "needs_review"]
RefundAnchor = Literal["delivery_date", "order_date"]

VALID_REFUND_TAGS: tuple[str, ...] = ("eligible", "not_eligible", "needs_review")
VALID_REFUND_ANCHORS: tuple[str, ...] = ("delivery_date", "order_date")

_REFUND_INTENT_RE = re.compile(
    r"\b(?:refunds?|refunded|refunding|money\s+back|return(?:s|ed|ing)?(?:\s+(?:my|the|this)\s+(?:order|item|product))?)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RefundPolicy:
    window_days: int | None = None
    anchor: RefundAnchor = "delivery_date"


@dataclass(frozen=True)
class RefundEligibility:
    tag: RefundTag
    anchor_used: RefundAnchor | None
    order_id: str | None
    order_name: str | None
    order_date: str | None
    delivery_date: str | None
    request_date: str
    days_elapsed: int | None
    window_days: int | None
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def refund_policy_from_config(config: dict[str, Any] | None) -> RefundPolicy:
    if not isinstance(config, dict):
        return RefundPolicy()
    raw_days = config.get("refund_window_days")
    window_days: int | None = None
    if isinstance(raw_days, int) and not isinstance(raw_days, bool) and raw_days >= 0:
        window_days = raw_days
    raw_anchor = config.get("refund_window_anchor")
    anchor: RefundAnchor = raw_anchor if raw_anchor in VALID_REFUND_ANCHORS else "delivery_date"
    return RefundPolicy(window_days=window_days, anchor=anchor)


def _parse_iso(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _latest_delivery_iso(order: Any) -> str | None:
    """Extracts the latest delivered_at timestamp from a ShopifyOrder or support summary dict."""
    if isinstance(order, dict):
        tracking = order.get("tracking")
        if isinstance(tracking, dict) and tracking.get("delivered_at"):
            return str(tracking["delivered_at"])
        fulfillments = order.get("fulfillments")
        if isinstance(fulfillments, list):
            candidates = [
                (_parse_iso(f.get("delivered_at")), f.get("delivered_at"))
                for f in fulfillments
                if isinstance(f, dict) and f.get("delivered_at")
            ]
            valid = [(dt, raw) for dt, raw in candidates if dt is not None]
            if valid:
                return str(max(valid, key=lambda item: item[0])[1])
        return None

    fulfillments = getattr(order, "fulfillments", None) or []
    candidates = [
        (_parse_iso(f.delivered_at), f.delivered_at)
        for f in fulfillments
        if getattr(f, "delivered_at", None)
    ]
    valid = [(dt, raw) for dt, raw in candidates if dt is not None]
    if not valid:
        return None
    return str(max(valid, key=lambda item: item[0])[1])


def _order_fields(order: Any) -> dict[str, Any]:
    if isinstance(order, dict):
        return {
            "order_id": order.get("id") or None,
            "order_name": order.get("order_number") or order.get("name") or None,
            "created_at": order.get("created_at") or None,
            "delivered_at": _latest_delivery_iso(order),
            "cancelled": bool(order.get("cancelled") or order.get("cancelled_at")),
            "financial_status": (order.get("payment_status") or order.get("financial_status") or "").upper(),
        }
    return {
        "order_id": getattr(order, "id", None) or None,
        "order_name": getattr(order, "name", None) or None,
        "created_at": getattr(order, "created_at", None) or None,
        "delivered_at": _latest_delivery_iso(order),
        "cancelled": bool(getattr(order, "cancelled_at", None)),
        "financial_status": (getattr(order, "financial_status", None) or "").upper(),
    }


def evaluate_refund_eligibility(
    order: Any,
    policy: RefundPolicy,
    *,
    request_at: datetime | None = None,
) -> RefundEligibility:
    """Deterministically evaluates refund eligibility from verified order dates and agent policy."""
    now = (request_at or utc_now())
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)
    request_iso = now.isoformat()

    fields = _order_fields(order)
    order_id = fields["order_id"]
    order_name = fields["order_name"]
    order_date = fields["created_at"]
    delivery_date = fields["delivered_at"]

    if fields["cancelled"]:
        return RefundEligibility(
            tag="not_eligible",
            anchor_used=None,
            order_id=order_id,
            order_name=order_name,
            order_date=order_date,
            delivery_date=delivery_date,
            request_date=request_iso,
            days_elapsed=None,
            window_days=policy.window_days,
            reason="Order is already cancelled.",
        )

    if fields["financial_status"] == "REFUNDED":
        return RefundEligibility(
            tag="not_eligible",
            anchor_used=None,
            order_id=order_id,
            order_name=order_name,
            order_date=order_date,
            delivery_date=delivery_date,
            request_date=request_iso,
            days_elapsed=None,
            window_days=policy.window_days,
            reason="Order has already been refunded.",
        )

    if policy.window_days is None:
        return RefundEligibility(
            tag="needs_review",
            anchor_used=None,
            order_id=order_id,
            order_name=order_name,
            order_date=order_date,
            delivery_date=delivery_date,
            request_date=request_iso,
            days_elapsed=None,
            window_days=None,
            reason="No refund window is configured for this agent; human review required.",
        )

    anchor = policy.anchor
    anchor_raw = delivery_date if anchor == "delivery_date" else order_date
    anchor_label = "delivery date" if anchor == "delivery_date" else "order date"

    if not anchor_raw:
        return RefundEligibility(
            tag="needs_review",
            anchor_used=anchor,
            order_id=order_id,
            order_name=order_name,
            order_date=order_date,
            delivery_date=delivery_date,
            request_date=request_iso,
            days_elapsed=None,
            window_days=policy.window_days,
            reason=f"Missing {anchor_label} on the order; human review required.",
        )

    anchor_dt = _parse_iso(anchor_raw)
    if anchor_dt is None:
        return RefundEligibility(
            tag="needs_review",
            anchor_used=anchor,
            order_id=order_id,
            order_name=order_name,
            order_date=order_date,
            delivery_date=delivery_date,
            request_date=request_iso,
            days_elapsed=None,
            window_days=policy.window_days,
            reason=f"Unparseable {anchor_label} ({anchor_raw}); human review required.",
        )

    days_elapsed = (now.date() - anchor_dt.date()).days
    if days_elapsed < 0:
        return RefundEligibility(
            tag="needs_review",
            anchor_used=anchor,
            order_id=order_id,
            order_name=order_name,
            order_date=order_date,
            delivery_date=delivery_date,
            request_date=request_iso,
            days_elapsed=days_elapsed,
            window_days=policy.window_days,
            reason=f"Recorded {anchor_label} is in the future; human review required.",
        )

    if days_elapsed <= policy.window_days:
        return RefundEligibility(
            tag="eligible",
            anchor_used=anchor,
            order_id=order_id,
            order_name=order_name,
            order_date=order_date,
            delivery_date=delivery_date,
            request_date=request_iso,
            days_elapsed=days_elapsed,
            window_days=policy.window_days,
            reason=f"{days_elapsed} day(s) since {anchor_label} (within {policy.window_days}-day window).",
        )

    return RefundEligibility(
        tag="not_eligible",
        anchor_used=anchor,
        order_id=order_id,
        order_name=order_name,
        order_date=order_date,
        delivery_date=delivery_date,
        request_date=request_iso,
        days_elapsed=days_elapsed,
        window_days=policy.window_days,
        reason=f"{days_elapsed} day(s) since {anchor_label} (exceeds {policy.window_days}-day window).",
    )


def is_refund_request(
    query: str = "",
    reason: str = "",
    classification: dict[str, Any] | None = None,
    reason_code: str | None = None,
) -> bool:
    if isinstance(classification, dict) and classification.get("category") == "refund_request":
        return True
    if reason_code and "refund" in reason_code.lower():
        return True
    return bool(_REFUND_INTENT_RE.search(query or "") or _REFUND_INTENT_RE.search(reason or ""))


def summarize_conversation_for_handoff(
    state: dict[str, Any],
    *,
    max_turns: int = 8,
    max_chars: int = 1200,
) -> str | None:
    """Builds a concise plain-text transcript summary for human inbox review."""
    memory = state.get("memory") or {}
    messages = memory.get("active_messages") if isinstance(memory, dict) else None
    lines: list[str] = []

    if isinstance(messages, list):
        for msg in messages[-max_turns:]:
            if not isinstance(msg, dict):
                continue
            role = str(msg.get("role") or "user").strip().lower()
            content = " ".join(str(msg.get("content") or "").split())
            if not content:
                continue
            speaker = "Customer" if role == "user" else "Assistant"
            lines.append(f"{speaker}: {content[:240]}")

    latest_query = " ".join(str(state.get("query") or "").split())
    if latest_query and (not lines or latest_query not in lines[-1]):
        lines.append(f"Customer: {latest_query[:240]}")

    if not lines:
        return None

    joined = "\n".join(lines)
    if len(joined) > max_chars:
        return joined[: max_chars - 3].rstrip() + "..."
    return joined

