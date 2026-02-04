"""A provider failure raises RerankUnavailable instead of returning ungraded documents."""

import logging


from app.config import get_settings
from app.core.cache import TTL_RERANK, get_json, rerank_key, set_json
from app.core.resilience.circuit_breaker import ProviderUnavailableError
from app.rag.embeddings import (
    RERANK,
    _get_async_client,
    record_provider_failure,
    record_provider_success,
)

logger = logging.getLogger(__name__)

class RerankUnavailable(ProviderUnavailableError):
    """The reranker could not grade this candidate set."""


async def rerank_documents(
    query: str,
    documents: list[dict],
    top_n: int = 5,
    *,
    agent_id: str,
) -> list[dict]:
    """Always reranks, even a short list, so every result has rerank_score; absence means ungraded."""
    if not documents:
        return []

    if not agent_id:
        logger.error(
            "rerank_documents called with an empty agent_id — rerank caching is "
            "disabled for this call. Results are unaffected; cost and latency "
            "are not."
        )

    settings = get_settings()
    client = _get_async_client()

    doc_texts = [doc.get("content", "") for doc in documents]

    cache_key = None
    if agent_id:
        ids = [str(d.get("id", "")) for d in documents]
        cache_key = rerank_key(query, agent_id, ids)
        cached = await get_json(cache_key)
        if cached is not None:
            # Cached as {id: score}: caching documents would serve edited chunks from a stale copy.
            scored = []
            for doc in documents:
                score = cached.get(str(doc.get("id", "")))
                if score is None:
                    continue
                enriched = dict(doc)
                enriched["rerank_score"] = score
                enriched["similarity"] = score
                scored.append(enriched)
            if scored:
                scored.sort(key=lambda d: d["rerank_score"], reverse=True)
                return scored[:top_n]

    try:
        response = await client.rerank(
            query=query,
            documents=doc_texts,
            top_n=min(top_n, len(documents)),
            model=settings.COHERE_RERANK_MODEL,
        )
    except Exception as exc:
        if not record_provider_failure(exc, RERANK):
            logger.exception(
                "Cohere rerank failed for a %d-document candidate set — the "
                "search reports the knowledge base as unavailable.",
                len(documents),
            )
        status = getattr(exc, "status_code", None)
        raise RerankUnavailable(
            "cohere",
            f"rerank refused with HTTP {status}" if isinstance(status, int)
            else f"rerank failed ({type(exc).__name__})",
        ) from exc
    record_provider_success(RERANK)

    try:
        reranked = []
        for result in response.results:
            doc = dict(documents[result.index])
            doc["rerank_score"] = result.relevance_score
            doc["similarity"] = result.relevance_score
            reranked.append(doc)

        if cache_key:
            await set_json(
                cache_key,
                {str(d.get("id", "")): d["rerank_score"] for d in reranked},
                TTL_RERANK,
            )

        return reranked

    except Exception:
        logger.exception(
            "Could not apply Cohere rerank results for a %d-document candidate "
            "set — returning unranked results with no relevance score.",
            len(documents),
        )
        return documents[:top_n]
