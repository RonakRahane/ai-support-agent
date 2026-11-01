import logging
import time

import httpx
import openai
from openai import AsyncOpenAI, OpenAI

from app.config import get_settings

logger = logging.getLogger(__name__)


PROVIDERS = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "key_field": "OPENAI_API_KEY",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "key_field": "OPENROUTER_API_KEY",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_field": "GEMINI_API_KEY",
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "key_field": None,
    },
    "anthropic": {
        "base_url": None,
        "key_field": "ANTHROPIC_API_KEY",
    },
}

def _base_url(provider: str, settings) -> str | None:
    if provider == "openrouter":
        return (settings.OPENROUTER_BASE_URL or "").strip() or PROVIDERS["openrouter"]["base_url"]
    return PROVIDERS[provider]["base_url"]


_client = None
def provider_http_limits() -> httpx.Limits:
    return httpx.Limits(
        max_connections=1000,
        max_keepalive_connections=100,
        keepalive_expiry=float(get_settings().PROVIDER_KEEPALIVE_SECONDS),
    )


_client_provider = None
_client_model = None


def get_llm_client():
    global _client, _client_provider, _client_model
    settings = get_settings()
    provider = settings.LLM_PROVIDER.lower()
    model = settings.LLM_MODEL

    if _client is not None and _client_provider == provider and _client_model == model:
        return _client, model

    if provider not in PROVIDERS:
        raise ValueError(
            f"Unknown LLM_PROVIDER: '{provider}'. "
            f"Valid options: {', '.join(PROVIDERS.keys())}"
        )

    config = PROVIDERS[provider]

    if provider == "anthropic":
        _client = _create_anthropic_client(settings)
        _client_provider = provider
        _client_model = model
        logger.info("LLM provider selected: anthropic / %s", model)
        return _client, model

    api_key = "ollama"
    if config["key_field"]:
        api_key = getattr(settings, config["key_field"], "")
        if not api_key:
            raise ValueError(
                f"LLM_PROVIDER is '{provider}' but {config['key_field']} is not set in .env"
            )

    _client = OpenAI(
        base_url=_base_url(provider, settings),
        api_key=api_key,
        # The agent loop owns retries; SDK retries under it would multiply attempts and wait time.
        max_retries=0,
        timeout=httpx.Timeout(
            connect=10.0,
            read=settings.LLM_REQUEST_TIMEOUT_SECONDS,
            write=30.0,
            pool=10.0,
        ),
        http_client=openai.DefaultHttpxClient(limits=provider_http_limits()),
    )
    _client_provider = provider
    _client_model = model

    logger.info("LLM provider selected: %s / %s", provider, model)
    return _client, model


_async_client: AsyncOpenAI | None = None
_async_client_key: tuple[str, str] | None = None


def get_async_llm_client() -> tuple[AsyncOpenAI, str]:
    global _async_client, _async_client_key
    settings = get_settings()
    provider = settings.LLM_PROVIDER.lower()
    if provider == "anthropic":
        raise ValueError("The agent loop needs an OpenAI-compatible provider; LLM_PROVIDER is 'anthropic'.")
    _, model = get_llm_client()
    key = (provider, model)
    if _async_client is not None and _async_client_key == key:
        return _async_client, model

    config = PROVIDERS[provider]
    api_key = "ollama"
    if config["key_field"]:
        api_key = getattr(settings, config["key_field"], "")
    _async_client = AsyncOpenAI(
        base_url=_base_url(provider, settings),
        api_key=api_key,
        max_retries=0,
        timeout=httpx.Timeout(
            connect=10.0,
            read=settings.LLM_REQUEST_TIMEOUT_SECONDS,
            write=30.0,
            pool=10.0,
        ),
        http_client=openai.DefaultAsyncHttpxClient(limits=provider_http_limits()),
    )
    _async_client_key = key
    return _async_client, model


def _create_anthropic_client(settings):
    try:
        import anthropic
    except ImportError:
        raise ImportError(
            "LLM_PROVIDER is 'anthropic' but the anthropic package is not installed.\n"
            "Run: pip install anthropic"
        )

    api_key = settings.ANTHROPIC_API_KEY
    if not api_key:
        raise ValueError("LLM_PROVIDER is 'anthropic' but ANTHROPIC_API_KEY is not set in .env")

    return anthropic.Anthropic(api_key=api_key)


def request_options(reasoning_effort: str | None = None) -> dict:
    settings = get_settings()
    if settings.LLM_PROVIDER.lower() != "openrouter":
        return {}
    body: dict = {}
    provider: dict = {}
    sort = (settings.LLM_PROVIDER_SORT or "").strip().lower()
    if sort in ("throughput", "latency", "price"):
        provider["sort"] = sort
    order = [p.strip() for p in (getattr(settings, "LLM_PROVIDER_ORDER", "") or "").split(",") if p.strip()]
    if order:
        provider["order"] = order
        provider["allow_fallbacks"] = True
    ignore = [p.strip() for p in (getattr(settings, "LLM_PROVIDER_IGNORE", "") or "").split(",") if p.strip()]
    if ignore:
        provider["ignore"] = ignore
    if provider:
        body["provider"] = provider
    # Per-model override wins; fall back to the server env default.
    # Any non-empty string is forwarded verbatim so provider-specific values
    # like "xhigh", "max", or custom names work without an allowlist.
    effort = (reasoning_effort or settings.LLM_REASONING_EFFORT or "").strip().lower()
    if effort == "none":
        body["reasoning"] = {"enabled": False}
    elif effort:
        body["reasoning"] = {"effort": effort}
    # Empty effort → omit the key entirely; OpenRouter/model default applies.
    return {"extra_body": body} if body else {}


def describe_call(response, model: str, started: float, purpose: str) -> None:
    usage = getattr(response, "usage", None)
    details = getattr(usage, "completion_tokens_details", None)
    reasoning = getattr(details, "reasoning_tokens", None) if details is not None else None
    prompt_details = getattr(usage, "prompt_tokens_details", None)
    cached = getattr(prompt_details, "cached_tokens", None) if prompt_details is not None else None
    provider = getattr(response, "provider", None) or (getattr(response, "model_extra", None) or {}).get("provider")
    choice = (getattr(response, "choices", None) or [None])[0]
    logger.info(
        "LLM call (%s): %.1fs model=%s provider=%s prompt=%s cached=%s completion=%s reasoning=%s finish=%s",
        purpose, time.perf_counter() - started, model, provider or "?",
        getattr(usage, "prompt_tokens", None), cached if cached is not None else "-",
        getattr(usage, "completion_tokens", None),
        reasoning if reasoning is not None else "-",
        getattr(choice, "finish_reason", None) if choice is not None else None,
    )
