"""
Cohere Rerank — precision filter for retrieval candidates.

Cross-encoder reranking is significantly more accurate than vector similarity.
It reads query + document together (not just embeddings) to score relevance.
"""

import cohere

from app.config import get_settings


_client = None


def _get_client() -> cohere.Client:
    global _client
    if _client is None:
        settings = get_settings()
        _client = cohere.Client(api_key=settings.COHERE_API_KEY)
    return _client


async def rerank_documents(
    query: str,
    documents: list[dict],
    top_n: int = 5,
) -> list[dict]:
    """
    Rerank retrieved documents using Cohere's cross-encoder.

    Args:
        query: User's question
        documents: List of retrieved docs (must have "content" field)
        top_n: Number of top results to return

    Returns:
        Reranked list of documents with updated relevance_score
    """
    if not documents:
        return []

    if len(documents) <= top_n:
        return documents

    client = _get_client()

    # Prepare texts for reranking
    doc_texts = [doc.get("content", "") for doc in documents]

    try:
        response = client.rerank(
            query=query,
            documents=doc_texts,
            top_n=top_n,
            model="rerank-v3.5",
        )

        # Map reranked results back to original documents
        reranked = []
        for result in response.results:
            doc = dict(documents[result.index])
            doc["rerank_score"] = result.relevance_score
            doc["similarity"] = result.relevance_score  # Override similarity
            reranked.append(doc)

        return reranked

    except Exception as e:
        print(f"⚠️  Reranker failed ({e}), falling back to original ranking")
        return documents[:top_n]
