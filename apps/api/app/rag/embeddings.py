"""Cohere embedding service for document chunks and queries."""

import cohere

from app.config import get_settings

settings = get_settings()

co = cohere.Client(api_key=settings.COHERE_API_KEY)


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Embed a batch of texts using Cohere embed-english-v3.0.

    Args:
        texts: List of text strings to embed

    Returns:
        List of embedding vectors (1024 dimensions each)
    """
    if not texts:
        return []

    # Cohere supports batch embedding up to 96 texts at once
    all_embeddings = []
    batch_size = 96

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]

        response = co.embed(
            texts=batch,
            model=settings.COHERE_MODEL,
            input_type="search_document",  # Use "search_query" when querying
        )

        all_embeddings.extend(response.embeddings)

    return all_embeddings


async def embed_query(query: str) -> list[float]:
    """
    Embed a single search query using Cohere.

    Uses input_type="search_query" for asymmetric search.
    """
    response = co.embed(
        texts=[query],
        model=settings.COHERE_MODEL,
        input_type="search_query",
    )

    return response.embeddings[0]


async def embed_queries_batch(queries: list[str]) -> list[list[float]]:
    """
    Embed multiple search queries in a SINGLE Cohere API call.

    This is 3x faster than calling embed_query() for each variant.
    Uses input_type="search_query" for asymmetric search.
    """
    if not queries:
        return []

    response = co.embed(
        texts=queries,
        model=settings.COHERE_MODEL,
        input_type="search_query",
    )

    return response.embeddings
