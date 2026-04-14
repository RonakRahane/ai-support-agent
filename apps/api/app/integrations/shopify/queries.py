"""Each field list is a privacy or freshness boundary."""

from __future__ import annotations

# The order fields are the privacy boundary: addresses, phone, payment, note and risk are never requested.
# test_shopify_order_answer.py fails on any field added here.

_ORDER_FIELDS = """
  id
  name
  createdAt
  displayFinancialStatus
  displayFulfillmentStatus
  cancelledAt
  email
  totalPriceSet { shopMoney { amount currencyCode } }
  lineItems(first: $lineItems) { nodes { title quantity variantTitle } }
  fulfillments(first: $fulfillments) {
    status
    displayStatus
    estimatedDeliveryAt
    deliveredAt
    trackingInfo(first: $tracking) { company number url }
  }
"""

ORDERS_QUERY = f"""
query SupportOrders($search: String!, $first: Int!, $lineItems: Int!, $fulfillments: Int!, $tracking: Int!) {{
  orders(first: $first, query: $search, sortKey: CREATED_AT, reverse: true) {{
    nodes {{ {_ORDER_FIELDS} }}
  }}
}}
"""

CUSTOMERS_QUERY = """
query SupportCustomers($search: String!, $first: Int!) {
  customers(first: $first, query: $search) {
    nodes { id displayName email numberOfOrders createdAt }
  }
}
"""

PRODUCTS_QUERY = """
query SupportProducts($search: String!, $first: Int!, $variants: Int!, $descriptionChars: Int!) {
  products(first: $first, query: $search) {
    nodes {
      id
      title
      status
      publishedAt
      description(truncateAt: $descriptionChars)
      totalInventory
      tracksInventory
      variants(first: $variants) {
        nodes { title price availableForSale inventoryQuantity }
      }
    }
  }
}
"""

# One product published to the online store is enough to know the store sells there; a headless store has none.
ONLINE_STORE_PROBE_QUERY = """
query OnlineStoreProbe {
  products(first: 1, query: "status:active AND published_status:published") {
    nodes { id }
  }
}
"""

SHOP_QUERY = """
query ShopInfo {
  shop { id name myshopifyDomain currencyCode }
}
"""


# Policies come from shop.shopPolicies; the pinned API version has no refundPolicy-style fields on Shop.
# Needs read_legal_policies; unknown policy types are ignored, not guessed.

POLICIES_QUERY = """
query StorePolicies {
  shop {
    shopPolicies { type body url }
  }
}
"""

POLICY_TYPES: tuple[tuple[str, str, str], ...] = (
    ("refund", "REFUND_POLICY", "Refund policy"),
    ("shipping", "SHIPPING_POLICY", "Shipping policy"),
    ("privacy", "PRIVACY_POLICY", "Privacy policy"),
    ("terms", "TERMS_OF_SERVICE", "Terms of service"),
)

# No price, stock or variants: an indexed chunk would quote stale values, while shopify_search_products reads them live.
# status:active keeps draft and archived products out.
CATALOGUE_QUERY = """
query StoreCatalogue($first: Int!, $after: String) {
  products(first: $first, after: $after, query: "status:active", sortKey: TITLE) {
    pageInfo { hasNextPage endCursor }
    nodes {
      title
      description
      productType
      vendor
      tags
    }
  }
}
"""

MAX_PAGE_SIZE = 250
