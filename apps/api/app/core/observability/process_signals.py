"""These signals cover this process only; another process behind the load balancer can show different figures."""

from __future__ import annotations

import logging

from app.config import get_settings
from app.core.observability.probes import PROBE_TIMEOUT_SECONDS
from app.core.observability.signals import CRITICAL, INFORMATIONAL, PROCESS, WARNING, signal

logger = logging.getLogger(__name__)

_POOL_ALERT_SATURATION = 0.80
_DB_PROBE_ALERT_MS = 1000
_REDIS_PROBE_ALERT_MS = 500
_CACHE_HIT_RATE_ALERT = 0.20
_CACHE_MIN_LOOKUPS = 100
_FAIL_OPEN_RECENT_SECONDS = 900
_BREAKER_LEVEL = {"closed": 0, "half_open": 1, "open": 2}


def dependency_signals(db_up: bool, db_ms: float | None, redis_up: bool, redis_ms: float | None) -> list[dict]:
    out = [
        signal(
            "database_up", 1 if db_up else 0, unit="boolean", scope=PROCESS,
            meaning=f"A SELECT 1 on this request's connection answered within {PROBE_TIMEOUT_SECONDS:g} s. "
                    "A full outage usually fails the request before it runs: /health answers 503 then.",
            alert_when="0: the database stopped answering during this request.",
            breached=not db_up, severity=CRITICAL, runbook="db-failover",
        )
    ]
    if db_ms is not None:
        out.append(signal(
            "database_probe_ms", db_ms, unit="milliseconds", scope=PROCESS,
            meaning="Round trip of that SELECT 1 on an open connection.",
            alert_when=f"> {_DB_PROBE_ALERT_MS} ms: every database read is slow.",
            breached=db_ms > _DB_PROBE_ALERT_MS, runbook="db-failover",
        ))
    out.append(signal(
        "redis_up", 1 if redis_up else 0, unit="boolean", scope=PROCESS,
        meaning=f"Redis answered PING within {PROBE_TIMEOUT_SECONDS:g} s.",
        alert_when="0: caching, rate limiting and the background job queue cannot reach Redis.",
        breached=not redis_up, runbook="cache-stampede",
    ))
    if redis_ms is not None:
        out.append(signal(
            "redis_probe_ms", redis_ms, unit="milliseconds", scope=PROCESS,
            meaning="Round trip of that PING.",
            alert_when=f"> {_REDIS_PROBE_ALERT_MS} ms: a cache slower than the work it saves.",
            breached=redis_ms > _REDIS_PROBE_ALERT_MS, runbook="cache-stampede",
        ))
    return out


def pool_signals(pool: dict | None) -> list[dict]:
    if pool is None:
        return []
    return [
        signal(
            "db_pool_saturation", pool["saturation"], unit="ratio", scope=PROCESS,
            meaning=f"{pool['in_use']} of {pool['capacity']} connections checked out in this process "
                    f"(pool {pool['size']} + overflow {pool['max_overflow']}).",
            alert_when=f"> {_POOL_ALERT_SATURATION:.0%}: requests start waiting for a connection.",
            breached=pool["saturation"] > _POOL_ALERT_SATURATION, runbook="pool-exhaustion",
        ),
        signal(
            "db_pool_in_use", pool["in_use"], unit="connections", scope=PROCESS,
            meaning="Connections checked out of this process's pool right now.",
            alert_when="Read with the pool saturation, which carries the alert.",
            breached=INFORMATIONAL,
        ),
    ]


def load_signals() -> list[dict]:
    from app.core.resilience import load_shed

    limit = get_settings().LOAD_SHED_LOOP_LAG_SECONDS
    return [
        signal(
            "event_loop_lag_seconds", round(load_shed.current_lag(), 4), unit="seconds", scope=PROCESS,
            meaning="How late this process's event loop wakes from a 100 ms sleep (moving average).",
            alert_when=f"Above {limit:g} s this process refuses new customer turns. Add capacity.",
            breached=load_shed.overloaded(), runbook="pool-exhaustion",
        ),
        signal(
            "load_shed_share", round(load_shed.shed_share(), 3), unit="ratio", scope=PROCESS,
            meaning="Share of new customer turns this process is refusing right now (loop lag or a nearly full database pool).",
            alert_when="Above 0 for minutes: the process is past its CPU or database-connection budget.",
            breached=INFORMATIONAL,
        ),
        signal(
            "load_shed_total", load_shed.shed_total(), unit="requests", kind="counter", scope=PROCESS,
            meaning="Customer turns this process refused with 503 since it started.",
            alert_when="Any steady rise: visitors are being asked to wait.",
            breached=INFORMATIONAL,
        ),
    ]


def breaker_states() -> list[dict]:
    from app.core.resilience.circuit_breaker import breaker_detail

    try:
        return breaker_detail()
    except Exception:
        logger.exception("Could not read circuit breaker states.")
        return []


