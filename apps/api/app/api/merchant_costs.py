"""Merchants see credits, never the platform's model spend; price_usd and price_usd_month are what they pay, so they stay."""

from __future__ import annotations

from typing import Any


def is_cost_key(key: str) -> bool:
    return key.startswith("cost_per_") or ("cost" in key and key.endswith("_usd"))


def without_costs(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: without_costs(item) for key, item in value.items() if not is_cost_key(key)}
    if isinstance(value, list):
        return [without_costs(item) for item in value]
    return value
