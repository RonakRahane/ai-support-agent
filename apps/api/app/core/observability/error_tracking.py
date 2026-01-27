"""Errors go to Sentry without any customer data."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# Request parts that can carry a customer's message, contact details, tokens or cookies.
_DROPPED_REQUEST_FIELDS = ("data", "cookies", "query_string", "env")
_KEPT_HEADERS = frozenset({"user-agent", "content-type", "x-request-id"})


def scrub(event: dict[str, Any], _hint: dict[str, Any] | None = None) -> dict[str, Any]:
    """Strips everything that could carry customer data before an event leaves the process."""
    request = event.get("request")
    if isinstance(request, dict):
        for field in _DROPPED_REQUEST_FIELDS:
            request.pop(field, None)
        headers = request.get("headers")
        if isinstance(headers, dict):
            request["headers"] = {k: v for k, v in headers.items() if k.lower() in _KEPT_HEADERS}
    event.pop("user", None)
    breadcrumbs = event.get("breadcrumbs")
    crumbs = breadcrumbs.get("values") if isinstance(breadcrumbs, dict) else breadcrumbs
    for crumb in crumbs or []:
        if isinstance(crumb, dict):
            crumb.pop("data", None)  # outgoing request URLs can hold an email or an order number
    return event


def init_error_tracking(component: str) -> bool:
    from app.config import get_settings

    dsn = getattr(get_settings(), "SENTRY_DSN", "")
    if not dsn:
        return False

    import sentry_sdk
    from sentry_sdk.integrations.logging import LoggingIntegration

    try:
        sentry_sdk.init(
            dsn=dsn,
            environment=get_settings().APP_ENV,
            send_default_pii=False,
            include_local_variables=False,
            max_request_body_size="never",
            traces_sample_rate=0.0,
            integrations=[LoggingIntegration(level=logging.WARNING, event_level=logging.ERROR)],
            before_send=scrub,
            before_send_transaction=scrub,
        )
    except Exception as exc:  # noqa: BLE001 - monitoring must never stop the app from starting
        logger.error("Error tracking is off: SENTRY_DSN was refused (%s).", type(exc).__name__)
        return False
    sentry_sdk.set_tag("component", component)
    logger.info("Error tracking is on for the %s.", component)
    return True
