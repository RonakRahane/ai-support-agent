"""Storefront data only, so no identity check; draft and archived products are never quoted."""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from app.config import get_settings
from app.tools.base import ToolContext, ToolResult
from app.tools.shopify_base import (
    ShopifyPublicDataTool,
    resolve_client,
    shopify_error_result,
)

logger = logging.getLogger(__name__)

_NON_SELLABLE_STATUSES = {"ARCHIVED", "DRAFT"}


class ShopifyProductSearchInput(BaseModel):
    """Input for shopify_search_products."""

    query: str = Field(
        ...,
        min_length=2,
        max_length=200,
        description="Product name or keywords, e.g. 'blue running shoes'.",
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        description=(
            "How many products to return. Leave empty for the store's default; "
            "ask for more when the customer wants a list of everything that "
            "matches. The store's own maximum applies."
        ),
    )


class ShopifySearchProductsTool(ShopifyPublicDataTool):
    @property
    def name(self) -> str:
        return "shopify_search_products"

    @property
    def description(self) -> str:
        return (
            "Search the connected store's product catalogue for current price and "
            "stock availability. Use for questions like 'is the blue hoodie in "
            "stock', 'how much does X cost', or 'do you sell Y'. Returns live "
            "store data, which is more reliable than the knowledge base for "
            "pricing and stock."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return ShopifyProductSearchInput

    @property
    def timeout_seconds(self) -> int:
        return 8

    @property
    def requires_db(self) -> bool:
        return True

    async def execute(
        self,
        tool_input: BaseModel,
        context: ToolContext,
    ) -> ToolResult:
        inp: ShopifyProductSearchInput = tool_input

        settings = get_settings()
        limit = min(
            inp.limit or settings.SHOPIFY_PRODUCT_RESULTS_DEFAULT,
            settings.SHOPIFY_PRODUCT_RESULTS_MAX,
        )
        try:
            client = await resolve_client(context)
            # Over-fetch slightly so filtering out draft and archived products still leaves limit results.
            products = await client.search_products(inp.query, limit=limit + 2)
        except Exception as exc:
            return shopify_error_result(exc, self.name)

        sellable = [
            p for p in products
            if (p.status or "").upper() not in _NON_SELLABLE_STATUSES
        ]
        sellable = (await _listed_on_the_store(client, sellable))[:limit]

        if not sellable:
            logger.info("shopify_search_products: no sellable match for '%s'", inp.query)
            return ToolResult(
                success=True,
                data={
                    "found": False,
                    "query": inp.query,
                    "products": [],
                    "next_step": (
                        "No matching product is available in the store. Ask the "
                        "customer for the exact product name, or check the "
                        "knowledge base. Do not state that a product exists or "
                        "quote a price you have not seen."
                    ),
                },
            )

        logger.info(
            "shopify_search_products: %d sellable result(s) for '%s'",
            len(sellable), inp.query,
        )

        return ToolResult(
            success=True,
            data={
                "found": True,
                "query": inp.query,
                "products": [p.to_support_summary() for p in sellable],
            },
        )


async def _listed_on_the_store(client, products: list) -> list:
    """Drops products a shopper cannot buy on the online store (if it has one); a failed probe leaves them out."""
    if not any(p.published is False for p in products):
        return products
    try:
        if not await client.sells_on_online_store():
            return products
    except Exception as exc:  # noqa: BLE001 - never offer what may not be for sale
        logger.warning("shopify_search_products: online store probe failed (%s); unpublished products left out.", exc)
    return [p for p in products if p.published is not False]
