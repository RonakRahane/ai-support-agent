"""Append-only; tool arguments are redacted and results summarised before they are stored."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import DecisionTrace, ToolCall


def generate_trace_id() -> str:
    return f"trace_{uuid.uuid4().hex[:12]}"


class TracingService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def record(
        self,
        conversation_id: str,
        trace_id: str,
        action: str,
        reasoning: str | None = None,
        input_data: dict | None = None,
        output_data: dict | None = None,
        confidence_score: float | None = None,
        confidence_factors: dict | None = None,
        policy_applied: str | None = None,
        llm_tokens_used: int = 0,
        duration_ms: int = 0,
        flush: bool = True,
    ) -> DecisionTrace:
        trace = DecisionTrace(
            trace_id=trace_id,
            conversation_id=conversation_id,
            action=action,
            reasoning=reasoning,
            input_data=input_data,
            output_data=output_data,
            confidence_score=confidence_score,
            confidence_factors=confidence_factors,
            policy_applied=policy_applied,
            llm_tokens_used=llm_tokens_used,
            duration_ms=duration_ms,
        )
        self.db.add(trace)
        if flush:
            await self.db.flush()
        return trace

    async def record_tool_calls(
        self,
        conversation_id: str,
        trace_id: str,
        user_id: str,
        agent_id: str,
        tool_calls: list[dict],
        flush: bool = True,
    ) -> int:
        if not tool_calls:
            return 0

        # Imported here to avoid an import cycle through the agent package.
        from app.core.agent.redaction import redact_payload, summarize_tool_result

        for call in tool_calls:
            tool_name = call.get("tool_name", "unknown")
            self.db.add(
                ToolCall(
                    trace_id=trace_id,
                    conversation_id=conversation_id,
                    user_id=user_id,
                    agent_id=agent_id,
                    tool_name=tool_name,
                    iteration=call.get("iteration", 0),
                    arguments=redact_payload(call.get("arguments") or {}),
                    result_summary=summarize_tool_result(tool_name, call.get("result")),
                    success=bool(call.get("success", False)),
                    error=call.get("error"),
                    is_terminal=bool(call.get("is_terminal", False)),
                    duration_ms=call.get("duration_ms", 0),
                )
            )

        if flush:
            await self.db.flush()
        return len(tool_calls)

    async def get_tool_calls(self, conversation_id: str) -> list[ToolCall]:
        result = await self.db.execute(
            select(ToolCall)
            .where(ToolCall.conversation_id == conversation_id)
            .order_by(ToolCall.created_at)
        )
        return list(result.scalars().all())

    async def get_tool_calls_by_trace(self, trace_id: str) -> list[ToolCall]:
        result = await self.db.execute(
            select(ToolCall)
            .where(ToolCall.trace_id == trace_id)
            .order_by(ToolCall.created_at)
        )
        return list(result.scalars().all())

    async def get_trace(self, trace_id: str) -> list[DecisionTrace]:
        result = await self.db.execute(
            select(DecisionTrace)
            .where(DecisionTrace.trace_id == trace_id)
            .order_by(DecisionTrace.created_at)
        )
        return list(result.scalars().all())

    async def get_conversation_traces(self, conversation_id: str) -> list[DecisionTrace]:
        result = await self.db.execute(
            select(DecisionTrace)
            .where(DecisionTrace.conversation_id == conversation_id)
            .order_by(DecisionTrace.created_at)
        )
        return list(result.scalars().all())
