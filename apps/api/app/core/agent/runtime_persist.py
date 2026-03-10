from __future__ import annotations

import logging
import time

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.observability.metrics import MetricsCollector
from app.core.observability.runs import record_run
from app.core.observability.tracing import TracingService

logger = logging.getLogger(__name__)


class RuntimePersistence:
    async def persist_now(self, state: dict) -> None:
        """For callers on their own session, whose deferred writes never run; a no-op once saved."""
        if not state.get("deferred_persist"):
            return
        outcome = state.get("halt") or state.get("response_type") or "unknown"
        await self._collect_pending_classification(state)
        await self._persist(state, outcome)
        state["deferred_persist"] = False

    def persist_later(self, state: dict, outcome: str):
        """Opens its own session: the request's is committed and closed by the time this runs."""
        snapshot = dict(state)

        async def _write() -> None:
            from app.db.base import get_session_factory

            try:
                await self._collect_pending_classification(snapshot)
                async with get_session_factory()() as session:
                    await self._persist(snapshot, outcome, db=session)
                    await session.commit()
            except Exception:
                logger.exception(
                    "Deferred persistence failed for trace %s.", snapshot.get("trace_id"),
                )

        return _write

    async def _persist(self, state: dict, outcome: str, db: AsyncSession | None = None) -> None:
        """A failed audit write must not break the response: the savepoint keeps the outer transaction usable."""
        db = db if db is not None else self._db
        try:
            async with db.begin_nested():
                conversation_id = state["conversation_id"]
                trace_id = state["trace_id"]
                tracing = TracingService(db)

                for entry in state.get("trace_entries", []):
                    await tracing.record(
                        conversation_id=conversation_id,
                        trace_id=trace_id,
                        action=entry["action"],
                        reasoning=entry.get("reasoning"),
                        input_data=entry.get("input_data"),
                        output_data=entry.get("output_data"),
                        confidence_score=entry.get("confidence_score"),
                        confidence_factors=entry.get("confidence_factors"),
                        policy_applied=entry.get("policy_applied"),
                        llm_tokens_used=entry.get("llm_tokens_used", 0),
                        duration_ms=entry.get("duration_ms", 0),
                        flush=False,
                    )

                agent_id = state.get("agent_id")

                await tracing.record_tool_calls(
                    conversation_id=conversation_id,
                    trace_id=trace_id,
                    user_id=state["user_id"],
                    agent_id=agent_id,
                    tool_calls=state.get("tool_calls", []),
                    flush=False,
                )

                ended = state.get("finished_at") or time.time()
                total_ms = int((ended - state.get("start_time", ended)) * 1000)
                tokens = state.get("tokens_used", 0)
                prompt_tokens = state.get("prompt_tokens", 0)
                completion_tokens = state.get("completion_tokens", 0)
                price = state.get("message_price") or {}
                cost_usd = estimate_cost_usd(
                    total_tokens=tokens,
                    prompt_tokens=prompt_tokens or None,
                    completion_tokens=completion_tokens or None,
                    rates=(price["input_cost_per_1m"], price["output_cost_per_1m"]) if price else None,
                )

                run_id = await record_run(
                    db,
                    state=state,
                    outcome=_metric_outcome(outcome),
                    wall_time_ms=total_ms,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost_usd=cost_usd,
                    flush=False,
                )

                # Idempotent on run:{id}, so a retry cannot bill twice; the savepoint keeps a billing error from costing the answer.
                if run_id:
                    from app.core.billing.metering import meter_run

                    # Flush first: the ledger reads the run row. Every door is billed, dashboard tests included.
                    await db.flush()
                    await meter_run(db, run_id)

                collector = MetricsCollector(db)
                await collector.record_interaction(
                    user_id=state["user_id"],
                    agent_id=agent_id,
                    conversation_id=conversation_id,
                    outcome=_metric_outcome(outcome),
                    confidence_score=state.get("confidence", {}).get("score", 0.0),
                    resolution_time_ms=total_ms,
                    tokens_used=tokens,
                    cost_usd=cost_usd,
                    query_category=state.get("classification", {}).get("category"),
                    query_intent=state.get("classification", {}).get("intent"),
                    flush=False,
                )
                await db.flush()

        except Exception:
            logger.exception("Failed to persist traces/metrics for trace %s.", state.get("trace_id"))


def _metric_outcome(response_type: str) -> str:
    return {
        "answer": "answered",
        "clarify": "clarified",
        "escalate": "escalated",
        "budget_exceeded": "escalated",
        "blocked": "blocked",
        "quota_exceeded": "quota_exceeded",
        "greeting": "greeted",
    }.get(response_type, response_type or "unknown")


def estimate_cost_usd(
    total_tokens: int = 0,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    rates: tuple[float, float] | None = None,
) -> float:
    """`rates` are the answering model's dollars per 1M input and output tokens."""
    if total_tokens <= 0 and (not prompt_tokens or prompt_tokens <= 0):
        return 0.0

    if rates is not None:
        input_rate, output_rate = rates
    else:
        settings = get_settings()
        input_rate = settings.LLM_INPUT_COST_PER_1M
        output_rate = settings.LLM_OUTPUT_COST_PER_1M

    if prompt_tokens is not None and completion_tokens is not None:
        p_tok = prompt_tokens
        c_tok = completion_tokens
    else:
        # A provider that reports only a total is split 97/3 input/output: retrieved context dominates a turn.
        p_tok = total_tokens * 0.97
        c_tok = total_tokens * 0.03

    cost = (p_tok * input_rate + c_tok * output_rate) / 1_000_000
    return round(cost, 6)
