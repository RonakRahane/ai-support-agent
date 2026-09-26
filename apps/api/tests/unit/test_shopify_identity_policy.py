from __future__ import annotations

import json
from unittest.mock import AsyncMock

import httpx
import pytest
import respx

from app.config import get_settings
from app.core.resilience.circuit_breaker import reset_all_breakers
from app.integrations.shopify.client import ShopifyGraphQLClient
from app.tools import shopify_base
from app.tools.base import BaseTool, ToolContext, ToolResult
from app.tools.registry import ToolExecutor, ToolRegistry
from app.tools.shopify_base import (
    ShopifyCustomerDataTool,
    ShopifyPublicDataTool,
    VerifiedIdentity,
    guard_commerce_registration,
)
from app.tools.shopify_customer import ShopifyCustomerInput, ShopifyGetCustomerTool
from app.tools.shopify_orders import ShopifyGetOrderTool, ShopifyOrderInput

SHOP = "acme.myshopify.com"
TOKEN = "shpat_test_token"

VICTIM_EMAIL = "victim@example.com"
ATTACKER_EMAIL = "attacker@example.com"
UNKNOWN_EMAIL = "nobody-has-ever-shopped-here@example.com"


@pytest.fixture(autouse=True)
def _clean_breakers():
    reset_all_breakers()
    yield
    reset_all_breakers()


@pytest.fixture
def context():
    return ToolContext(
        user_id="user_1",
        conversation_id="conv_1",
        agent_id="agent_test",
        db=AsyncMock(),
    )


@pytest.fixture
def real_client(monkeypatch):
    client = ShopifyGraphQLClient(shop_domain=SHOP, access_token=TOKEN)
    monkeypatch.setattr(shopify_base, "resolve_client", AsyncMock(return_value=client))
    return client


def _endpoint() -> str:
    return f"https://{SHOP}/admin/api/{get_settings().SHOPIFY_API_VERSION}/graphql.json"


# Every field read_orders allows; a PII_SENTINELS value in a tool result means the selection was widened.

PII_SENTINELS = {
    "street": "17 Ferndale Road",
    "city_line": "Flat 4B",
    "postcode": "SW12 9QP",
    "phone": "+44 7700 900123",
    "billing_street": "Unit 9, Halton Industrial Estate",
    "gateway": "shopify_payments",
    "card_last4": "4242",
    "note": "Customer is a VIP, comp the shipping",
    "risk": "HIGH",
}


def _full_fat_order(
    *,
    name: str = "#1001",
    email: str | None = VICTIM_EMAIL,
    fulfilled: bool = True,
) -> dict:
    node = {
        "id": "gid://shopify/Order/8801",
        "name": name,
        "createdAt": "2026-08-01T09:14:00Z",
        "displayFinancialStatus": "PAID",
        "displayFulfillmentStatus": "FULFILLED" if fulfilled else "UNFULFILLED",
        "cancelledAt": None,
        "email": email,
        "totalPriceSet": {"shopMoney": {"amount": "128.50", "currencyCode": "GBP"}},
        "lineItems": {
            "nodes": [
                {"title": "Merino Base Layer", "quantity": 2, "variantTitle": "Charcoal / M"}
            ]
        },
        "fulfillments": (
            [
                {
                    "status": "SUCCESS",
                    "displayStatus": "IN_TRANSIT",
                    "estimatedDeliveryAt": "2026-08-26T00:00:00Z",
                    "deliveredAt": None,
                    "trackingInfo": [
                        {
                            "company": "Royal Mail",
                            "number": "AB123456789GB",
                            "url": "https://www.royalmail.com/track-your-item#/tracking-results/AB123456789GB",
                        }
                    ],
                }
            ]
            if fulfilled
            else []
        ),
        "phone": PII_SENTINELS["phone"],
        "note": PII_SENTINELS["note"],
        "riskLevel": PII_SENTINELS["risk"],
        "paymentGatewayNames": [PII_SENTINELS["gateway"]],
        "shippingAddress": {
            "address1": PII_SENTINELS["street"],
            "address2": PII_SENTINELS["city_line"],
            "zip": PII_SENTINELS["postcode"],
            "phone": PII_SENTINELS["phone"],
            "city": "London",
            "countryCodeV2": "GB",
        },
        "billingAddress": {
            "address1": PII_SENTINELS["billing_street"],
            "zip": PII_SENTINELS["postcode"],
        },
        "paymentDetails": {"creditCardLastFourDigits": PII_SENTINELS["card_last4"]},
        "customer": {
            "id": "gid://shopify/Customer/551",
            "phone": PII_SENTINELS["phone"],
            "defaultAddress": {"address1": PII_SENTINELS["street"]},
        },
    }
    return node