def breaker_signals() -> list[dict]:
    from app.core.resilience.circuit_breaker import service_of

    groups: dict[str, list[dict]] = {}
    for state in breaker_states():
        groups.setdefault(service_of(state.get("name", "unknown")), []).append(state)

    out = []
    for service in sorted(groups):
        members = groups[service]
        per_shop = any(":" in str(m.get("name", "")) for m in members)
        blocking = [m for m in members if m.get("state") == "open" and not m.get("retry_due")]
        retry_due = [m for m in members if m.get("state") == "open" and m.get("retry_due")]
        level = max(_BREAKER_LEVEL.get(m.get("state"), 0) for m in members)
        # Per-shop breakers are one merchant's store each: only all of them open says the provider is down.
        down = len(blocking) == len(members) if per_shop else bool(blocking)
        trial = not down and (len(blocking) + len(retry_due) == len(members) if per_shop else bool(retry_due))
        open_count = len(blocking) + len(retry_due)
        if per_shop:
            scope_text = f"{open_count} of {len(members)} '{service}' breakers open in this process."
        elif retry_due:
            scope_text = f"Breaker '{service}' is open; its cool-down is over, so the next call is a trial."
        else:
            scope_text = f"Breaker '{service}' is {members[0].get('state')} in this process."
        out.append(signal(
            "circuit_state", level, unit="0=closed 1=half_open 2=open", scope=PROCESS,
            labels={"circuit": service},
            meaning=scope_text,
            alert_when="Open on a shared provider: calls are refused without being tried. Per-merchant "
                       "breakers alert only when every one is open.",
            breached=down or trial, severity=CRITICAL if down else WARNING, runbook="provider-outage",
        ))
        worst = max(members, key=lambda m: m.get("consecutive_failures", 0))
        failures = worst.get("consecutive_failures", 0)
        threshold = worst.get("failure_threshold", 0) or 0
        out.append(signal(
            "circuit_consecutive_failures", failures, unit="failures", scope=PROCESS,
            labels={"circuit": service},
            meaning=f"Most consecutive failures on one '{service}' breaker in this process (opens at {threshold}).",
            alert_when="One failure from opening, on a shared provider.",
            breached=(not per_shop) and bool(threshold) and failures >= threshold - 1,
            runbook="provider-outage",
        ))
    return out


def retrieval_signals() -> list[dict]:
    from app.rag.embeddings import _DEGRADED_FOR_SECONDS, embedding_health

    try:
        health = embedding_health()
    except Exception:
        logger.exception("Could not read retrieval provider health.")
        return []
    minutes = round(_DEGRADED_FOR_SECONDS / 60)
    degraded = health.get("status") != "ok"
    failing = " and ".join(health.get("failing") or []) or "a call"
    return [signal(
        "retrieval_provider_degraded", int(degraded), unit="0=ok 1=degraded", scope=PROCESS,
        meaning=(f"Cohere {failing} failed on this process in the last {minutes} minutes: {health.get('reason')}."
                 if degraded else
                 f"No Cohere embedding or rerank call failed on this process in the last {minutes} minutes. "
                 "Cohere is not probed; this reflects real calls."),
        alert_when="1: knowledge searches fail or return nothing, so answers fall back to keyword search "
                   "or escalate.",
        breached=degraded, severity=CRITICAL, runbook="provider-outage",
    )]


def cache_signals() -> list[dict]:
    from app.core.cache.layer import stats as cache_stats

    try:
        stats = cache_stats()
    except Exception:
        logger.exception("Could not read cache stats.")
        return []
    lookups = stats.get("hits", 0) + stats.get("misses", 0)
    return [
        signal(
            "cache_hit_rate", stats.get("hit_rate", 0.0) if lookups else None, unit="ratio", scope=PROCESS,
            meaning=f"{stats.get('hits', 0)} hits over {lookups} lookups on this process since it started.",
            alert_when=f"< {_CACHE_HIT_RATE_ALERT:.0%} after {_CACHE_MIN_LOOKUPS} lookups.",
            breached=(stats.get("hit_rate", 0.0) < _CACHE_HIT_RATE_ALERT if lookups >= _CACHE_MIN_LOOKUPS else None),
            runbook="cache-stampede",
        ),
        signal(
            "cache_errors_total", stats.get("errors", 0), unit="errors", kind="counter", scope=PROCESS,
            meaning="Redis cache calls that failed on this process since it started; a lookup makes up to "
                    "three. The cache fails open, so requests still succeed.",
            alert_when="Any rise: Redis is degrading without failing a request.",
            breached=INFORMATIONAL, runbook="cache-stampede",
        ),
    ]


def rate_limit_signals() -> list[dict]:
    from app.core.security.rate_limit import seconds_since_fail_open, stats as rate_limit_stats

    try:
        stats = rate_limit_stats()
        ago = seconds_since_fail_open()
    except Exception:
        logger.exception("Could not read rate limiter stats.")
        return []
    failing_open = ago is not None and ago <= _FAIL_OPEN_RECENT_SECONDS
    return [
        signal(
            "rate_limiter_failing_open", int(failing_open), unit="0=ok 1=degraded", scope=PROCESS,
            meaning=(f"This process let a request through unmetered {round(ago)} s ago: Redis could not be reached."
                     if failing_open else
                     f"No request went unmetered on this process in the last {_FAIL_OPEN_RECENT_SECONDS // 60} minutes."),
            alert_when="1: rate limits are off for requests this process serves.",
            breached=failing_open, severity=CRITICAL, runbook="rate-limiter-down",
        ),
        signal(
            "rate_limit_rejections_total", stats.get("limited", 0), unit="requests", kind="counter", scope=PROCESS,
            meaning="Requests this process refused with 429 since it started.",
            alert_when="A steady rise: abuse, or an integration retrying in a loop.",
            breached=INFORMATIONAL, runbook="rate-limit-abuse",
        ),
        signal(
            "rate_limit_unmetered_total", stats.get("degraded", 0), unit="requests", kind="counter", scope=PROCESS,
            meaning="Requests this process served unmetered since it started, because Redis was unreachable.",
            alert_when="See the failing-open signal, which carries the alert.",
            breached=INFORMATIONAL, runbook="rate-limiter-down",
        ),
    ]
