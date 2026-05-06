from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.db.base import get_db
from app.db.models import AgentRun, AnswerFeedback, Conversation, DecisionTrace, Message, ToolCall
from app.core.observability.tracing import TracingService


router = APIRouter(prefix="/api/v1/traces", tags=["traces"])

_PHASE_ORDER = {
    "classified": 0,
    "policy_checked": 1,
    "memory_hydrated": 2,
    "agent_loop": 3,
    "safety_buffer_verification": 4,
}


# Outcomes come from agent_runs.outcome, as on every dashboard; a trace with no run row uses its loop's decision.
_LOOP_OUTCOME = {
    "answer": "answered", "clarify": "clarified", "escalate": "escalated", "budget_exceeded": "escalated",
    "blocked": "blocked", "quota_exceeded": "quota_exceeded", "greeting": "greeted",
}


@router.get("")
async def list_traces(
    limit: int = Query(default=25, ge=1, le=100),
    outcome: str = Query(default="all"),
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(
            DecisionTrace.trace_id,
            DecisionTrace.conversation_id,
            func.max(DecisionTrace.created_at).label("last_step_at"),
            func.count(DecisionTrace.id).label("step_count"),
        )
        .join(Conversation, Conversation.id == DecisionTrace.conversation_id)
        .where(Conversation.user_id == user.id)
    )

    if agent_id:
        query = query.where(Conversation.agent_id == agent_id)

    query = query.group_by(DecisionTrace.trace_id, DecisionTrace.conversation_id).order_by(func.max(DecisionTrace.created_at).desc())

    # Filter by outcome in SQL before LIMIT, or the page holds the escalations among the last N traces.
    if outcome != "all":
        query = query.where(
            DecisionTrace.trace_id.in_(
                select(AgentRun.trace_id).where(AgentRun.user_id == user.id, AgentRun.outcome == outcome)
            )
        )

    rows = (await db.execute(query.limit(limit))).all()
    if not rows:
        return {"traces": []}

    trace_ids = [row.trace_id for row in rows]

    tool_rows = (
        await db.execute(
            select(
                ToolCall.trace_id,
                func.count(ToolCall.id).label("tool_count"),
            )
            .where(ToolCall.trace_id.in_(trace_ids), ToolCall.user_id == user.id)
            .group_by(ToolCall.trace_id)
        )
    ).all()
    tool_counts = {row.trace_id: row.tool_count for row in tool_rows}

    phase_rows = (
        await db.execute(
            select(DecisionTrace.trace_id, DecisionTrace.action,
                   DecisionTrace.input_data, DecisionTrace.output_data)
            .where(
                DecisionTrace.trace_id.in_(trace_ids),
                DecisionTrace.action.in_(("agent_loop", "classified", "greeted")),
            )
        )
    ).all()
    outcomes = {
        row.trace_id: _LOOP_OUTCOME.get((row.output_data or {}).get("response_type"), "unknown")
        for row in phase_rows if row.action == "agent_loop"
    }
    run_rows = (
        await db.execute(
            select(AgentRun.trace_id, AgentRun.outcome, AgentRun.source).where(
                AgentRun.trace_id.in_(trace_ids), AgentRun.user_id == user.id,
            )
        )
    ).all()
    sources = {}
    for run_row in run_rows:
        if run_row.outcome:
            outcomes[run_row.trace_id] = run_row.outcome
        sources[run_row.trace_id] = run_row.source
    questions = {
        row.trace_id: (row.input_data or {}).get("query")
        for row in phase_rows if row.action in ("classified", "greeted")
    }

    return {
        "traces": [
            {
                "trace_id": row.trace_id,
                "conversation_id": str(row.conversation_id),
                "last_step_at": row.last_step_at.isoformat() if row.last_step_at else None,
                "step_count": row.step_count,
                "tool_call_count": tool_counts.get(row.trace_id, 0),
                "outcome": outcomes.get(row.trace_id, "unknown"),
                "source": sources.get(row.trace_id),
                "question": questions.get(row.trace_id),
            }
            for row in rows
        ]
    }


