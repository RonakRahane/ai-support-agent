from __future__ import annotations


class ShopifyError(RuntimeError):
    """Base class for all Shopify client failures."""


class ShopifyAuthError(ShopifyError):
    """Token is invalid, revoked, or missing the required scope. Not retryable."""


class ShopifyScopeDenied(ShopifyAuthError):
    """A field refused for want of a scope; still an auth error, but distinguishable from a dead token."""


class ShopifyPolicyScopeMissing(ShopifyError):
    """Install lacks read_legal_policies. Not an auth error, which would disconnect a working store."""


class ShopifyTransientError(ShopifyError):
    """Rate limit or upstream 5xx. Retryable."""


def _classify_graphql_errors(errors: list) -> ShopifyError:
    messages = [
        str(e.get("message", "")) for e in errors if isinstance(e, dict)
    ] or ["Unknown GraphQL error"]
    combined = "; ".join(messages)
    lowered = combined.lower()

    if "throttled" in lowered or "exceeded" in lowered:
        return ShopifyTransientError(f"Shopify throttled the request: {combined}")
    if "access denied" in lowered or "not approved" in lowered or "scope" in lowered:
        return ShopifyScopeDenied(f"Shopify access denied: {combined}")
    return ShopifyError(f"Shopify GraphQL error: {combined}")
