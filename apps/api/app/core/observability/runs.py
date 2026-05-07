from __future__ import annotations

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.observability.rag_stages import merge_from_tool_calls, new_record
from app.core.time import utc_now
from app.db.models import AgentRun

logger = logging.getLogger(__name__)

MAX_TRACE_STEPS = 100


def _trace_log(entries: list[dict]) -> list[dict] | None:
    if not entries:
        return None

    trimmed = entries[-MAX_TRACE_STEPS:]
    return [
        {
            "action": e.get("action"),
            "reasoning": e.get("reasoning"),
            "confidence_score": e.get("confidence_score"),
            "policy_applied": e.get("policy_applied"),
            "duration_ms": e.get("duration_ms", 0),
            "llm_tokens_used": e.get("llm_tokens_used", 0),
        }
        for e in trimmed
    ]


async def record_run(
    db: AsyncSession,
    *,
    state: dict,
    outcome: str,
    wall_time_ms: int,
    prompt_tokens: int,
    completion_tokens: int,
    cost_usd: float,
    flush: bool = True,
) -> str | None:
    confidence = state.get("confidence", {})
    price = state.get("message_price") or {}

    # Returns the run id: billing charges against it in the same transaction.
    run = AgentRun(
            id=uuid.uuid4(),
            trace_id=state["trace_id"],
            conversation_id=state["conversation_id"],
            user_id=state["user_id"],
            agent_id=state.get("agent_id"),
            source=state.get("source"),
            runtime_type="agentic",
            status="completed",
            outcome=outcome,
            escalation_reason=fit_to_column(
                (state.get("escalation") or {}).get("reason_code") if outcome == "escalated" else None,
                AgentRun.__table__.c.escalation_reason,
            ),
            tool_call_count=len(state.get("tool_calls", [])),
            prompt_tokens=max(0, prompt_tokens or 0),
            completion_tokens=max(0, completion_tokens or 0),
            total_cost_usd=max(0.0, cost_usd or 0.0),
            wall_time_ms=max(0, wall_time_ms),
            model=fit_to_column(price.get("model"), AgentRun.__table__.c.model),
            credit_cost=price.get("credits"),
            confidence_score=_clamped_confidence(confidence.get("score")),
            verification_passed=state.get("verification_passed"),
            query_category=fit_to_column(
                state.get("classification", {}).get("category"), AgentRun.__table__.c.query_category
            ),
            query_intent=fit_to_column(
                state.get("classification", {}).get("intent"), AgentRun.__table__.c.query_intent
            ),
            trace_log=_trace_log(state.get("trace_entries", [])),
            rag_stages=_rag_stages(state),
            # NULL when the checks did not run: "not run" and "approved" are different facts for the pass rate.
            verification=_verification(state),
            created_at=utc_now(),
            completed_at=utc_now(),
    )
    db.add(run)
    if flush:
        await db.flush()
    return str(run.id)


_VERIFICATION_STAGES_KEY = "stages"


def _verification(state: dict) -> dict | None:
    record = state.get("verification")
    if not isinstance(record, dict) or not record:
        return None
    return {k: v for k, v in record.items() if k != _VERIFICATION_STAGES_KEY}


def _rag_stages(state: dict) -> dict | None:
    merged = merge_from_tool_calls(state.get("tool_calls", []))
    record = state.get("verification")
    stages = record.get(_VERIFICATION_STAGES_KEY) if isinstance(record, dict) else None
    if not stages:
        return merged

    if merged is None:
        merged = new_record()
        merged["search_count"] = 0
    for stage, data in stages.items():
        if isinstance(data, dict) and data.get("fired"):
            merged[stage] = data
    return merged


def fit_to_column(value, column) -> str | None:
    """Truncates rather than refuses: a failed write here would take the run row and its traces down."""
    if value is None:
        return None
    text = value if isinstance(value, str) else str(value)
    width = getattr(column.type, "length", None)
    return text[:width] if width else text


def _clamped_confidence(score) -> float | None:
    if score is None:
        return None
    try:
        value = float(score)
    except (TypeError, ValueError):
        return None
    if not 0.0 <= value <= 1.0:
        logger.warning("Confidence score %s outside [0,1]; clamping for storage.", value)
        return min(1.0, max(0.0, value))
    return value
