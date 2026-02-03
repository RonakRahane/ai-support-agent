import logging
import time

import cohere
import httpx
from cohere.core.api_error import ApiError

from app.config import get_settings
from app.llm.client import provider_http_limits
from app.core.cache import TTL_EMBEDDING, cached_batch, embedding_key
from app.core.resilience.circuit_breaker import ProviderUnavailableError

logger = logging.getLogger(__name__)

_async_client = None

_failures: dict[str, dict[str, object]] = {}

EMBED = "embed"
RERANK = "rerank"

_DEGRADED_FOR_SECONDS = 300.0

# 429 is a quota or rate limit; 401, 403 and Cohere's 498 mean a rejected key. These log one line, no traceback.
_REFUSAL_STATUSES = frozenset({401, 403, 429, 498})

_CONSEQUENCE = {
    EMBED: "dense retrieval and document indexing are unavailable (search_kb "
           "fails; the agent can only fall back to keyword search)",
    RERANK: "retrieved passages cannot be graded (search_kb returns nothing "
            "above the relevance gate, so knowledge-base answers escalate)",
}


def _refusal_status(exc: BaseException) -> int | None:
    if not isinstance(exc, ApiError):
        return None
    return exc.status_code if exc.status_code in _REFUSAL_STATUSES else None


def record_provider_failure(exc: Exception, operation: str) -> bool:
    status = _refusal_status(exc)
    quota = status == 429
    if status is None:
        reason = type(exc).__name__
    elif quota:
        reason = "provider quota or rate limit exhausted"
    else:
        reason = "provider rejected the API key"
    _failures[operation] = {"at": time.monotonic(), "reason": reason, "quota": quota}

    if status is None:
        return False
    logger.warning(
        "Cohere refused %s with %d — %s until %s",
        operation, status, _CONSEQUENCE.get(operation, "retrieval is degraded"),
        "the quota resets. Check the key's plan at dashboard.cohere.com."
        if quota else "COHERE_API_KEY holds a key Cohere accepts.",
    )
    return True


def record_provider_success(operation: str) -> None:
    _failures.pop(operation, None)


def embedding_health() -> dict:
    """Provider status for /health: degraded, not down; never probed, since a probe spends quota."""
    now = time.monotonic()
    recent = {
        operation: failure for operation, failure in _failures.items()
        if now - float(failure["at"]) <= _DEGRADED_FOR_SECONDS
    }
    if not recent:
        return {"status": "ok"}
    latest = max(recent.values(), key=lambda failure: float(failure["at"]))
    return {
        "status": "degraded",
        "reason": latest["reason"],
        "quota_exhausted": any(bool(failure["quota"]) for failure in recent.values()),
        "failing": sorted(recent),
    }


def reset_embedding_health() -> None:
    _failures.clear()


def _get_async_client() -> cohere.AsyncClient:
    global _async_client
    if _async_client is None:
        settings = get_settings()
        _async_client = cohere.AsyncClient(
            api_key=settings.COHERE_API_KEY,
            timeout=settings.COHERE_TIMEOUT_SECONDS,
            httpx_client=httpx.AsyncClient(
                timeout=settings.COHERE_TIMEOUT_SECONDS,
                follow_redirects=True,
                limits=provider_http_limits(),
            ),
        )
    return _async_client


async def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []

    settings = get_settings()
    client = _get_async_client()
    all_embeddings = []
    batch_size = 96

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]

        try:
            response = await client.embed(
                texts=batch,
                model=settings.COHERE_MODEL,
                input_type="search_document",
            )
        except Exception as exc:
            if not record_provider_failure(exc, EMBED):
                logger.warning("Cohere embed failed: %s", type(exc).__name__)
            raise
        record_provider_success(EMBED)

        all_embeddings.extend([list(e) for e in response.embeddings])

    return all_embeddings


async def embed_queries_batch(queries: list[str]) -> list[list[float]]:
    if not queries:
        return []

    async def _embed_missing(indices: list[int]) -> list[list[float]]:
        settings = get_settings()
        try:
            response = await _get_async_client().embed(
                texts=[queries[i] for i in indices],
                model=settings.COHERE_MODEL,
                input_type="search_query",
            )
        except Exception as exc:
            if record_provider_failure(exc, EMBED):
                raise ProviderUnavailableError(
                    "cohere", f"embed refused with HTTP {exc.status_code}"
                ) from exc
            logger.warning("Cohere embed failed: %s", type(exc).__name__)
            raise
        record_provider_success(EMBED)
        return [list(e) for e in response.embeddings]

    return await cached_batch(
        [embedding_key(q, "search_query") for q in queries],
        TTL_EMBEDDING,
        _embed_missing,
    )
