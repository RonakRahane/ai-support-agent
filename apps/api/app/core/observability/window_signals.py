"""Rates are compared unrounded and shown to one decimal; a figure with nothing behind it is None, not zero."""

from __future__ import annotations

from app.config import get_settings
from app.core.observability.run_stats import MIN_SAMPLE, TOOL_ROWS
from app.core.observability.signals import CRITICAL, INFORMATIONAL, PLATFORM, UNKNOWN, share, shown, signal

_LATENCY_MAX_ALERT_MS = 300_000
_VERIFICATION_ALERT_RATE = 95.0
_TOOL_SUCCESS_ALERT_RATE = 95.0
_ESCALATION_ALERT_RATE = 40.0
_REFUSAL_ALERT_RATE = 10.0
_COST_PER_CONVERSATION_ALERT_USD = 0.25
_NO_TRAFFIC_ALERT_SECONDS = 1800
_TRAFFIC_BASELINE_RUNS = 20
_STAGE_DEGRADED_ALERT_RATE = 5.0


def traffic_signals(runs: dict, window_minutes: int) -> list[dict]:
    if not runs:
        return []
    total = runs["runs"]
    hard_limit = get_settings().AGENT_MAX_SECONDS
    p95_alert_ms = max(1, hard_limit - 5) * 1000
    return [
        signal(
            "runs_per_minute", round(total / window_minutes, 3), unit="runs/minute",
            meaning=f"{total} runs in the last {window_minutes} minutes across every account: "
                    f"{runs['customer_runs']} from customers, {runs['test_runs']} from merchants' own tests "
                    "and re-checks.",
            alert_when="No fixed threshold; the last customer run carries the silence alert.",
            breached=INFORMATIONAL,
        ),
        signal(
            "latency_p50_ms", runs["p50_ms"], unit="milliseconds",
            meaning="Median time from a question to its final answer.",
            alert_when="Read with p95, which carries the alert.",
            breached=INFORMATIONAL,
        ),
        signal(
            "latency_p95_ms", runs["p95_ms"], unit="milliseconds",
            meaning="95th-percentile time from a question to its final answer.",
            alert_when=f"> {p95_alert_ms // 1000} s, within 5 s of the {hard_limit} s hard limit: "
                       "answers are about to be cut off.",
            breached=(runs["p95_ms"] > p95_alert_ms if total >= MIN_SAMPLE else None),
            runbook="latency-regression",
        ),
        signal(
            "latency_p99_ms", runs["p99_ms"], unit="milliseconds",
            meaning="99th-percentile time from a question to its final answer.",
            alert_when="Read with the slowest run, which carries the alert.",
            breached=INFORMATIONAL,
        ),
        signal(
            "max_wall_time_ms", runs["max_wall_time_ms"], unit="milliseconds",
            meaning="Longest single run in the window.",
            alert_when=f"> {_LATENCY_MAX_ALERT_MS // 1000} s, {_LATENCY_MAX_ALERT_MS / 1000 / hard_limit:.1f}× "
                       f"the {hard_limit} s hard limit: a run got stuck.",
            breached=(runs["max_wall_time_ms"] > _LATENCY_MAX_ALERT_MS if total else None),
            runbook="stuck-run",
        ),
    ]


def last_run_signal(idle_seconds: float | None, recent_customer_runs: int) -> dict:
    judged = idle_seconds is not None and recent_customer_runs >= _TRAFFIC_BASELINE_RUNS
    return signal(
        "seconds_since_last_run", idle_seconds, unit="seconds", scope=PLATFORM,
        meaning="Time since the newest customer run on the platform, not windowed. Merchants' own tests "
                f"are left out. {recent_customer_runs} customer runs in the past 24 hours.",
        alert_when=f"> {_NO_TRAFFIC_ALERT_SECONDS // 60} minutes: storefront widgets may have stopped "
                   "reaching the API, which raises no error anywhere. Judged once the platform had "
                   f"{_TRAFFIC_BASELINE_RUNS} customer runs in a day.",
        breached=(idle_seconds > _NO_TRAFFIC_ALERT_SECONDS) if judged else None,
        severity=CRITICAL, runbook="no-traffic",
    )