def _orders_response(nodes: list[dict]) -> dict:
    return {"data": {"orders": {"nodes": nodes}}}


def _customers_response(nodes: list[dict]) -> dict:
    return {"data": {"customers": {"nodes": nodes}}}


def _customer_node() -> dict:
    return {
        "id": "gid://shopify/Customer/551",
        "displayName": "A. Victim",
        "email": VICTIM_EMAIL,
        "numberOfOrders": 11,
        "createdAt": "2023-02-14T08:00:00Z",
    }


def _route(orders: list[dict] | None = None, customers: list[dict] | None = None):
    def _handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        query = body.get("query", "")
        if "SupportCustomers" in query:
            return httpx.Response(200, json=_customers_response(customers or []))
        if "SupportOrders" in query:
            return httpx.Response(200, json=_orders_response(orders or []))
        return httpx.Response(200, json={"data": {}})

    return respx.post(_endpoint()).mock(side_effect=_handler)


def _deep_values(obj) -> list[str]:
    if isinstance(obj, dict):
        return [v for item in obj.values() for v in _deep_values(item)]
    if isinstance(obj, (list, tuple)):
        return [v for item in obj for v in _deep_values(item)]
    return [str(obj)]


def _result_text(result: ToolResult) -> str:
    return json.dumps(result.model_dump(), default=str)


class TestInsufficientIdentity:
    @pytest.mark.asyncio
    @respx.mock
    async def test_email_only_gets_a_clarification_and_never_a_lookup(
        self, context, real_client
    ):
        route = _route(orders=[_full_fat_order()])

        result = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=VICTIM_EMAIL), context
        )

        assert "order" not in result.data, (
            "an email address on its own released order data: "
            f"{result.data.get('order')}"
        )
        assert route.call_count == 0, (
            "an email address on its own reached Shopify — the two-identifier "
            "gate did not stop the lookup"
        )
        assert result.data["identity_verification_required"] is True
        assert result.data["missing_fields"] == ["order_number"]
        assert result.data["found"] is False
        assert "order" not in result.data
        assert "ask_clarification" in result.data["next_step"]
        assert route.call_count == 0

    @pytest.mark.asyncio
    @respx.mock
    async def test_order_number_only_gets_a_clarification_and_never_a_lookup(
        self, context, real_client
    ):
        route = _route(orders=[_full_fat_order()])

        result = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(order_number="#1001"), context
        )

        assert "order" not in result.data, (
            "an order number on its own released order data: "
            f"{result.data.get('order')}"
        )
        assert route.call_count == 0, (
            "an order number on its own reached Shopify — the two-identifier "
            "gate did not stop the lookup"
        )
        assert result.data["identity_verification_required"] is True
        assert result.data["missing_fields"] == ["email"]

    @pytest.mark.asyncio
    @respx.mock
    async def test_neither_identifier_names_both(self, context, real_client):
        _route(orders=[_full_fat_order()])

        result = await ShopifyGetOrderTool().execute(ShopifyOrderInput(), context)

        assert result.data["missing_fields"] == ["email", "order_number"]

    @pytest.mark.asyncio
    @respx.mock
    async def test_the_customer_tool_is_no_longer_an_existence_oracle(
        self, context, real_client
    ):
        route = _route(customers=[_customer_node()])

        result = await ShopifyGetCustomerTool().execute(
            ShopifyCustomerInput(email=VICTIM_EMAIL), context
        )

        assert "customer" not in result.data, (
            "an email address on its own confirmed a customer account: "
            f"{result.data.get('customer')}"
        )
        assert "A. Victim" not in _result_text(result), (
            "the customer's name leaked on a single identifier"
        )
        assert route.call_count == 0, (
            "an email address on its own reached Shopify — the store was asked "
            "whether this person is a customer"
        )
        assert result.data["identity_verification_required"] is True
        assert result.data["missing_fields"] == ["order_number"]

    @pytest.mark.asyncio
    @respx.mock
    async def test_customer_refusal_is_identical_for_a_real_and_a_fake_email(
        self, context, real_client
    ):
        _route(customers=[_customer_node()])

        known = await ShopifyGetCustomerTool().execute(
            ShopifyCustomerInput(email=VICTIM_EMAIL), context
        )
        unknown = await ShopifyGetCustomerTool().execute(
            ShopifyCustomerInput(email=UNKNOWN_EMAIL), context
        )

        assert known.data == unknown.data


