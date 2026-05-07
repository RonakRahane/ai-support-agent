"""Statuses are decided here on the server; the dashboard and the Prometheus exporter only render them."""

from __future__ import annotations

OK = "ok"
WARNING = "warning"
CRITICAL = "critical"
UNKNOWN = "unknown"
# Context numbers with no threshold of their own: no alert series is published for them.
INFORMATIONAL = "informational"

# Where a reading comes from, so one process's memory is never mistaken for the whole platform.
WINDOW = "window"  # the database over the chosen window: every API process and the worker
PLATFORM = "platform"  # the database or Redis right now, not windowed
PROCESS = "process"  # the memory of the API process that answered this request

_JUDGED = {OK: 0, WARNING: 1, CRITICAL: 2}


def signal(
    name: str,
    value,
    *,
    unit: str,
    meaning: str,
    alert_when: str,
    breached: bool | None | str,
    severity: str = WARNING,
    scope: str = WINDOW,
    runbook: str | None = None,
    labels: dict[str, str] | None = None,
    kind: str = "gauge",
) -> dict:
    """`breached` None means the threshold could not be judged (too little data); INFORMATIONAL has none."""
    if breached == INFORMATIONAL:
        status = INFORMATIONAL
    elif breached is None:
        status = UNKNOWN
    elif breached:
        status = severity
    else:
        status = OK

    return {
        "name": name,
        "labels": labels or {},
        "value": value,
        "unit": unit,
        "meaning": meaning,
        "alert_when": alert_when,
        "status": status,
        "scope": scope,
        "runbook": runbook,
        "kind": kind,
    }


def overall_status(statuses) -> str:
    """The worst status among the signals that could be judged; unknown only when none could."""
    judged = [s for s in statuses if s in _JUDGED]
    return max(judged, key=_JUDGED.__getitem__) if judged else UNKNOWN


def share(numerator, denominator) -> float | None:
    """Unrounded percent for threshold comparisons; None when there is nothing to divide by."""
    return (numerator or 0) / denominator * 100 if denominator else None


def shown(value: float | None) -> float | None:
    return round(value, 1) if value is not None else None
