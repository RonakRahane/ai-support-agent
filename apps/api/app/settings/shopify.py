from __future__ import annotations

from pydantic import BaseModel


class ShopifySettings(BaseModel):
    SHOPIFY_API_KEY: str = ""
    SHOPIFY_API_SECRET: str = ""
    SHOPIFY_SCOPES: str = "read_orders,read_products,read_customers,read_legal_policies"
    SHOPIFY_API_VERSION: str = "2025-01"
    SHOPIFY_REDIRECT_URI: str = "http://localhost:8000/api/v1/shopify/callback"
    SHOPIFY_APP_URL: str = "http://localhost:3000/integrations"
    SHOPIFY_TIMEOUT_SECONDS: float = 8.0

    SHOPIFY_PRODUCT_RESULTS_DEFAULT: int = 50
    SHOPIFY_PRODUCT_RESULTS_MAX: int = 25
    SHOPIFY_ORDER_RESULTS_MAX: int = 10
    SHOPIFY_LINE_ITEMS_PER_ORDER: int = 25
    SHOPIFY_FULFILLMENTS_PER_ORDER: int = 5
    SHOPIFY_TRACKING_PER_FULFILLMENT: int = 3
    SHOPIFY_VARIANTS_PER_PRODUCT: int = 10
    SHOPIFY_PRODUCT_DESCRIPTION_CHARS: int = 500

    SHOPIFY_INGEST_POLICIES: bool = True

    SHOPIFY_INGEST_CATALOGUE: bool = False

    SHOPIFY_CATALOGUE_MAX_PRODUCTS: int = 250

    @property
    def shopify_scope_list(self) -> list[str]:
        return [scope.strip() for scope in self.SHOPIFY_SCOPES.split(",") if scope.strip()]

    @property
    def shopify_configured(self) -> bool:
        return bool(self.SHOPIFY_API_KEY and self.SHOPIFY_API_SECRET and self.ENCRYPTION_KEY)
