"""Customer data needs an email and order number that match one order; errors never expose internals."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass

from pydantic import BaseModel

from app.integrations.shopify.client import ShopifyGraphQLClient
from app.integrations.shopify.errors import ShopifyAuthError, ShopifyError, ShopifyTransientError
from app.integrations.shopify.schemas import ShopifyOrder
from app.integrations.shopify.service import (
    ShopifyConnectionService,
    ShopifyNotConnectedError,
)
from app.core.resilience import CircuitBreakerError
from app.tools.base import BaseTool, ToolContext, ToolResult

logger = logging.getLogger(__name__)


REQUIRED_IDENTIFIERS: tuple[str, ...] = ("email", "order_number")


async def resolve_client(context: ToolContext) -> ShopifyGraphQLClient:
    service = ShopifyConnectionService(context.db)
    return await service.get_active_client(context.user_id, agent_id=context.agent_id)


def shopify_error_result(exc: Exception, tool_name: str) -> ToolResult:
    if isinstance(exc, ShopifyNotConnectedError):
        message = (
            "No store is connected to this account, so live order and product "
            "data is unavailable. Use search_kb for policy questions, or "
            "escalate if the customer needs order-specific help."
        )
    elif isinstance(exc, ShopifyAuthError):
        logger.error("%s: Shopify authorization failed — token revoked or scope missing.", tool_name)
        message = (
            "The store connection is not authorized right now. Escalate to a "
            "human for anything requiring order or customer data."
        )
    elif isinstance(exc, CircuitBreakerError):
        logger.warning("%s: Shopify circuit breaker open — skipping call.", tool_name)
        message = (
            "The store is temporarily unreachable. Do not guess order details. "
            "Escalate to a human, or answer from the knowledge base if the "
            "question is about policy."
        )
    elif isinstance(exc, ShopifyTransientError):
        logger.warning("%s: Shopify transient failure: %s", tool_name, exc)
        message = (
            "The store did not respond in time. Do not guess order details. "
            "Escalate to a human if the customer needs order-specific help."
        )
    elif isinstance(exc, (ShopifyError, ValueError)):
        logger.error("%s: Shopify request failed: %s", tool_name, exc)
        message = (
            "The store lookup could not be completed. Escalate to a human for "
            "order-specific questions."
        )
    else:
        logger.exception("%s: unexpected error during Shopify lookup", tool_name)
        message = (
            "The store lookup failed unexpectedly. Escalate to a human rather "
            "than guessing."
        )

    return ToolResult(success=False, error=message, tool_name=tool_name)


def identity_required_result(missing: list[str], tool_name: str) -> ToolResult:
    field_prompts = {
        "email": "the email address used to place the order",
        "order_number": "the order number (for example #1001)",
    }
    wanted = " and ".join(field_prompts.get(f, f) for f in missing)

    logger.info("%s: identity verification required, missing=%s", tool_name, missing)

    return ToolResult(
        success=True,
        data={
            "identity_verification_required": True,
            "missing_fields": missing,
            "found": False,
            "next_step": (
                f"Call ask_clarification to ask the customer for {wanted}. Do "
                f"not look anything up, and do not confirm or deny that an "
                f"order or account exists, until both the email address and "
                f"the order number have been supplied together in one lookup."
            ),
        },
    )


def identity_unverified_result(order_number: str) -> ToolResult:
    """Same refusal for every failed match; a distinct one would confirm an order or customer exists."""
    return ToolResult(
        success=True,
        data={
            "found": False,
            "identity_verified": False,
            "next_step": (
                f"No order matching '{order_number}' was found for that email "
                f"address. Ask the customer to double-check both the order "
                f"number and the email they used at checkout. Do not speculate "
                f"about the order's status, and do not say whether the order "
                f"number or the email was the part that did not match."
            ),
        },
    )


def emails_match(left: str | None, right: str | None) -> bool:
    if not left or not right:
        return False
    return left.strip().casefold() == right.strip().casefold()


def order_names_match(left: str | None, right: str | None) -> bool:
    """Order-number equality ignoring '#': Shopify's name: search is fuzzy (1001 may return #11001)."""
    if not left or not right:
        return False
    return left.strip().lstrip("#").casefold() == right.strip().lstrip("#").casefold()


