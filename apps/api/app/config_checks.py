from __future__ import annotations

import ipaddress
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from app.config import Settings

_PROVIDER_KEY_FIELD = {
    "openai": "OPENAI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}

_DEV_DATABASE_MARKER = "support_agent:support_agent_dev"


def _names_this_machine(url: str) -> bool:
    candidate = (url or "").strip()
    if "://" not in candidate:
        candidate = "//" + candidate
    try:
        host = urlsplit(candidate).hostname
    except ValueError:
        return False
    if not host:
        return False
    host = host.rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    mapped = getattr(address, "ipv4_mapped", None)
    if mapped is not None:
        address = mapped
    return address.is_loopback or address.is_unspecified


def _production_config_problems(settings: Settings) -> list[str]:
    problems: list[str] = []

    if settings.DEV_AUTH_BYPASS:
        problems.append(
            "DEV_AUTH_BYPASS is set. It disables authentication and widens every "
            "agent's widget origin allowlist, and it must never be present on a "
            "production process."
        )

    if not settings.ENCRYPTION_KEY:
        problems.append(
            "ENCRYPTION_KEY is unset. It signs widget session tokens and encrypts "
            "integration credentials at rest, so without it every widget handshake "
            "returns 503 — a failure that reaches a merchant's customers instead of "
            "this deploy."
        )
    elif not _is_fernet_key(settings.ENCRYPTION_KEY):
        problems.append(
            "ENCRYPTION_KEY is not a valid Fernet key (32 url-safe base64 bytes). Widget "
            "sessions would work and every Shopify connection would fail at the callback. "
            'Generate one: python -c "from cryptography.fernet import Fernet; '
            'print(Fernet.generate_key().decode())"'
        )

    if not settings.CLERK_ISSUER:
        problems.append(
            "CLERK_ISSUER is unset. Token verification has no issuer to check against, "
            "so the dashboard cannot authenticate anyone."
        )

    if not settings.CLERK_WEBHOOK_SECRET:
        problems.append(
            "CLERK_WEBHOOK_SECRET is unset. Every Clerk delivery would be refused, "
            "so accounts are created with a placeholder address instead of the "
            "real one, PLATFORM_ADMIN_EMAILS never grants a role, and a user "
            "deleted in Clerk keeps every conversation and document here. Set it "
            "to the signing secret of the Clerk webhook endpoint."
        )

    origins = settings.cors_origin_list
    if not origins:
        problems.append("CORS_ORIGINS is empty. Set the explicit list of dashboard origins.")
    elif "*" in origins:
        problems.append(
            "CORS_ORIGINS is '*'. A wildcard lets any site on the internet make "
            "browser requests to this API; set the explicit list of origins that "
            "should be able to. (The widget does not need this — it is allowed by "
            "the per-agent origin allowlist, not by CORS.)"
        )

    provider = settings.LLM_PROVIDER.strip().casefold()
    key_field = _PROVIDER_KEY_FIELD.get(provider)
    if key_field and not getattr(settings, key_field):
        problems.append(
            f"{key_field} is unset while LLM_PROVIDER selects that provider. "
            f"Every answer would fail at the first model call."
        )

    if not settings.COHERE_API_KEY:
        problems.append(
            "COHERE_API_KEY is unset. Cohere is the only embedding and rerank "
            "provider, so no uploaded document could be indexed and every question "
            "would lose dense retrieval and reranking — the agent keeps answering "
            "from keyword search and escalates most questions. Set a production "
            "Cohere key (not a trial key: those stop at 1,000 calls a month)."
        )

    if _DEV_DATABASE_MARKER in settings.DATABASE_URL:
        problems.append(
            "DATABASE_URL still carries the development credentials from "
            ".env.example. The environment variable was never set."
        )

    if not settings.REDIS_URL.strip() or _names_this_machine(settings.REDIS_URL):
        problems.append(
            "REDIS_URL is empty or points at localhost (the development default). "
            "Inside a container that is the container itself: the rate limiter "
            "would fail open and meter nothing, caching would stop, conversation "
            "memory would shrink to one process, Shopify installs could not store "
            "their OAuth state, and the API and worker would not share a job queue. "
            "Set it to the shared Redis, e.g. redis://redis:6379/0."
        )

    if settings.SHOPIFY_API_KEY and (
        _names_this_machine(settings.SHOPIFY_REDIRECT_URI) or _names_this_machine(settings.SHOPIFY_APP_URL)
    ):
        problems.append(
            "SHOPIFY_API_KEY is set but SHOPIFY_REDIRECT_URI or SHOPIFY_APP_URL points at "
            "localhost (the development default). Set them to the public API callback "
            "(https://api.example.com/api/v1/shopify/callback) and the dashboard's "
            "integrations page."
        )

    if settings.AGENT_ENABLE_COMMERCE_TOOLS and not settings.shopify_configured:
        problems.append(
            "AGENT_ENABLE_COMMERCE_TOOLS is on but SHOPIFY_API_KEY, SHOPIFY_API_SECRET "
            "or ENCRYPTION_KEY is missing. The commerce tools would be advertised to "
            "the model and fail on use."
        )

    backend = (settings.STORAGE_BACKEND or "local").strip().casefold()
    if backend == "local":
        problems.append(
            "STORAGE_BACKEND is 'local'. Uploaded originals would be written to one "
            "container's filesystem, so a second API replica cannot read what the "
            "first stored, a worker in its own container finds nothing to extract, "
            "and every original is lost when the container is replaced — taking "
            "re-index and any future re-parse of the corpus with it. Set "
            "STORAGE_BACKEND=s3."
        )
    elif backend == "s3" and not settings.STORAGE_S3_BUCKET:
        problems.append(
            "STORAGE_BACKEND is 's3' but STORAGE_S3_BUCKET is unset. Every upload "
            "would be refused at the point the original is stored."
        )
    elif backend not in ("local", "s3"):
        problems.append(
            "STORAGE_BACKEND names a backend that does not exist. Use 'local' or 's3'."
        )

    if settings.BILLING_ENABLED:
        if not settings.POLAR_API_KEY:
            problems.append("BILLING_ENABLED is on but POLAR_API_KEY is unset — checkout cannot start.")
        if not settings.POLAR_WEBHOOK_SECRET:
            problems.append(
                "BILLING_ENABLED is on but POLAR_WEBHOOK_SECRET is unset. Webhook "
                "signatures cannot be verified, so a paid subscription would never "
                "be recorded."
            )
        if _names_this_machine(settings.POLAR_SUCCESS_URL):
            problems.append(
                "BILLING_ENABLED is on but POLAR_SUCCESS_URL points at localhost (the "
                "development default). Polar sends the merchant's browser there the "
                "moment they have paid, so every successful checkout would end on a "
                "page that does not load. Set it to the dashboard's public billing "
                "page, e.g. https://app.example.com/billing?checkout=success."
            )

    return problems


def _is_fernet_key(key: str) -> bool:
    try:
        from cryptography.fernet import Fernet

        Fernet(key.encode() if isinstance(key, str) else key)
        return True
    except Exception:  # noqa: BLE001 - any failure means "not a usable key"
        return False


def _production_config_warnings(settings: Settings) -> list[str]:
    warnings: list[str] = []
    if not settings.CLERK_AUDIENCE.strip():
        warnings.append(
            "CLERK_AUDIENCE is unset, so dashboard JWTs are accepted without an "
            "audience check. On a Clerk instance shared with other apps, set it to "
            "this app's audience so a token minted for another audience on the same "
            "issuer is not accepted."
        )
    if settings.RATE_LIMIT_ENABLED and settings.RATE_LIMIT_TRUSTED_PROXY_HOPS <= 0:
        warnings.append(
            "RATE_LIMIT_TRUSTED_PROXY_HOPS is 0, so per-IP rate limits key on the "
            "connecting address. Behind a proxy or load balancer that is the proxy, and "
            "every visitor shares one limit. Set it to the number of proxies that append "
            "to X-Forwarded-For (1 behind Caddy or a single load balancer)."
        )
    return warnings