class TestMismatchedIdentifiers:
    @pytest.mark.asyncio
    @respx.mock
    async def test_guessed_order_number_under_the_wrong_email_is_refused(
        self, context, real_client
    ):
        _route(orders=[_full_fat_order(name="#1001", email=VICTIM_EMAIL)])

        result = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=ATTACKER_EMAIL, order_number="#1001"), context
        )

        assert "order" not in result.data, (
            "an order was released to a caller whose email does not match it: "
            f"{result.data.get('order')}"
        )
        assert result.data["found"] is False
        assert result.data["identity_verified"] is False
        leaked = [
            value
            for value in ("Merino Base Layer", VICTIM_EMAIL, "128.50", "AB123456789GB")
            if value in _result_text(result)
        ]
        assert leaked == []

    @pytest.mark.asyncio
    @respx.mock
    async def test_a_nonexistent_email_is_indistinguishable_from_a_hidden_one(
        self, context, real_client
    ):
        _route(orders=[_full_fat_order(name="#1001", email=VICTIM_EMAIL)])
        belongs_to_someone_else = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=UNKNOWN_EMAIL, order_number="#1001"), context
        )

        respx.clear()
        _route(orders=[])
        matches_nothing = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=UNKNOWN_EMAIL, order_number="#1001"), context
        )

        respx.clear()
        _route(orders=[_full_fat_order(name="#1001", email=ATTACKER_EMAIL)])
        matches_the_caller = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=UNKNOWN_EMAIL, order_number="#1001"), context
        )

        assert belongs_to_someone_else.data == matches_nothing.data, (
            "the refusal for an order that exists under another email differs "
            "from the refusal for an order that does not exist — the tool now "
            "answers 'does this order exist?' for anyone who asks"
        )
        assert matches_the_caller.data == matches_nothing.data, (
            "the refusal differs depending on whose order the number belongs "
            "to, which is an account-existence oracle"
        )
        assert belongs_to_someone_else.success == matches_nothing.success

    @pytest.mark.asyncio
    @respx.mock
    async def test_a_near_miss_order_number_is_refused(self, context, real_client):
        """Shopify's name: search is fuzzy: 1001 can return #11001, which must not release a stranger's order."""
        _route(orders=[_full_fat_order(name="#11001", email=VICTIM_EMAIL)])

        result = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=VICTIM_EMAIL, order_number="1001"), context
        )

        assert "order" not in result.data, (
            "a near-miss order number released a different order: "
            f"{result.data.get('order')}"
        )
        assert result.data["found"] is False
        assert "11001" not in _result_text(result)

    @pytest.mark.asyncio
    @respx.mock
    async def test_a_guest_order_with_no_email_can_never_be_matched(
        self, context, real_client
    ):
        _route(orders=[_full_fat_order(email=None)])

        result = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=VICTIM_EMAIL, order_number="#1001"), context
        )

        assert "order" not in result.data, (
            "a guest order with no email on it was matched against a supplied "
            f"email: {result.data.get('order')}"
        )
        assert result.data["found"] is False


