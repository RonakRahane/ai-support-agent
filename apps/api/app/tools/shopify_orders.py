from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from app.tools.base import ToolContext, ToolResult
from app.tools.shopify_base import ShopifyCustomerDataTool, VerifiedIdentity

logger = logging.getLogger(__name__)


class ShopifyOrderInput(BaseModel):
    """
    Input for shopify_get_order.

    Both fields are optional at the schema level so the model can call the tool
    with whatever the customer has volunteered; the tool then reports precisely
    what is still missing. Making them required would only push the model into
    inventing values.
    """

    email: str = Field(
        default="",
        max_length=320,  # RFC 5321 maximum: 64-char local part, @, 255-char domain
        description="The email address the customer used to place the order.",
    )
    order_number: str = Field(
        default="",
        max_length=50,
        description="The order number, e.g. '#1001' or '1001'.",
    )


class ShopifyGetOrderTool(ShopifyCustomerDataTool):
    @property
    def name(self) -> str:
        return "shopify_get_order"

    @property
    def description(self) -> str:
        return (
            "Look up a customer's order status, shipping, and tracking information "
            "from the connected store. Requires BOTH the customer's email address "
            "and their order number — if you do not have both, call this tool "
            "anyway and it will tell you what to ask for. Returns the carrier, the "
            "tracking link and the estimated delivery date when the store has them. "
            "Use for questions like 'where is my order', 'has my order shipped', or "
            "'was I charged'."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return ShopifyOrderInput

    @property
    def timeout_seconds(self) -> int:
        return 10

    @property
    def requires_db(self) -> bool:
        return True

    async def execute_verified(
        self,
        tool_input: BaseModel,
        context: ToolContext,
        identity: VerifiedIdentity,
    ) -> ToolResult:
        order = identity.order
        summary = order.to_support_summary()

        logger.info(
            "shopify_get_order: released order %s (fulfillment=%s, tracked=%s)",
            order.name,
            order.fulfillment_status,
            bool(summary.get("tracking")),
        )

        return ToolResult(
            success=True,
            data={
                "found": True,
                "identity_verified": True,
                "order": summary,
                "next_step": _delivery_guidance(summary),
            },
        )


def _delivery_guidance(summary: dict) -> str:
    if summary.get("cancelled"):
        return (
            "This order was cancelled. Say so plainly, give the date it was "
            "placed, and offer to explain the refund timeline from the "
            "knowledge base. Do not quote a delivery estimate."
        )

    tracking = summary.get("tracking")
    if tracking and tracking.get("url"):
        carrier = tracking.get("carrier") or "the carrier"
        return (
            f"The parcel is trackable. Give the customer the tracking URL "
            f"exactly as it appears, name the carrier ({carrier}), and quote "
            f"the estimated delivery date if one is present. Do not paraphrase "
            f"or shorten the link."
        )

    if tracking:
        return (
            "The order has shipped but the store has not published a tracking "
            "link for it yet. Say that it has shipped, give the shipment status "
            "and any estimated delivery date, and tell the customer tracking "
            "details usually appear within a day."
        )

    return (
        "Nothing has shipped for this order yet. Give the payment and "
        "fulfilment status and the date it was placed, and use search_kb for "
        "the store's normal dispatch time rather than estimating one."
    )
