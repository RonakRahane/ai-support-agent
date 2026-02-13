from __future__ import annotations

import logging

from app.config import get_settings
from app.tools.base import BaseTool, Citation, ToolContext, ToolResult
from app.tools.clarification import AskClarificationTool
from app.tools.customer import CustomerProfileTool
from app.tools.escalation import EscalateToHumanTool
from app.tools.history import PastConversationsTool
from app.tools.kb_keyword import SearchKBKeywordTool
from app.tools.kb_search import SearchKBTool
from app.tools.registry import ToolExecutor, ToolRegistry
from app.tools.submit_answer import SubmitAnswerTool

logger = logging.getLogger(__name__)


def create_default_registry(
    enable_commerce: bool | None = None,
    enable_memory: bool | None = None,
    granted_scopes: set[str] | None = None,
) -> ToolRegistry:
    settings = get_settings()
    registry = ToolRegistry()

    # Registration order is prompt order, and models favour earlier tools: knowledge first, loop-ending tools last.
    registry.register(SearchKBTool())
    registry.register(SearchKBKeywordTool())

    memory_on = settings.AGENT_ENABLE_MEMORY if enable_memory is None else enable_memory
    if memory_on:
        registry.register(CustomerProfileTool())
        registry.register(PastConversationsTool())

    commerce_on = (
        settings.AGENT_ENABLE_COMMERCE_TOOLS if enable_commerce is None else enable_commerce
    )
    if commerce_on:
        if settings.shopify_configured or enable_commerce:
            _register_commerce_tools(registry, granted_scopes)
        else:
            logger.warning(
                "AGENT_ENABLE_COMMERCE_TOOLS is on but Shopify is not configured "
                "(needs SHOPIFY_API_KEY, SHOPIFY_API_SECRET, ENCRYPTION_KEY). "
                "Commerce tools were not registered."
            )

    registry.register(AskClarificationTool())
    registry.register(SubmitAnswerTool())
    registry.register(EscalateToHumanTool())

    logger.debug("Tool registry built with %d tools: %s", len(registry), registry.list_names())
    return registry


def _register_commerce_tools(
    registry: ToolRegistry, granted_scopes: set[str] | None = None
) -> None:
    from app.integrations.shopify.scopes import TOOL_SCOPES
    from app.tools.shopify_base import guard_commerce_registration
    from app.tools.shopify_customer import ShopifyGetCustomerTool
    from app.tools.shopify_orders import ShopifyGetOrderTool
    from app.tools.shopify_products import ShopifySearchProductsTool

    commerce_tools = [
        ShopifyGetOrderTool(),
        ShopifyGetCustomerTool(),
        ShopifySearchProductsTool(),
    ]
    guard_commerce_registration(commerce_tools)

    for tool in commerce_tools:
        needed = TOOL_SCOPES.get(tool.name, ())
        if granted_scopes is not None and not set(needed).issubset(granted_scopes):
            logger.info(
                "Not registering %s: the connected store granted %s, and this "
                "tool needs %s. Shopify does not widen a token after install, "
                "so the call could only fail.",
                tool.name, sorted(granted_scopes) or "nothing", sorted(needed),
            )
            continue
        registry.register(tool)


__all__ = [
    "BaseTool",
    "ToolContext",
    "ToolResult",
    "ToolRegistry",
    "ToolExecutor",
    "Citation",
    "create_default_registry",
]
