from __future__ import annotations

import random

from sqlalchemy import event, text

from app.config import get_settings
from app.db import base
from app.rag.search_arms import dense_search, hybrid_arms
from app.db import transaction_settings
from tests.patching import set_everywhere

DENSE_K = 15
SMALL_TENANT_CHUNKS = 40
LARGE_TENANT_CHUNKS = 400

SMALL = {"user_id": "user_hnsw_small", "agent_id": "agent_hnsw_small"}
LARGE = {"user_id": "user_hnsw_large", "agent_id": "agent_hnsw_large"}


def _unit_vectors(seed: int, count: int) -> list[list[float]]:
    rng = random.Random(seed)
    dimension = get_settings().EMBEDDING_DIMENSION
    vectors = []
    for _ in range(count):
        vector = [rng.random() - 0.5 for _ in range(dimension)]
        norm = sum(x * x for x in vector) ** 0.5
        vectors.append([x / norm for x in vector])
    return vectors


async def _two_tenants_in_a_fresh_documents(db) -> str:
    """Temp `documents` shadows the real table (pg_temp is searched first); returns its HNSW index name."""
    # Set before the temp table exists: at the default 8 MB the HNSW index outgrows temp_buffers and inserts thrash.
    await db.execute(text("SET LOCAL temp_buffers = '64MB'"))
    await db.execute(text(
        "CREATE TEMP TABLE documents (LIKE public.documents INCLUDING ALL) ON COMMIT DROP"
    ))
    dimension = get_settings().EMBEDDING_DIMENSION
    for owner, count in ((LARGE, LARGE_TENANT_CHUNKS), (SMALL, SMALL_TENANT_CHUNKS)):
        await db.execute(
            text(f"""
                INSERT INTO documents (id, user_id, agent_id, title, content, source_type, embedding)
                SELECT gen_random_uuid(), :user_id, :agent_id, 'chunk ' || g, 'chunk ' || g, 'text',
                       -- `WHERE g > 0` ties the subquery to the row: one vector each
                       l2_normalize((SELECT array_agg(random() - 0.5)
                                       FROM generate_series(1, {dimension}) WHERE g > 0)::vector)
                  FROM generate_series(1, :count) AS g
            """),
            {**owner, "count": count},
        )
    return (
        await db.execute(text("""
            SELECT indexname FROM pg_indexes
             WHERE schemaname = pg_my_temp_schema()::regnamespace::text
               AND tablename = 'documents' AND indexdef LIKE '%USING hnsw%'
        """))
    ).scalar_one()


async def _force_the_index(db) -> None:
    for knob in ("enable_seqscan", "enable_bitmapscan", "enable_sort"):
        await db.execute(text(f"SET LOCAL {knob} = off"))


async def _open_like_a_request(db, monkeypatch) -> None:
    set_everywhere(monkeypatch, base, "_pgvector_iterative_scan", None)
    await base._apply_statement_timeout(db)
    assert transaction_settings._pgvector_iterative_scan is True, (
        "the test database's pgvector predates iterative scans (0.8.0), so the "
        "request transaction sent no hnsw settings and there is nothing to test"
    )


def _last_statement(db) -> dict:
    seen: dict = {}

    def _record(_conn, _cursor, statement, parameters, _context, _executemany):
        seen["statement"], seen["parameters"] = statement, parameters

    event.listen(db.bind.sync_connection, "before_cursor_execute", _record)
    return seen


async def _explain(db, seen: dict) -> str:
    raw = await db.bind.get_raw_connection()
    rows = await raw.driver_connection.fetch(
        "EXPLAIN (ANALYZE, BUFFERS) " + seen["statement"], *seen["parameters"]
    )
    return "\n".join(row[0] for row in rows)


async def _dense_arm(db, query: list[float]) -> list[dict]:
    dense, _sparse = await hybrid_arms(
        db, "chunk", query, SMALL["user_id"], SMALL["agent_id"],
        dense_top_k=DENSE_K, sparse_top_k=DENSE_K,
    )
    return dense