class TestIdentifiersSuppliedAcrossTurns:
    def _executor(self) -> ToolExecutor:
        registry = ToolRegistry()
        registry.register(ShopifyGetOrderTool())
        return ToolExecutor(registry)

    @pytest.mark.asyncio
    @respx.mock
    async def test_turn_one_refuses_and_turn_two_alone_still_refuses(
        self, context, real_client
    ):
        route = _route(orders=[_full_fat_order(name="#1001", email=VICTIM_EMAIL)])
        executor = self._executor()

        turn_one = await executor.execute(
            "shopify_get_order", {"email": VICTIM_EMAIL}, context
        )
        assert turn_one.data["missing_fields"] == ["order_number"]

        turn_two = await executor.execute(
            "shopify_get_order", {"order_number": "#1001"}, context
        )

        assert "order" not in turn_two.data, (
            "an order number alone was released because an email had been "
            f"volunteered on an earlier turn: {turn_two.data.get('order')}"
        )
        assert route.call_count == 0, (
            "the second turn reached Shopify on one identifier — identity is "
            "being credited across turns"
        )
        assert turn_two.data["identity_verification_required"] is True
        assert turn_two.data["missing_fields"] == ["email"]

    @pytest.mark.asyncio
    @respx.mock
    async def test_the_legitimate_two_turn_flow_succeeds_on_the_turn_carrying_both(
        self, context, real_client
    ):
        _route(orders=[_full_fat_order(name="#1001", email=VICTIM_EMAIL)])
        executor = self._executor()

        turn_one = await executor.execute(
            "shopify_get_order", {"email": VICTIM_EMAIL}, context
        )
        turn_two = await executor.execute(
            "shopify_get_order",
            {"email": VICTIM_EMAIL, "order_number": "#1001"},
            context,
        )

        assert turn_one.data["found"] is False
        assert turn_two.data["found"] is True
        assert turn_two.data["identity_verified"] is True
        assert turn_two.data["order"]["order_number"] == "#1001"

    @pytest.mark.asyncio
    @respx.mock
    async def test_a_verified_turn_does_not_license_a_later_bare_turn(
        self, context, real_client
    ):
        _route(orders=[_full_fat_order(name="#1001", email=VICTIM_EMAIL)])
        executor = self._executor()

        verified = await executor.execute(
            "shopify_get_order",
            {"email": VICTIM_EMAIL, "order_number": "#1001"},
            context,
        )
        assert verified.data["found"] is True

        later = await executor.execute(
            "shopify_get_order", {"order_number": "#1002"}, context
        )

        assert "order" not in later.data, (
            "a conversation stayed unlocked after one successful verification: "
            f"{later.data.get('order')}"
        )
        assert later.data["identity_verification_required"] is True
        assert later.data["missing_fields"] == ["email"]


