from __future__ import annotations

from typing import Any

from app.integrations.shopify.schemas import (
    ShopifyCatalogueEntry,
    ShopifyFulfillment,
    ShopifyLineItem,
    ShopifyMoney,
    ShopifyOrder,
    ShopifyProduct,
    ShopifyProductVariant,
)


def _nodes(connection: Any) -> list[dict]:
    if connection is None:
        return []
    if isinstance(connection, list):
        return [item for item in connection if isinstance(item, dict)]
    if isinstance(connection, dict):
        if isinstance(connection.get("nodes"), list):
            return [n for n in connection["nodes"] if isinstance(n, dict)]
        if isinstance(connection.get("edges"), list):
            return [
                edge["node"]
                for edge in connection["edges"]
                if isinstance(edge, dict) and isinstance(edge.get("node"), dict)
            ]
    return []


def _parse_order(node: dict) -> ShopifyOrder:
    money = (node.get("totalPriceSet") or {}).get("shopMoney") or {}

    fulfillments: list[ShopifyFulfillment] = []
    for f in _nodes(node.get("fulfillments")):
        tracking = _nodes(f.get("trackingInfo"))
        first_tracking = tracking[0] if tracking else {}
        fulfillments.append(
            ShopifyFulfillment(
                status=f.get("status"),
                display_status=f.get("displayStatus"),
                tracking_company=first_tracking.get("company"),
                tracking_number=first_tracking.get("number"),
                tracking_url=first_tracking.get("url"),
                estimated_delivery_at=f.get("estimatedDeliveryAt"),
                delivered_at=f.get("deliveredAt"),
            )
        )

    return ShopifyOrder(
        id=node.get("id", ""),
        name=node.get("name", ""),
        created_at=node.get("createdAt"),
        financial_status=node.get("displayFinancialStatus"),
        fulfillment_status=node.get("displayFulfillmentStatus"),
        total_price=ShopifyMoney(
            amount=str(money.get("amount", "0.00")),
            currency_code=money.get("currencyCode", ""),
        ),
        email=node.get("email"),
        line_items=[
            ShopifyLineItem(
                title=li.get("title", ""),
                quantity=_as_int(li.get("quantity"), default=0),
                variant_title=li.get("variantTitle"),
            )
            for li in _nodes(node.get("lineItems"))
        ],
        fulfillments=fulfillments,
        cancelled_at=node.get("cancelledAt"),
    )


def _parse_product(node: dict) -> ShopifyProduct:
    return ShopifyProduct(
        id=node.get("id", ""),
        title=node.get("title", ""),
        status=node.get("status"),
        published=(node["publishedAt"] is not None) if "publishedAt" in node else None,
        description=str(node.get("description") or "").strip(),
        total_inventory=_as_int(node.get("totalInventory"), default=None),
        tracks_inventory=node.get("tracksInventory"),
        variants=[
            ShopifyProductVariant(
                title=v.get("title", ""),
                price=ShopifyMoney(amount=str(v.get("price", "0.00"))),
                available_for_sale=bool(v.get("availableForSale")),
                inventory_quantity=_as_int(v.get("inventoryQuantity"), default=None),
            )
            for v in _nodes(node.get("variants"))
        ],
    )


def _parse_catalogue_entry(node: dict) -> ShopifyCatalogueEntry:
    tags = node.get("tags")
    return ShopifyCatalogueEntry(
        title=str(node.get("title") or ""),
        description=str(node.get("description") or ""),
        product_type=node.get("productType") or None,
        vendor=node.get("vendor") or None,
        tags=[str(t) for t in tags if isinstance(t, str)] if isinstance(tags, list) else [],
    )


def _as_int(value: Any, default: int | None) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
