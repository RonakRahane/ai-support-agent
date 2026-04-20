"""Checked on email plus order number, like shopify_get_order, so an email alone reveals nothing."""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from app.tools.base import ToolContext, ToolResult
from app.tools.shopify_base import ShopifyCustomerDataTool, VerifiedIdentity

logger = logging.getLogger(__name__)


class ShopifyCustomerInput(BaseModel):
    """
    Input for shopify_get_customer.

    Both identifiers are optional at the schema level for the same reason they
    are on the order tool: the model should call with what it has and be told
    what is missing, rather than be pushed into inventing an order number to
    satisfy a required field.
    """

    email: str = Field(
        default="",
        max_length=320,
        description="The customer's email address, as they provided it.",
    )
    order_number: str = Field(
        default="",
        max_length=50,
        description=(
            "An order number belonging to that email, e.g. '#1001'. Required: "
            "the store will not confirm an account exists on an email alone."
        ),
    )


class ShopifyGetCustomerTool(ShopifyCustomerDataTool):
    @property
    def name(self) -> str:
        return "shopify_get_customer"

    @property
    def description(self) -> str:
        return (
            "Look up how long someone has been a customer of the connected store "
            "and how many orders they have placed. Requires BOTH their email "
            "address and one of their order numbers — an email alone will not "
            "confirm whether an account exists. Use to recognise a long-time "
            "customer. Does NOT return order details — use shopify_get_order for that."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return ShopifyCustomerInput

    @property
    def timeout_seconds(self) -> int:
        return 8

    @property
    def requires_db(self) -> bool:
        return True

    async def execute_verified(
        self,
        tool_input: BaseModel,
        context: ToolContext,
        identity: VerifiedIdentity,
    ) -> ToolResult:
        customer = await identity.client.get_customer_by_email(identity.email)

        if customer is None:
            # Guest checkout, not a refusal: the caller already proved they hold this order, so this reveals nothing.
            logger.info(
                "shopify_get_customer: verified order has no customer account (guest checkout)."
            )
            return ToolResult(
                success=True,
                data={
                    "found": False,
                    "identity_verified": True,
                    "next_step": (
                        "That order was placed as a guest checkout, so there is no "
                        "customer account behind it. Help with the order itself and "
                        "do not refer to an account history."
                    ),
                },
            )

        logger.info(
            "shopify_get_customer: matched customer with %d order(s).",
            customer.number_of_orders,
        )

        return ToolResult(
            success=True,
            data={
                "found": True,
                "identity_verified": True,
                "customer": customer.to_support_summary(),
                "note": (
                    "Identity was confirmed against order "
                    f"{identity.order.name}. Use shopify_get_order for anything "
                    "about a specific order's status."
                ),
            },
        )