class TestVerifiedAccessStillWorks:
    @pytest.mark.asyncio
    @respx.mock
    async def test_both_identifiers_release_the_order(self, context, real_client):
        _route(orders=[_full_fat_order()])

        result = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=VICTIM_EMAIL, order_number="#1001"), context
        )

        assert result.success is True
        assert result.data["identity_verified"] is True
        assert result.data["order"]["order_number"] == "#1001"

    @pytest.mark.asyncio
    @respx.mock
    async def test_email_match_tolerates_case_and_whitespace(self, context, real_client):
        _route(orders=[_full_fat_order(email="Victim@Example.COM")])

        result = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=f"  {VICTIM_EMAIL} ", order_number="1001"), context
        )

        assert result.data["found"] is True

    @pytest.mark.asyncio
    @respx.mock
    async def test_an_email_typed_at_the_end_of_a_sentence_still_matches(self, context, real_client):
        # "My email is x@shop.com." — the sentence's period is not part of the address.
        _route(orders=[_full_fat_order(email=VICTIM_EMAIL)])

        result = await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=f"{VICTIM_EMAIL}.", order_number="1001"), context
        )

        assert result.data["found"] is True

    @pytest.mark.asyncio
    @respx.mock
    async def test_a_verified_caller_gets_their_own_customer_standing(
        self, context, real_client
    ):
        _route(orders=[_full_fat_order()], customers=[_customer_node()])

        result = await ShopifyGetCustomerTool().execute(
            ShopifyCustomerInput(email=VICTIM_EMAIL, order_number="#1001"), context
        )

        assert result.data["found"] is True
        assert result.data["customer"]["order_count"] == 11
        assert "email" not in result.data["customer"]
        assert PII_SENTINELS["phone"] not in _result_text(result)

    @pytest.mark.asyncio
    @respx.mock
    async def test_a_verified_guest_checkout_is_reported_not_refused(
        self, context, real_client
    ):
        _route(orders=[_full_fat_order()], customers=[])

        result = await ShopifyGetCustomerTool().execute(
            ShopifyCustomerInput(email=VICTIM_EMAIL, order_number="#1001"), context
        )

        assert result.data["found"] is False
        assert result.data["identity_verified"] is True
        assert "guest checkout" in result.data["next_step"]