@router.get("/{trace_id}")
async def get_trace_detail(
    trace_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    tracing = TracingService(db)

    steps = await tracing.get_trace(trace_id)
    if not steps:
        raise HTTPException(status_code=404, detail="Trace not found")

    conversation_id = steps[0].conversation_id

    owner = await db.execute(
        select(Conversation.id).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
        )
    )
    if owner.scalar_one_or_none() is None:
        # 404, not 403: confirming that a trace exists but belongs to someone else is itself a disclosure.
        raise HTTPException(status_code=404, detail="Trace not found")

    tool_calls = await tracing.get_tool_calls_by_trace(trace_id)

    # user_id is filtered on the row too: a trace id alone is not authorisation.
    run = (
        await db.execute(
            select(
                AgentRun.rag_stages, AgentRun.verification_passed, AgentRun.outcome,
                AgentRun.prompt_tokens, AgentRun.completion_tokens,
            )
            .where(AgentRun.trace_id == trace_id, AgentRun.user_id == user.id)
        )
    ).first()
    loop = next((step for step in steps if step.action == "agent_loop"), None)
    outcome = (run.outcome if run else None) or _LOOP_OUTCOME.get(
        ((loop.output_data or {}) if loop else {}).get("response_type"), "unknown",
    )

    return {
        "trace_id": trace_id,
        "conversation_id": str(conversation_id),
        "phases": [_serialize_phase(step) for step in _sorted_phases(steps)],
        "tool_calls": [_serialize_tool_call(call) for call in tool_calls],
        "outcome": outcome,
        "rag_stages": (run.rag_stages if run else None) or None,
        "verification_passed": run.verification_passed if run else None,
        "totals": {
            "phase_count": len(steps),
            "tool_call_count": len(tool_calls),
            "total_duration_ms": sum(call.duration_ms or 0 for call in tool_calls),
            # The run's own count, the one analytics and cost use; the phases' sum is the fallback.
            "tokens_used": (
                run.prompt_tokens + run.completion_tokens if run
                else sum(step.llm_tokens_used or 0 for step in steps)
            ),
        },
    }


@router.get("/conversation/{conversation_id}")
async def get_conversation_trace(
    conversation_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    owner = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
        )
    )
    conversation = owner.scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    tracing = TracingService(db)
    steps = await tracing.get_conversation_traces(conversation_id)
    tool_calls = await tracing.get_tool_calls(conversation_id)

    run_rows = (
        await db.execute(
            select(AgentRun.trace_id, AgentRun.id, AgentRun.outcome).where(
                AgentRun.conversation_id == conversation.id,
                AgentRun.user_id == user.id,
            )
        )
    ).all()
    run_by_trace = {row.trace_id: str(row.id) for row in run_rows}
    outcome_by_trace = {row.trace_id: row.outcome for row in run_rows}

    messages = (
        await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
    ).scalars().all()

    feedback_rows = (
        await db.execute(
            select(
                AnswerFeedback.agent_run_id,
                AnswerFeedback.rating,
                AnswerFeedback.comment,
                AnswerFeedback.source,
                AnswerFeedback.created_at,
            ).where(
                AnswerFeedback.agent_run_id.in_([row.id for row in run_rows] or [None]),
                AnswerFeedback.user_id == user.id,
            )
        )
    ).all()
    feedback_by_run = {
        str(row.agent_run_id): {
            "rating": row.rating,
            "comment": row.comment or "",
            "source": row.source,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in feedback_rows
    }

    def _entry(trace_id: str) -> dict:
        return {
            "trace_id": trace_id,
            "agent_run_id": run_by_trace.get(trace_id),
            "outcome": outcome_by_trace.get(trace_id),
            "feedback": feedback_by_run.get(run_by_trace.get(trace_id) or ""),
            "phases": [],
            "tool_calls": [],
        }

    by_trace: dict[str, dict] = {}
    for step in steps:
        entry = by_trace.setdefault(step.trace_id, _entry(step.trace_id))
        entry["phases"].append(_serialize_phase(step))

    for call in tool_calls:
        entry = by_trace.setdefault(call.trace_id, _entry(call.trace_id))
        entry["tool_calls"].append(_serialize_tool_call(call))

    return {
        "conversation_id": str(conversation.id),
        "status": conversation.status or "active",
        "summary": conversation.summary,
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "sources": m.sources or [],
                "confidence_score": m.confidence_score,
                "faithfulness_verdict": m.faithfulness_verdict,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in messages
        ],
        "traces": list(by_trace.values()),
    }


def _sorted_phases(steps: list[DecisionTrace]) -> list[DecisionTrace]:
    """Orders by timestamp, then execution order, because steps within one request can share a timestamp."""
    return sorted(
        steps,
        key=lambda s: (s.created_at or datetime.min, _PHASE_ORDER.get(s.action, 99)),
    )


def _serialize_phase(step: DecisionTrace) -> dict:
    return {
        "id": str(step.id),
        "action": step.action,
        "reasoning": step.reasoning,
        "input_data": step.input_data,
        "output_data": step.output_data,
        "confidence_score": step.confidence_score,
        "confidence_factors": step.confidence_factors,
        "policy_applied": step.policy_applied,
        "tokens_used": step.llm_tokens_used,
        "duration_ms": step.duration_ms,
        "created_at": step.created_at.isoformat() if step.created_at else None,
    }


def _serialize_tool_call(call: ToolCall) -> dict:
    return {
        "id": str(call.id),
        "tool_name": call.tool_name,
        "iteration": call.iteration,
        "arguments": call.arguments,
        "result_summary": call.result_summary,
        "success": call.success,
        "error": call.error,
        "is_terminal": call.is_terminal,
        "duration_ms": call.duration_ms,
        "created_at": call.created_at.isoformat() if call.created_at else None,
    }
