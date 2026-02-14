"""Scoped to tenant, agent and visitor; the optional keyword only narrows that scope."""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.memory.long_term import _visitor_clause
from app.db.models import Conversation
from app.tools.base import BaseTool, ToolContext, ToolResult

logger = logging.getLogger(__name__)

MAX_RESULTS = 5

MAX_SUMMARY_CHARS = 400


class PastConversationsInput(BaseModel):
    """Input for get_past_conversations."""

    keyword: str = Field(
        default="",
        max_length=100,
        description=(
            "Optional keyword to filter past conversations (e.g. 'refund', "
            "'shipping'). Leave empty to get the most recent conversations."
        ),
    )
    limit: int = Field(
        default=3,
        ge=1,
        le=MAX_RESULTS,
        description="How many past conversations to return. Default 3.",
    )


class PastConversationsTool(BaseTool):
    @property
    def name(self) -> str:
        return "get_past_conversations"

    @property
    def description(self) -> str:
        return (
            "Search summaries of this customer's previous support conversations. "
            "Use when the customer refers to an earlier contact ('like I said last "
            "time', 'my previous ticket') or when you need to avoid repeating advice "
            "that already failed. Returns summaries only, not full transcripts."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return PastConversationsInput

    @property
    def timeout_seconds(self) -> int:
        return 5

    @property
    def requires_db(self) -> bool:
        return True

    async def execute(
        self,
        tool_input: BaseModel,
        context: ToolContext,
    ) -> ToolResult:
        inp: PastConversationsInput = tool_input

        query = (
            select(Conversation)
            .where(
                Conversation.user_id == context.user_id,
                Conversation.agent_id == context.agent_id,
                # _visitor_clause, not ==: SQLAlchemy turns == None into IS NULL, matching every anonymous chat.
                _visitor_clause(context.visitor_id),
                Conversation.summary.isnot(None),
            )
            .order_by(Conversation.last_activity.desc())
            .limit(inp.limit)
        )

        current_id = _as_uuid(context.conversation_id)
        if current_id is not None:
            query = query.where(Conversation.id != current_id)

        keyword = inp.keyword.strip()
        if keyword:
            query = query.where(Conversation.summary.ilike(f"%{keyword}%"))

        result = await context.db.execute(query)
        conversations = result.scalars().all()

        if not conversations:
            logger.info(
                "get_past_conversations: no matches (keyword=%r)", keyword or None
            )
            return ToolResult(
                success=True,
                data={
                    "conversations": [],
                    "found": False,
                    "keyword": keyword,
                    "note": (
                        "No previous conversations matched. Do not assume any prior "
                        "contact history."
                    ),
                },
            )

        summaries = [
            {
                "conversation_id": str(c.id),
                "summary": _truncate(c.summary or ""),
                "status": c.status or "active",
                "last_activity": c.last_activity.isoformat() if c.last_activity else None,
            }
            for c in conversations
        ]

        logger.info(
            "get_past_conversations: %d result(s) (keyword=%r)",
            len(summaries), keyword or None,
        )

        return ToolResult(
            success=True,
            data={
                "conversations": summaries,
                "found": True,
                "keyword": keyword,
            },
        )


def _truncate(text: str) -> str:
    if len(text) <= MAX_SUMMARY_CHARS:
        return text
    return text[:MAX_SUMMARY_CHARS] + "..."


def _as_uuid(value: str):
    import uuid

    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return None
