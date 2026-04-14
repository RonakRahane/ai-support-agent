"""These models are a field allow-list between Shopify's data and anything that reaches a model prompt."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ShopifyMoney(BaseModel):
    amount: str = "0.00"
    currency_code: str = ""

    def display(self) -> str:
        return f"{self.amount} {self.currency_code}".strip()


class ShopifyFulfillment(BaseModel):
    status: str | None = None
    display_status: str | None = None
    tracking_company: str | None = None
    tracking_number: str | None = None
    tracking_url: str | None = None
    estimated_delivery_at: str | None = None
    delivered_at: str | None = None

    def is_trackable(self) -> bool:
        return bool((self.tracking_url or "").strip())


class ShopifyLineItem(BaseModel):
    title: str = ""
    quantity: int = 0
    variant_title: str | None = None


class ShopifyOrder(BaseModel):
    id: str
    name: str = ""
    created_at: str | None = None
    financial_status: str | None = None
    fulfillment_status: str | None = None
    total_price: ShopifyMoney = Field(default_factory=ShopifyMoney)
    email: str | None = None
    line_items: list[ShopifyLineItem] = Field(default_factory=list)
    fulfillments: list[ShopifyFulfillment] = Field(default_factory=list)
    cancelled_at: str | None = None

    def primary_shipment(self) -> ShopifyFulfillment | None:
        for fulfillment in self.fulfillments:
            if fulfillment.is_trackable():
                return fulfillment
        return self.fulfillments[0] if self.fulfillments else None

    def to_support_summary(self) -> dict:
        """Whole disclosure surface of an order; each key is deliberate and an allow-list test guards it."""
        primary = self.primary_shipment()

        return {
            "order_number": self.name,
            "placed_at": self.created_at,
            "payment_status": self.financial_status,
            "fulfillment_status": self.fulfillment_status,
            "total": self.total_price.display(),
            "cancelled": bool(self.cancelled_at),
            "items": [
                {"title": li.title, "quantity": li.quantity, "variant": li.variant_title}
                for li in self.line_items
            ],
            "tracking": _shipment_summary(primary),
            "shipments": [_shipment_summary(f) for f in self.fulfillments],
        }


def _shipment_summary(fulfillment: ShopifyFulfillment | None) -> dict | None:
    if fulfillment is None:
        return None
    return {
        "status": fulfillment.status,
        "delivery_status": fulfillment.display_status,
        "carrier": fulfillment.tracking_company,
        "tracking_number": fulfillment.tracking_number,
        "url": fulfillment.tracking_url,
        "estimated_delivery": fulfillment.estimated_delivery_at,
        "delivered_at": fulfillment.delivered_at,
    }


class ShopifyCustomer(BaseModel):
    id: str
    display_name: str | None = None
    email: str | None = None
    number_of_orders: int = 0
    created_at: str | None = None

    def to_support_summary(self) -> dict:
        return {
            "name": self.display_name,
            "order_count": self.number_of_orders,
            "customer_since": self.created_at,
        }


class ShopifyProductVariant(BaseModel):
    title: str = ""
    price: ShopifyMoney = Field(default_factory=ShopifyMoney)
    available_for_sale: bool = False
    inventory_quantity: int | None = None


class ShopifyProduct(BaseModel):
    id: str
    title: str = ""
    status: str | None = None
    # On the online store (publishedAt set); None when the field was not read.
    published: bool | None = None
    description: str = ""
    total_inventory: int | None = None
    tracks_inventory: bool | None = None
    variants: list[ShopifyProductVariant] = Field(default_factory=list)

    def in_stock(self) -> bool:
        """Shopify's availableForSale, not the count: untracked stock reads 0 and "keep selling" goes negative."""
        if self.variants:
            return any(v.available_for_sale for v in self.variants)
        return bool(self.total_inventory and self.total_inventory > 0)

    def to_support_summary(self) -> dict:
        summary = {
            "title": self.title,
            "in_stock": self.in_stock(),
            "variants": [
                {
                    "title": v.title,
                    "price": v.price.display(),
                    "available": v.available_for_sale,
                }
                for v in self.variants
            ],
        }
        # A count for stock nobody tracks is a meaningless 0 the model would read as "sold out".
        if self.tracks_inventory is not False:
            summary["total_inventory"] = self.total_inventory
        if self.description:
            summary["description"] = self.description
        return summary


class ShopifyShopInfo(BaseModel):
    id: str = ""
    name: str = ""
    my_shopify_domain: str = ""
    currency_code: str = ""


class ShopifyPolicy(BaseModel):
    kind: str
    label: str
    body: str = ""
    url: str | None = None

    def has_content(self) -> bool:
        return bool((self.body or "").strip())


class ShopifyCatalogueEntry(BaseModel):
    """Product as indexed knowledge; no price or stock on purpose, as live tools read both."""

    title: str = ""
    description: str = ""
    product_type: str | None = None
    vendor: str | None = None
    tags: list[str] = Field(default_factory=list)

    def has_content(self) -> bool:
        return bool(self.title.strip() and self.description.strip())


class ShopifyCataloguePage(BaseModel):
    products: list[ShopifyCatalogueEntry] = Field(default_factory=list)
    has_next_page: bool = False
    end_cursor: str | None = None
