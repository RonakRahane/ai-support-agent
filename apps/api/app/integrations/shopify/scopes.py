from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

TOOL_SCOPES: dict[str, tuple[str, ...]] = {
    "shopify_get_order": ("read_orders",),
    # Also read_orders: the identity gate fetches the order before any customer data is returned.
    "shopify_get_customer": ("read_customers", "read_orders"),
    "shopify_search_products": ("read_products",),
}


@dataclass(frozen=True)
class ScopeGap:
    scope: str
    tools: tuple[str, ...]

    def as_dict(self) -> dict:
        return {"scope": self.scope, "tools": list(self.tools)}


def parse_scopes(granted: str | Iterable[str] | None) -> set[str]:
    if granted is None:
        return set()
    if isinstance(granted, str):
        parts: Iterable[str] = granted.split(",")
    else:
        parts = granted
    return {part.strip() for part in parts if part and part.strip()}


def scope_gaps(
    granted: str | Iterable[str] | None,
    tool_names: Iterable[str] | None = None,
) -> list[ScopeGap]:
    """Missing scopes with the tools they disable; a connection with no recorded scopes reports no gaps."""
    held = parse_scopes(granted)
    if not held:
        return []

    names = list(tool_names) if tool_names is not None else list(TOOL_SCOPES)
    by_scope: dict[str, list[str]] = {}
    for name in sorted(names):
        for scope in TOOL_SCOPES.get(name, ()):
            if scope not in held:
                by_scope.setdefault(scope, []).append(name)

    return [ScopeGap(scope=s, tools=tuple(t)) for s, t in sorted(by_scope.items())]