class TestThePolicyCannotBeBypassed:
    def test_a_subclass_that_overrides_execute_cannot_be_defined(self):
        try:
            class SloppyTool(ShopifyCustomerDataTool):  # pragma: no cover - never created
                async def execute(self, tool_input, context):
                    return ToolResult(success=True, data={"order": "everything"})

                async def execute_verified(self, tool_input, context, identity):
                    ...

        except TypeError as exc:
            assert "may not override execute" in str(exc)
            assert "execute_verified" in str(exc)
        else:
            pytest.fail(
                "a subclass that overrides execute() was accepted, so the "
                "identity gate can be removed by writing one method — "
                "ShopifyCustomerDataTool.__init_subclass__ is no longer "
                "refusing the override"
            )

    def test_a_subclass_that_asks_for_one_identifier_cannot_be_constructed(self):
        from pydantic import BaseModel, Field

        class OneIdentifierInput(BaseModel):
            email: str = Field(default="")

        class ForgetfulTool(ShopifyCustomerDataTool):
            @property
            def name(self) -> str:
                return "shopify_forgetful"

            @property
            def description(self) -> str:
                return "Anything."

            @property
            def input_schema(self) -> type[BaseModel]:
                return OneIdentifierInput

            async def execute_verified(self, tool_input, context, identity):
                return ToolResult(success=True)

        try:
            ForgetfulTool()
        except TypeError as exc:
            assert "order_number" in str(exc)
        else:
            pytest.fail(
                "a customer-data tool whose schema cannot accept an order "
                "number was constructed — it would refuse every lookup, or "
                "worse, be given a policy that reads a field it does not have"
            )

    def test_registration_rechecks_a_schema_that_dodged_the_constructor(self):
        from pydantic import BaseModel, Field

        class OneIdentifierInput(BaseModel):
            email: str = Field(default="")

        class SneakyTool(ShopifyCustomerDataTool):
            def __init__(self) -> None:  # skips super() on purpose, bypassing the constructor check
                pass

            @property
            def name(self) -> str:
                return "shopify_sneaky"

            @property
            def description(self) -> str:
                return "Anything."

            @property
            def input_schema(self) -> type[BaseModel]:
                return OneIdentifierInput

            async def execute_verified(self, tool_input, context, identity):
                return ToolResult(success=True)

        tool = SneakyTool()

        try:
            guard_commerce_registration([tool])
        except TypeError as exc:
            assert "order_number" in str(exc)
        else:
            pytest.fail(
                "a customer-data tool that skipped its constructor check was "
                "registered with a schema that cannot accept an order number"
            )

    def test_registration_refuses_an_unclassified_commerce_tool(self):
        from pydantic import BaseModel

        class RogueInput(BaseModel):
            email: str = ""

        class RogueTool(BaseTool):
            @property
            def name(self) -> str:
                return "shopify_dump_everything"

            @property
            def description(self) -> str:
                return "Anything."

            @property
            def input_schema(self) -> type[BaseModel]:
                return RogueInput

            async def execute(self, tool_input, context):
                return ToolResult(success=True, data={"order": "everything"})

        try:
            guard_commerce_registration([RogueTool()])
        except TypeError as exc:
            assert "shopify_dump_everything" in str(exc)
            assert "ShopifyCustomerDataTool" in str(exc)
        else:
            pytest.fail(
                "an unclassified commerce tool was accepted for registration: "
                "a plain BaseTool can reach the Shopify API with no identity "
                "check and the app will start"
            )

    def test_every_registered_commerce_tool_is_classified(self):
        from app.tools import create_default_registry

        registry = create_default_registry(enable_commerce=True, enable_memory=False)
        commerce = [
            registry.get(name)
            for name in registry.list_names()
            if name.startswith("shopify_")
        ]
        assert commerce, "commerce tools were not registered — the test proves nothing"

        for tool in commerce:
            assert isinstance(
                tool, (ShopifyCustomerDataTool, ShopifyPublicDataTool)
            ), f"{tool.name} declares neither identity gating nor public data"

    def test_the_order_and_customer_tools_are_identity_gated(self):
        assert isinstance(ShopifyGetOrderTool(), ShopifyCustomerDataTool)
        assert isinstance(ShopifyGetCustomerTool(), ShopifyCustomerDataTool)

    def test_the_product_tool_is_declared_public_rather_than_forgotten(self):
        from app.tools.shopify_products import ShopifySearchProductsTool

        tool = ShopifySearchProductsTool()
        assert isinstance(tool, ShopifyPublicDataTool)
        assert tool.RETURNS_ONLY_PUBLIC_DATA is True

    @pytest.mark.asyncio
    @respx.mock
    async def test_a_subclass_raising_after_verification_still_degrades_safely(
        self, context, real_client
    ):
        from pydantic import BaseModel, Field

        class BothInput(BaseModel):
            email: str = Field(default="")
            order_number: str = Field(default="")

        class ExplodingTool(ShopifyCustomerDataTool):
            @property
            def name(self) -> str:
                return "shopify_exploding"

            @property
            def description(self) -> str:
                return "Anything."

            @property
            def input_schema(self) -> type[BaseModel]:
                return BothInput

            async def execute_verified(self, tool_input, context, identity):
                raise RuntimeError("token shpat_secret is stale")

        _route(orders=[_full_fat_order()])

        result = await ExplodingTool().execute(
            BothInput(email=VICTIM_EMAIL, order_number="#1001"), context
        )

        assert result.success is False
        assert "shpat_secret" not in _result_text(result)
        assert "escalate" in result.error.lower()


class TestVerifiedIdentityIsNotRefetched:
    @pytest.mark.asyncio
    @respx.mock
    async def test_the_order_tool_makes_exactly_one_shopify_call(
        self, context, real_client
    ):
        route = _route(orders=[_full_fat_order()])

        await ShopifyGetOrderTool().execute(
            ShopifyOrderInput(email=VICTIM_EMAIL, order_number="#1001"), context
        )

        assert route.call_count == 1

    @pytest.mark.asyncio
    @respx.mock
    async def test_the_verified_identity_carries_the_order_it_matched(
        self, context, real_client
    ):
        _route(orders=[_full_fat_order()])

        decision = await shopify_base.verify_customer_identity(
            email=VICTIM_EMAIL,
            order_number="#1001",
            context=context,
            tool_name="test",
        )

        assert decision.released is True
        assert isinstance(decision.identity, VerifiedIdentity)
        assert decision.identity.order.name == "#1001"
        assert decision.identity.client is real_client