async def test_a_small_tenant_gets_every_row_it_asked_for_through_the_index(db, monkeypatch):
    hnsw_index = await _two_tenants_in_a_fresh_documents(db)
    await _force_the_index(db)
    queries = _unit_vectors(seed=59, count=8)
    small_ids = set(
        (await db.execute(
            text("SELECT id::text FROM documents WHERE agent_id = :agent_id"),
            {"agent_id": SMALL["agent_id"]},
        )).scalars().all()
    )

    seen = _last_statement(db)
    await db.execute(text(
        "SELECT set_config('hnsw.iterative_scan', 'off', true), "
        "set_config('hnsw.ef_search', '40', true)"
    ))
    before = [len(await _dense_arm(db, query)) for query in queries]
    plan = await _explain(db, seen)
    assert f"Index Scan using {hnsw_index}" in plan, (
        "the dense arm did not use the HNSW index, so this measured something else:\n" + plan
    )
    assert all(count < DENSE_K for count in before), (
        f"pgvector's defaults already returned {before} of {DENSE_K} for the small "
        "tenant, so this setup does not reproduce the shortfall it exists to test"
    )

    await _open_like_a_request(db, monkeypatch)
    for query in queries:
        dense = await _dense_arm(db, query)
        hybrid_statement = dict(seen)
        similarities = [row["similarity"] for row in dense]

        assert len(dense) == DENSE_K, (
            f"the small tenant got {len(dense)} of {DENSE_K} dense rows "
            f"(pgvector's defaults: {before})"
        )
        assert {row["id"] for row in dense} <= small_ids
        assert similarities == sorted(similarities, reverse=True), similarities

        single = await dense_search(db, query, SMALL["user_id"], SMALL["agent_id"], top_k=DENSE_K)
        assert [row["id"] for row in single] == [row["id"] for row in dense], (
            "`dense_search` and the dense arm of `hybrid_arms` disagree on the same "
            "query; the two copies of the vector SQL have drifted apart"
        )

    plan = await _explain(db, hybrid_statement)
    assert f"Index Scan using {hnsw_index}" in plan, (
        "the dense arm did not use the HNSW index, so this measured something else:\n" + plan
    )


async def test_the_dense_rank_is_exact_distance_whatever_order_the_index_emits(db, monkeypatch):
    await _two_tenants_in_a_fresh_documents(db)
    await _force_the_index(db)
    await _open_like_a_request(db, monkeypatch)
    await db.execute(text("SELECT set_config('hnsw.ef_search', '5', true)"))

    emitted_out_of_order = 0
    for query in _unit_vectors(seed=27, count=30):
        embedding = "[" + ",".join(str(x) for x in query) + "]"
        emitted = (
            await db.execute(
                text("""
                    SELECT embedding <=> cast(cast(:embedding as text) as vector) AS distance
                      FROM documents
                     WHERE embedding IS NOT NULL AND user_id = :user_id AND agent_id = :agent_id
                     ORDER BY distance
                     LIMIT :k
                """),
                {"embedding": embedding, "k": DENSE_K, **SMALL},
            )
        ).scalars().all()
        emitted_out_of_order += emitted != sorted(emitted)

        ranked = [row["similarity"] for row in await _dense_arm(db, query)]
        assert len(ranked) == DENSE_K
        assert ranked == sorted(ranked, reverse=True), (
            f"the dense arm ranked by the index's emission order, not distance: {ranked}"
        )
        single = [
            row["similarity"]
            for row in await dense_search(db, query, SMALL["user_id"], SMALL["agent_id"], top_k=DENSE_K)
        ]
        assert single == sorted(single, reverse=True), single

    assert emitted_out_of_order, (
        "the index emitted every result in exact order, so nothing here exercised the re-rank"
    )