@dataclass(frozen=True)
class VerifiedIdentity:
    email: str
    order_number: str
    order: ShopifyOrder
    client: ShopifyGraphQLClient


@dataclass(frozen=True)
class IdentityDecision:
    identity: VerifiedIdentity | None = None
    refusal: ToolResult | None = None

    @property
    def released(self) -> bool:
        return self.identity is not None


async def verify_customer_identity(
    email: str,
    order_number: str,
    context: ToolContext,
    tool_name: str,
) -> IdentityDecision:
    """Both identifiers must name the same order in one call; identity is never carried across turns."""
    email = (email or "").strip().rstrip(".,;:!?")
    order_number = (order_number or "").strip()

    missing = [
        field
        for field, value in (("email", email), ("order_number", order_number))
        if not value
    ]
    if missing:
        return IdentityDecision(refusal=identity_required_result(missing, tool_name))

    try:
        client = await resolve_client(context)
        orders = await client.get_order_by_name(order_number, limit=1)
    except Exception as exc:
        return IdentityDecision(refusal=shopify_error_result(exc, tool_name))

    order = orders[0] if orders else None

    if order is None or not order_names_match(order.name, order_number):
        logger.info("%s: no order matched the supplied number — refusing.", tool_name)
        return IdentityDecision(refusal=identity_unverified_result(order_number))

    if not emails_match(order.email, email):
        logger.warning(
            "%s: identity mismatch for the supplied order number — refusing disclosure.",
            tool_name,
        )
        return IdentityDecision(refusal=identity_unverified_result(order_number))

    logger.info("%s: identity verified against order %s.", tool_name, order.name)
    return IdentityDecision(
        identity=VerifiedIdentity(
            email=email,
            order_number=order_number,
            order=order,
            client=client,
        )
    )


class ShopifyCustomerDataTool(BaseTool, ABC):
    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if "execute" in cls.__dict__:
            raise TypeError(
                f"{cls.__name__} may not override execute(): identity "
                f"verification is enforced in ShopifyCustomerDataTool.execute. "
                f"Implement execute_verified() instead."
            )

    def __init__(self) -> None:
        assert_schema_accepts_both_identifiers(self)

    async def execute(
        self,
        tool_input: BaseModel,
        context: ToolContext,
    ) -> ToolResult:
        decision = await verify_customer_identity(
            email=getattr(tool_input, "email", "") or "",
            order_number=getattr(tool_input, "order_number", "") or "",
            context=context,
            tool_name=self.name,
        )

        if not decision.released:
            return decision.refusal

        try:
            return await self.execute_verified(tool_input, context, decision.identity)
        except Exception as exc:
            return shopify_error_result(exc, self.name)

    @abstractmethod
    async def execute_verified(
        self,
        tool_input: BaseModel,
        context: ToolContext,
        identity: VerifiedIdentity,
    ) -> ToolResult:
        ...


class ShopifyPublicDataTool(BaseTool, ABC):
    """Base for tools that return only public storefront data; subclassing it waives the identity gate."""

    RETURNS_ONLY_PUBLIC_DATA = True


def assert_schema_accepts_both_identifiers(tool: BaseTool) -> None:
    declared = set(tool.input_schema.model_fields)
    absent = [f for f in REQUIRED_IDENTIFIERS if f not in declared]
    if absent:
        raise TypeError(
            f"{type(tool).__name__}.input_schema is missing the identifier "
            f"field(s) {absent}. A tool returning customer-scoped data must "
            f"accept every field in REQUIRED_IDENTIFIERS."
        )


def guard_commerce_registration(tools: list[BaseTool]) -> None:
    for tool in tools:
        if isinstance(tool, ShopifyCustomerDataTool):
            assert_schema_accepts_both_identifiers(tool)
            continue
        if isinstance(tool, ShopifyPublicDataTool):
            continue
        raise TypeError(
            f"Commerce tool '{tool.name}' ({type(tool).__name__}) subclasses "
            f"neither ShopifyCustomerDataTool (identity-gated) nor "
            f"ShopifyPublicDataTool (storefront data only). Every tool that can "
            f"reach the Shopify API must declare which one it is."
        )
