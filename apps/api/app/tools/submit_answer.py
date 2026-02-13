from __future__ import annotations

import logging
import re

from pydantic import BaseModel, Field, field_validator

from app.tools.base import BaseTool, Citation, ToolContext, ToolResult

logger = logging.getLogger(__name__)


_LEAK_PATTERNS = [
    re.compile(r"\b(search_kb(?:_keyword)?|submit_answer|ask_clarification|escalate_to_human)\b", re.I),
    re.compile(r"\b(tool_call|function_call)s?\b", re.I),
    # A SQL statement, not the everyday word select: SELECT ... FROM on one line.
    re.compile(r"\bSELECT\b[^\n]{0,200}\bFROM\b", re.I),
    re.compile(r"\bsql\b", re.I),
    re.compile(r"\bFROM documents\b", re.I),
]


class SubmitAnswerInput(BaseModel):
    """Input for submit_answer. The LLM must fill all required fields."""
    answer: str = Field(
        ...,
        min_length=10,
        max_length=5000,
        description="The complete answer to display to the customer.",
    )
    citations: list[Citation] = Field(
        ...,
        min_length=1,
        description=(
            "Source citations supporting the answer. Each citation must include "
            "chunk_id, title, and a brief excerpt from the source — the excerpt is "
            "at most twelve words; it is a pointer, not a quotation. chunk_id is a "
            "search result's chunk_id, or the source_id a live-data tool result "
            "carries (for example tool:shopify_get_order). At least one citation "
            "is required for factual answers."
        ),
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Your confidence in this answer from 0.0 (guessing) to 1.0 (certain from sources).",
    )

    @field_validator("answer")
    @classmethod
    def validate_no_internal_leakage(cls, v: str) -> str:
        for pattern in _LEAK_PATTERNS:
            match = pattern.search(v)
            if match:
                raise ValueError(
                    f"Answer must not reference internal tool names or system details. "
                    f"Remove references to '{match.group(0)}' and rephrase naturally."
                )
        return v


class SubmitAnswerTool(BaseTool):
    @property
    def name(self) -> str:
        return "submit_answer"

    @property
    def description(self) -> str:
        return (
            "Submit your final answer to the customer. You MUST include at least one "
            "citation: a search result's chunk_id, or the source_id of a live-data "
            "tool result you used. Include your confidence score. "
            "The answer will be verified before display."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return SubmitAnswerInput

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
        inp: SubmitAnswerInput = tool_input

        buffered_draft = {
            "response_type": "answer",
            "answer": inp.answer,
            "citations": [c.model_dump() for c in inp.citations],
            "confidence_score": inp.confidence,
            "citation_count": len(inp.citations),
            "chunk_ids_used": [c.chunk_id for c in inp.citations],
        }

        logger.info(
            "submit_answer: confidence=%.2f, citations=%d, answer_length=%d",
            inp.confidence, len(inp.citations), len(inp.answer),
        )

        return ToolResult(
            success=True,
            data=buffered_draft,
            is_terminal=True,
        )
