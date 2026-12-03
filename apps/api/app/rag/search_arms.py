from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.tables.knowledge import SOURCE_TYPES


def _validated_source_type(source_type: str | None) -> str | None:
    if source_type is None:
        return None
    if source_type not in SOURCE_TYPES:
        raise ValueError(
            f"Unknown source_type {source_type!r}; expected one of "
            f"{', '.join(SOURCE_TYPES)}"
        )
    return source_type


def _source_type_filter(source_type: str | None, params: dict) -> str:
    if _validated_source_type(source_type) is None:
        return ""
    params["source_type"] = source_type
    return " AND source_type = :source_type"


async def dense_search(
    db: AsyncSession,
    query_embedding: list[float],
    user_id: str,
    agent_id: str,
    top_k: int = 15,
    source_type: str | None = None,
) -> list[dict]:
    embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

    where = "embedding IS NOT NULL AND user_id = :user_id AND agent_id = :agent_id"
    params: dict = {
        "embedding": embedding_str,
        "top_k": top_k,
        "user_id": user_id,
        "agent_id": agent_id,
    }
    where += _source_type_filter(source_type, params)

    result = await db.execute(
        text(f"""
            WITH q AS (
                -- Through `text` on purpose (2026-09-17). With `cast($1 as vector)`
                -- Postgres infers the parameter's type as `vector`, an OID asyncpg
                -- has never seen, and asyncpg introspects it — a pg_type join that
                -- costs ~1.1 s over the pooler on every connection's first vector
                -- query. Inferred as text, the parameter is a type it knows, and
                -- the first query costs what the second does (measured 1462 → 343 ms).
                SELECT cast(cast(:embedding as text) as halfvec) AS v
            ),
            -- The shape of the dense arm in `hybrid_arms`, for the reasons given
            -- there (2026-09-27, audit #59): index-orderable, and exact order
            -- restored outside the MATERIALIZED CTE.
            nearest AS MATERIALIZED (
                SELECT id::text AS id, title, content, source_type, metadata, parent_doc_id,
                       embedding <=> (SELECT v FROM q) AS distance
                FROM documents
                WHERE {where}
                ORDER BY distance
                LIMIT :top_k
            )
            SELECT id, title, content, source_type, metadata, parent_doc_id,
                   1 - distance AS similarity
            FROM nearest
            ORDER BY distance + 0
        """),
        params,
    )

    rows = result.mappings().all()
    return [dict(row) for row in rows]


async def sparse_search(
    db: AsyncSession,
    query: str,
    user_id: str,
    agent_id: str,
    top_k: int = 15,
    source_type: str | None = None,
) -> list[dict]:
    params: dict = {
        "query": query,
        "top_k": top_k,
        "user_id": user_id,
        "agent_id": agent_id,
    }
    user_filter = "AND user_id = :user_id AND agent_id = :agent_id"
    type_filter = _source_type_filter(source_type, params)

    try:
        result = await db.execute(
            text(f"""
                SELECT 
                    id::text,
                    title,
                    content,
                    source_type,
                    metadata,
                    parent_doc_id,
                    ts_rank(content_tsv, websearch_to_tsquery('english', :query)) AS rank
                FROM documents
                -- content_tsv is a generated STORED column with a GIN index
                -- (migration d4e5f6a7b8c9). This previously called
                -- to_tsvector('english', content) inline, which meant the whole
                -- corpus was re-tokenised on every query and the GIN index
                -- could never be used, because the expression did not match.
                WHERE content_tsv @@ websearch_to_tsquery('english', :query)
                {user_filter}{type_filter}
                ORDER BY rank DESC
                LIMIT :top_k
            """),
            params,
        )
        rows = result.mappings().all()
        return [dict(row) for row in rows]
    except Exception:
        return []


async def hybrid_arms(
    db: AsyncSession,
    query: str,
    query_embedding: list[float],
    user_id: str,
    agent_id: str,
    *,
    dense_top_k: int,
    sparse_top_k: int,
    source_type: str | None = None,
) -> tuple[list[dict], list[dict]]:
    """Dense and sparse arms in one round trip; a scalar-subquery vector lets HNSW order the scan."""
    embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
    params: dict = {
        "embedding": embedding_str,
        "query": query,
        "dense_k": dense_top_k,
        "sparse_k": sparse_top_k,
        "user_id": user_id,
        "agent_id": agent_id,
    }
    type_filter = ""
    if source_type:
        params["source_type"] = source_type
        type_filter = " AND d.source_type = :source_type"
    result = await db.execute(
        text(f"""
            WITH q AS (
                SELECT cast(cast(:embedding as text) as halfvec) AS v,
                       websearch_to_tsquery('english', :query) AS tsq
            ),
            nearest AS MATERIALIZED (
                SELECT d.id, d.title, d.content, d.source_type, d.metadata, d.parent_doc_id,
                       d.embedding <=> (SELECT v FROM q) AS distance
                FROM documents d
                WHERE d.embedding IS NOT NULL
                  AND d.user_id = :user_id AND d.agent_id = :agent_id{type_filter}
                ORDER BY distance
                LIMIT :dense_k
            ),
            dense AS (
                SELECT id::text AS id, title, content, source_type, metadata, parent_doc_id,
                       1 - distance AS score,
                       row_number() OVER (ORDER BY distance + 0) AS pos,
                       'dense' AS arm
                FROM nearest
            ),
            sparse AS (
                SELECT d.id::text AS id, d.title, d.content, d.source_type, d.metadata, d.parent_doc_id,
                       ts_rank(d.content_tsv, q.tsq) AS score,
                       row_number() OVER (ORDER BY ts_rank(d.content_tsv, q.tsq) DESC) AS pos,
                       'sparse' AS arm
                FROM documents d, q
                WHERE d.content_tsv @@ q.tsq
                  AND d.user_id = :user_id AND d.agent_id = :agent_id{type_filter}
                ORDER BY score DESC
                LIMIT :sparse_k
            )
            SELECT * FROM dense
            UNION ALL
            SELECT * FROM sparse
        """),
        params,
    )
    dense: list[dict] = []
    sparse: list[dict] = []
    for row in sorted(result.mappings().all(), key=lambda r: (r["arm"], r["pos"])):
        record = dict(row)
        arm = record.pop("arm")
        record.pop("pos", None)
        if arm == "dense":
            record["similarity"] = record.pop("score")
            dense.append(record)
        else:
            record["rank"] = record.pop("score")
            sparse.append(record)
    return dense, sparse
