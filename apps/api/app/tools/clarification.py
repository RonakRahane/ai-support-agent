from __future__ import annotations

import logging

from pydantic import BaseModel, Field, field_validator

from app.tools.base import BaseTool, ToolContext, ToolResult

logger = logging.getLogger(__name__)


MAX_REASON_CHARS = 300


class ClarificationInput(BaseModel):
    """Input for the ask_clarification tool."""
    question: str = Field(
        ...,
        min_length=10,
        max_length=500,
        description=(
            "A specific clarifying question to ask the customer. "
            "Must be actionable — tell the customer exactly what info you need."
        ),
    )
    reason: str = Field(
        ...,
        min_length=5,
        description="Internal reason for clarification (not shown to customer). For trace logging.",
    )

    # Trim the reason rather than reject it (only the trace reads it); the question keeps its hard limit.
    @field_validator("reason")
    @classmethod
    def _trim_reason(cls, value: str) -> str:
        return value.strip()[:MAX_REASON_CHARS]


class AskClarificationTool(BaseTool):
    @property
    def name(self) -> str:
        return "ask_clarification"

    @property
    def description(self) -> str:
        return (
            "Ask the customer a specific clarifying question when you don't have "
            "enough information to answer. Use when the query is ambiguous or "
            "missing key details like order number, product name, or shipping address."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return ClarificationInput

    @property
    def timeout_seconds(self) -> int:
        return 3

    @property
    def is_terminal(self) -> bool:
        return True

    async def execute(
        self,
        tool_input: BaseModel,
        context: ToolContext,
    ) -> ToolResult:
        inp: ClarificationInput = tool_input

        logger.info(
            "ask_clarification: reason='%s', question='%s'",
            inp.reason, inp.question[:80],
        )

        return ToolResult(
            success=True,
            data={
                "response_type": "clarify",
                "question": inp.question,
                "reason": inp.reason,
            },
            is_terminal=True,
        )
