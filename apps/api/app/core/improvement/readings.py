from __future__ import annotations

# Matches analytics.scope._WHERE: NULL counts as customer traffic, 'dashboard' (Testing tab, fix checks) does not.
_CUSTOMER = "(r.source IS NULL OR r.source <> 'dashboard')"


def rate(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round(numerator / denominator * 100, 1)
