"""
Hybrid retriever with multi-query support and user isolation.

Pipeline:
1. Expand query into multiple variations
2. Batch-embed ALL variations in one API call
3. For each variation: dense + sparse search IN PARALLEL
4. Merge all results via Reciprocal Rank Fusion
5. Rerank with Cohere cross-encoder
6. Return top-K most relevant chunks
"""

import asyncio
import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.embeddings import embed_queries_batch
from app.rag.query_expander import expand_query
from app.rag.reranker import rerank_documents


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]], k: int = 60
) -> list[tuple[str, float]]:
    """Merge multiple ranked lists using RRF."""
    scores: dict[str, float] = {}

    for ranked_list in ranked_lists:
        for rank, doc_id in enumerate(ranked_list, start=1):
            if doc_id not in scores:
                scores[doc_id] = 0.0
            scores[doc_id] += 1.0 / (k + rank)

    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


async def dense_search(
    db: AsyncSession,
    query_embedding: list[float],
    top_k: int = 10,
    user_id: str | None = None,
) -> list[dict]:
    """Vector similarity search using PgVector cosine distance."""
    embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

    # Build WHERE clause
    where_clauses = ["embedding IS NOT NULL"]
    params = {"embedding": embedding_str, "top_k": top_k}

    if user_id:
        where_clauses.append("user_id = :user_id")
        params["user_id"] = user_id

    where = " AND ".join(where_clauses)

    result = await db.execute(
        text(f"""
            SELECT 
                id::text,
                title,
                content,
                source_type,
                metadata,
                1 - (embedding <=> cast(:embedding as vector)) AS similarity
            FROM documents
            WHERE {where}
            ORDER BY embedding <=> cast(:embedding as vector)
            LIMIT :top_k
        """),
        params,
    )

    rows = result.mappings().all()
    return [dict(row) for row in rows]


async def sparse_search(
    db: AsyncSession,
    query: str,
    top_k: int = 10,
    user_id: str | None = None,
) -> list[dict]:
    """Full-text search using PostgreSQL tsvector/tsquery."""
    params = {"query": query, "top_k": top_k}
    user_filter = ""
    if user_id:
        user_filter = "AND user_id = :user_id"
        params["user_id"] = user_id

    try:
        result = await db.execute(
            text(f"""
                SELECT 
                    id::text,
                    title,
                    content,
                    source_type,
                    metadata,
                    ts_rank(to_tsvector('english', content), plainto_tsquery('english', :query)) AS rank
                FROM documents
                WHERE to_tsvector('english', content) @@ plainto_tsquery('english', :query)
                {user_filter}
                ORDER BY rank DESC
                LIMIT :top_k
            """),
            params,
        )
        rows = result.mappings().all()
        if rows:
            return [dict(row) for row in rows]
    except Exception:
        pass

    # Fallback: ILIKE search
    result = await db.execute(
        text(f"""
            SELECT 
                id::text,
                title,
                content,
                source_type,
                metadata,
                0.5 AS rank
            FROM documents
            WHERE content ILIKE :pattern
            {user_filter}
            LIMIT :top_k
        """),
        {**params, "pattern": f"%{query}%"},
    )

    rows = result.mappings().all()
    return [dict(row) for row in rows]


async def hybrid_search(
    db: AsyncSession,
    query: str,
    top_k: int = 5,
    user_id: str | None = None,
) -> list[dict]:
    """
    Advanced hybrid search with multi-query expansion and reranking.

    Optimized pipeline:
    1. Expand query into 2-3 variations
    2. Batch-embed ALL variations in ONE Cohere call
    3. Run ALL dense + sparse searches in PARALLEL
    4. RRF fusion of ALL result lists
    5. Cohere rerank the top candidates
    6. Return the best top_k results
    """
    t_start = time.time()

    # Step 1: Expand query (pure CPU, instant)
    query_variants = expand_query(query)
    print(f"🔍 Query variants ({len(query_variants)}): {query_variants}")

    # Step 2: Batch-embed ALL variants in a single API call (was 3 separate calls!)
    t_embed = time.time()
    all_embeddings = await embed_queries_batch(query_variants)
    print(f"⚡ Embeddings: {time.time() - t_embed:.2f}s (batch of {len(query_variants)})")

    # Step 3: Launch ALL searches in parallel
    t_search = time.time()
    search_tasks = []

    for i, variant in enumerate(query_variants):
        # Dense search with this variant's embedding
        search_tasks.append(dense_search(db, all_embeddings[i], top_k=10, user_id=user_id))
        # Sparse search with this variant's text
        search_tasks.append(sparse_search(db, variant, top_k=10, user_id=user_id))

    # Execute ALL searches concurrently
    search_results = await asyncio.gather(*search_tasks)
    print(f"⚡ Search: {time.time() - t_search:.2f}s ({len(search_tasks)} queries in parallel)")

    # Collect results
    all_dense_ids = []
    all_sparse_ids = []
    all_docs = {}

    for i in range(0, len(search_results), 2):
        dense_results = search_results[i]
        sparse_results = search_results[i + 1]

        all_dense_ids.append([r["id"] for r in dense_results])
        for doc in dense_results:
            if doc["id"] not in all_docs:
                all_docs[doc["id"]] = doc

        all_sparse_ids.append([r["id"] for r in sparse_results])
        for doc in sparse_results:
            if doc["id"] not in all_docs:
                all_docs[doc["id"]] = doc

    # Step 4: RRF fusion across ALL result lists
    all_ranked_lists = all_dense_ids + all_sparse_ids
    fused_ranking = reciprocal_rank_fusion(all_ranked_lists, k=60)

    # Build candidate pool (top 15 from RRF for reranking)
    candidates = []
    for doc_id, rrf_score in fused_ranking[:15]:
        if doc_id in all_docs:
            doc = all_docs[doc_id]
            doc["rrf_score"] = rrf_score
            candidates.append(doc)

    if not candidates:
        return []

    # Step 5: Rerank with Cohere cross-encoder
    t_rerank = time.time()
    reranked = await rerank_documents(
        query=query,
        documents=candidates,
        top_n=top_k,
    )
    print(f"⚡ Rerank: {time.time() - t_rerank:.2f}s ({len(candidates)} candidates → {len(reranked)} results)")

    total_time = time.time() - t_start
    print(f"✅ Retrieval pipeline: {total_time:.2f}s total ({len(all_docs)} unique docs found)")
    return reranked
