"""Takes no identity argument; the scope comes only from the server-built ToolContext."""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from app.core.memory.long_term import get_customer_profile
from app.tools.base import BaseTool, ToolContext, ToolResult

logger = logging.getLogger(__name__)


class CustomerProfileInput(BaseModel):
    """
    Input for get_customer_profile.

    There is no identity field: the profile is always the current visitor's.
    """

    include_status_breakdown: bool = Field(
        default=False,
        description=(
            "Include a per-status count of the customer's past conversations "
            "(resolved / active / escalated). Usually not needed."
        ),
    )


class CustomerProfileTool(BaseTool):
    @property
    def name(self) -> str:
        return "get_customer_profile"

    @property
    def description(self) -> str:
        return (
            "Get the current customer's support history summary: how many times "
            "they have contacted support, whether they are a repeat customer, and "
            "how many past escalations they have. Use this when the customer "
            "references a previous issue or when you need to judge how carefully "
            "to handle the conversation. Does not contain order or payment data."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return CustomerProfileInput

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
        inp: CustomerProfileInput = tool_input

        raw = await get_customer_profile(
            user_id=context.user_id, agent_id=context.agent_id, db=context.db,
            visitor_id=context.visitor_id,
        )

        # Allow-list the fields support reasoning needs; the tenant id stays out of prompts and traces.
        profile = {
            "contact_count": raw.get("contact_count", 0),
            "is_repeat_customer": raw.get("is_repeat_customer", False),
            "escalation_count": raw.get("escalation_count", 0),
            "first_contact": raw.get("first_contact"),
            "last_contact": raw.get("last_contact"),
        }

        if inp.include_status_breakdown:
            profile["status_breakdown"] = raw.get("status_breakdown", {})

        logger.info(
            "get_customer_profile: contacts=%s escalations=%s",
            profile["contact_count"], profile["escalation_count"],
        )

        return ToolResult(success=True, data=profile)