def quality_signals(runs: dict) -> list[dict]:
    if not runs:
        return []
    total = runs["runs"]
    enough = total >= MIN_SAMPLE
    verification = share(runs["verified"], runs["verifiable"])
    escalation = share(runs["escalated"], total)
    refusal = share(runs["refused"], total)
    cost_per_conversation = runs["cost_usd"] / runs["conversations"] if runs["conversations"] else None
    return [
        signal(
            "verification_pass_rate", shown(verification), unit="percent",
            meaning=f"{runs['verified']} of {runs['verifiable']} drafted answers passed the citation and "
                    "groundedness checks; a refused draft is handed to a person instead.",
            alert_when=f"< {_VERIFICATION_ALERT_RATE:g}%: answers are being refused wholesale, usually "
                       "because something upstream changed shape.",
            breached=(verification < _VERIFICATION_ALERT_RATE if runs["verifiable"] >= MIN_SAMPLE else None),
            severity=CRITICAL, runbook="verification-drop",
        ),
        signal(
            "escalation_rate", shown(escalation), unit="percent",
            meaning=f"{runs['escalated']} of {total} runs ended escalated: handed to a person, a person "
                    "offered, or a draft the checks refused.",
            alert_when=f"> {_ESCALATION_ALERT_RATE:g}%: often retrieval broke and the agent escalates everything.",
            breached=(escalation > _ESCALATION_ALERT_RATE if enough else None),
            runbook="escalation-spike",
        ),
        signal(
            "refusal_rate", shown(refusal), unit="percent",
            meaning=f"{runs['refused']} of {total} runs were refused: a guardrail block, or the account was "
                    "out of credits or at its daily limit.",
            alert_when=f"> {_REFUSAL_ALERT_RATE:g}%: a misconfigured policy, or many accounts out of credits.",
            breached=(refusal > _REFUSAL_ALERT_RATE if enough else None),
            runbook="refusal-spike",
        ),
        signal(
            "unmapped_outcome_runs", runs["unmapped"], unit="runs",
            meaning="Runs whose outcome is none of the six the runtime records (answered, clarified, "
                    "escalated, blocked, quota_exceeded, greeted).",
            alert_when="> 0: a new response type reached storage unmapped, and every rate above misses it.",
            breached=runs["unmapped"] > 0, severity=CRITICAL, runbook="unmapped-outcome",
        ),
        signal(
            "cost_per_conversation_usd",
            round(cost_per_conversation, 4) if cost_per_conversation is not None else None, unit="usd",
            meaning=f"${runs['cost_usd']:.4f} of answer-loop model cost across {runs['conversations']} "
                    "conversations (estimated from tokens at each model's registry price).",
            alert_when=f"> ${_COST_PER_CONVERSATION_ALERT_USD}: the loop is re-searching and re-drafting.",
            breached=(cost_per_conversation > _COST_PER_CONVERSATION_ALERT_USD
                      if enough and cost_per_conversation is not None else None),
            runbook="credit-reconciliation",
        ),
    ]


def tool_signals(tools: list[dict]) -> list[dict]:
    out = []
    for tool in tools:
        rate = share(tool["calls"] - tool["failed"], tool["calls"])
        out.append(signal(
            "tool_success_rate", shown(rate), unit="percent", labels={"tool": tool["tool"]},
            meaning=f"{tool['calls'] - tool['failed']} of {tool['calls']} calls succeeded "
                    f"(the {TOOL_ROWS} most-called tools are listed).",
            alert_when=f"< {_TOOL_SUCCESS_ALERT_RATE:g}%: the agent works around a failing tool, so the "
                       "request does not fail.",
            breached=(rate < _TOOL_SUCCESS_ALERT_RATE if tool["calls"] >= MIN_SAMPLE else None),
            runbook="tool-failure",
        ))
    return out


def stage_status(stage: dict) -> str:
    if stage["gated_off"]:
        return "off"
    if stage["eligible_runs"] < MIN_SAMPLE:
        return UNKNOWN
    if stage["fired"] == 0:
        return UNKNOWN if stage["conditional"] else "silent"
    degraded = share(stage["degraded"], stage["fired"]) if stage["degraded"] is not None else None
    if degraded is not None and degraded > _STAGE_DEGRADED_ALERT_RATE:
        return "degraded"
    if stage["productive"] == 0 and stage["fired"] >= MIN_SAMPLE:
        return "unproductive"
    return "ok"


def stage_signals(stages: dict) -> list[dict]:
    out = []
    for stage in stages.get("stages", []):
        status = stage_status(stage)
        labels = {"stage": stage["stage"]}
        if status == "off":
            out.append(signal(
                "rag_stage_fire_rate", None, unit="percent", labels=labels,
                meaning=f"{stage['label']}: off. {stage['why_it_matters']}",
                alert_when="Not judged while the stage is switched off.",
                breached=INFORMATIONAL,
            ))
            continue
        undecided = status == UNKNOWN
        out.append(signal(
            "rag_stage_fire_rate", shown(share(stage["fired"], stage["eligible_runs"])), unit="percent",
            labels=labels,
            meaning=f"{stage['label']}: ran on {stage['fired']} of {stage['eligible_runs']} runs where it "
                    f"should ({stage['eligible_population'].replace('_', ' ')}). {stage['why_it_matters']}",
            alert_when=f"0% across at least {MIN_SAMPLE} eligible runs: the stage is not running.",
            breached=None if undecided else status == "silent",
            severity=CRITICAL, runbook="rag-stage-silent",
        ))
        if stage["productive"] is not None:
            out.append(signal(
                "rag_stage_productive_rate", shown(share(stage["productive"], stage["fired"])), unit="percent",
                labels=labels,
                meaning=f"{stage['label']}: produced output on {stage['productive']} of {stage['fired']} runs.",
                alert_when="0% while it runs: the stage runs every time and yields nothing.",
                breached=None if undecided else status == "unproductive",
                severity=CRITICAL, runbook="rag-stage-silent",
            ))
        if stage["degraded"] is not None:
            out.append(signal(
                "rag_stage_degraded_rate", shown(share(stage["degraded"], stage["fired"])), unit="percent",
                labels=labels,
                meaning=f"{stage['label']}: reported itself impaired on {stage['degraded']} of {stage['fired']} runs.",
                alert_when=f"> {_STAGE_DEGRADED_ALERT_RATE:g}%: running, but telling us it is not working.",
                breached=None if undecided else status == "degraded",
                runbook="rag-stage-degraded",
            ))
    return out
