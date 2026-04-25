from __future__ import annotations

from contextlib import contextmanager

from app.config import get_settings

FREE_REASON = "Self-improvement checks are free."


def checks_charged() -> bool:
    return bool(get_settings().IMPROVEMENT_CHECKS_CHARGED)


@contextmanager
def check_billing():
    if checks_charged():
        yield
        return
    from app.core.billing.metering import unbilled

    with unbilled(FREE_REASON):
        yield
