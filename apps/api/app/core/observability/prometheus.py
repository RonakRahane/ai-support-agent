"""Process-scoped series carry a process label, so two API processes never look like one counter resetting."""

from __future__ import annotations

from app.core.observability.signals import INFORMATIONAL, OK, PROCESS, UNKNOWN, WARNING, CRITICAL

PROMETHEUS_CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8"

_PREFIX = "ops_"

_HELP = {
    "database_up": "1 when a bounded SELECT 1 from this process answered.",
    "database_probe_ms": "Round-trip milliseconds of a SELECT 1 from this process.",
    "redis_up": "1 when Redis answered PING from this process.",
    "redis_probe_ms": "Round-trip milliseconds of a Redis PING from this process.",
    "db_pool_saturation": "Checked-out connections as a fraction of this process's pool capacity.",
    "db_pool_in_use": "Connections checked out of this process's pool.",
    "event_loop_lag_seconds": "Moving average of how late this process's event loop wakes from a 100 ms sleep.",
    "load_shed_share": "Share of new customer turns this process is refusing because it is overloaded.",
    "load_shed_total": "Customer turns this process refused with 503 since it started.",
    "circuit_state": "Circuit breaker state in this process: 0 closed, 1 half-open, 2 open.",
    "circuit_consecutive_failures": "Consecutive failures recorded against a breaker in this process.",
    "retrieval_provider_degraded": "1 when a Cohere call failed on this process in the last five minutes.",
    "cache_hit_rate": "Cache hits as a fraction of lookups on this process since it started.",
    "cache_errors_total": "Redis cache calls that failed on this process since it started.",
    "rate_limiter_failing_open": "1 when this process served a request unmetered in the last 15 minutes.",
    "rate_limit_rejections_total": "Requests this process refused with 429 since it started.",
    "rate_limit_unmetered_total": "Requests this process served unmetered since it started.",
    "runs_per_minute": "Agent runs per minute over the window, every account.",
    "latency_p50_ms": "Median milliseconds from a question to its final answer.",
    "latency_p95_ms": "95th-percentile milliseconds from a question to its final answer.",
    "latency_p99_ms": "99th-percentile milliseconds from a question to its final answer.",
    "max_wall_time_ms": "Longest single run in the window, in milliseconds.",
    "seconds_since_last_run": "Seconds since the newest customer run on the platform, not windowed.",
    "verification_pass_rate": "Percent of drafted answers that passed the citation and groundedness checks.",
    "escalation_rate": "Percent of runs that ended escalated.",
    "refusal_rate": "Percent of runs refused by a guardrail, a credit balance or a daily limit.",
    "unmapped_outcome_runs": "Runs whose outcome the runtime does not record.",
    "cost_per_conversation_usd": "Estimated answer-loop model cost divided by distinct conversations.",
    "tool_success_rate": "Percent of calls to one tool that succeeded.",
    "rag_stage_fire_rate": "Percent of eligible runs on which a retrieval stage ran.",
    "rag_stage_productive_rate": "Percent of a stage's runs on which it produced output.",
    "rag_stage_degraded_rate": "Percent of a stage's runs on which it reported itself impaired.",
    "worker_check_in_age_seconds": "Seconds since the newest background worker check-in.",
    "jobs_waiting": "Background jobs due now and not yet picked up.",
    "oldest_waiting_job_seconds": "Seconds the oldest due background job has waited.",
    "jobs_failed_for_good": "Background jobs kept in the failure list after their last try.",
}


def _escape(value: str) -> str:
    return str(value).replace("\\", r"\\").replace('"', r"\"").replace("\n", r"\n")


def _render_labels(labels: dict) -> str:
    if not labels:
        return ""
    inner = ",".join(f'{k}="{_escape(v)}"' for k, v in sorted(labels.items()))
    return "{" + inner + "}"


def _first_line(text_value: str) -> str:
    return " ".join(str(text_value).split())


def render_prometheus(snapshot: dict) -> str:
    """ops_alert_firing is emitted as 0 as well as 1, so a dead exporter differs from a healthy system."""
    lines: list[str] = []
    emitted_help: set[str] = set()
    process = (snapshot.get("process") or {}).get("id")

    def emit(name: str, value, labels: dict, help_text: str, kind: str = "gauge") -> None:
        metric = _PREFIX + name
        if metric not in emitted_help:
            lines.append(f"# HELP {metric} {_first_line(help_text)}")
            lines.append(f"# TYPE {metric} {kind}")
            emitted_help.add(metric)
        lines.append(f"{metric}{_render_labels(labels)} {value}")

    for signal in snapshot.get("signals", []):
        labels = dict(signal["labels"])
        if signal.get("scope") == PROCESS and process:
            labels["process"] = process
        value = signal["value"]
        if isinstance(value, bool):
            value = int(value)
        if isinstance(value, (int, float)):
            emit(signal["name"], value, labels, _HELP.get(signal["name"], signal["meaning"]), signal.get("kind", "gauge"))

        if signal["status"] == INFORMATIONAL:
            continue
        if signal["status"] == UNKNOWN:
            emit(
                "signal_unknown", 1, {**labels, "signal": signal["name"]},
                "1 when a threshold could not be judged: too few samples, or the source is unreachable.",
            )
            continue
        emit(
            "alert_firing", 1 if signal["status"] in (WARNING, CRITICAL) else 0,
            {
                **labels,
                "alert": signal["name"],
                "severity": signal["status"] if signal["status"] != OK else "none",
                "runbook": signal["runbook"] or "none",
            },
            "1 when a health threshold is breached. Alert on max_over_time(ops_alert_firing[5m]) > 0.",
        )

    emit(
        "scrape_duration_seconds", round(snapshot.get("collection_ms", 0) / 1000, 4), {},
        "Seconds spent collecting this snapshot, dependency probes included.",
    )
    return "\n".join(lines) + "\n"
