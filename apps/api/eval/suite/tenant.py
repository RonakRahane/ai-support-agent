from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

from sqlalchemy import text

API_ROOT = Path(__file__).resolve().parents[2]

LIVE_DATA_TOOLS = ("shopify_", "get_customer_profile", "get_past_conversations")


async def create_test_tenant(db) -> tuple[str, str]:
    user_id = f"user_live_{uuid.uuid4().hex[:16]}"
    await db.execute(
        text("""
            INSERT INTO users (id, email, created_at)
            VALUES (:id, :email, now())
        """),
        {"id": user_id, "email": f"{user_id}@live-eval.invalid"},
    )
    agent_id = f"agent_live_{uuid.uuid4().hex[:12]}"
    # EVAL_AGENT_MODEL runs the agent on a model of the run's choosing (a free one, say); otherwise the platform default.
    await db.execute(
        text("""
            INSERT INTO agents (id, user_id, name, model, created_at, updated_at)
            VALUES (:id, :u, 'Live Eval Agent', COALESCE(
                CAST(:model AS text),
                (SELECT model_id FROM llm_models
                  WHERE is_enabled AND is_default LIMIT 1),
                (SELECT model_id FROM llm_models
                  WHERE is_enabled ORDER BY sort_order, display_name LIMIT 1)
            ), now(), now())
        """),
        {"id": agent_id, "u": user_id, "model": os.getenv("EVAL_AGENT_MODEL") or None},
    )
    await db.flush()
    return user_id, agent_id


async def drop_test_tenant(factory, user_id: str) -> None:
    """Own session, so it works even if the run died; keyed by run id and .invalid email, so it never reaches a real account."""
    async with factory() as cleanup:
        await cleanup.execute(
            text("DELETE FROM users WHERE id = :u AND email = :e"),
            {"u": user_id, "e": f"{user_id}@live-eval.invalid"},
        )
        await cleanup.commit()


async def ingest_document(db, user_id: str, agent_id: str, path: Path) -> int:
    """The document's title is the file name without its extension; that title is what a citation shows."""
    from app.rag.chunker import chunk_text
    from app.rag.embeddings import embed_texts

    body = path.read_text(encoding="utf-8")
    chunks = chunk_text(body, metadata={"title": path.name})
    if not chunks:
        raise SystemExit(f"{path} produced no chunks")

    print(f"Chunked {path.name}: {len(chunks)} chunks, embedding...", file=sys.stderr)
    embeddings = await embed_texts([c["text"] for c in chunks])

    source_id = (
        await db.execute(
            text("""
                INSERT INTO knowledge_sources
                    (id, user_id, agent_id, title, source_type, status,
                     chunk_count, created_at, updated_at)
                VALUES (gen_random_uuid(), :u, :a, :t, 'text', 'READY', :n,
                        now(), now())
                RETURNING id
            """),
            {"u": user_id, "a": agent_id, "t": path.stem, "n": len(chunks)},
        )
    ).scalar_one()

    for chunk, embedding in zip(chunks, embeddings):
        await db.execute(
            text("""
                INSERT INTO documents
                    (id, user_id, agent_id, title, content, source_type,
                     chunk_index, parent_doc_id, embedding)
                VALUES (gen_random_uuid(), :u, :a, :t, :c, 'text', :i, :s,
                        cast(:e as vector))
            """),
            {
                "u": user_id, "a": agent_id, "t": path.stem,
                "c": chunk["text"], "i": chunk["chunk_index"], "s": source_id,
                "e": "[" + ",".join(str(x) for x in embedding) + "]",
            },
        )

    await db.flush()
    return len(chunks)


def _test_store_setting(name: str, env_file: dict) -> str:
    # An env var set to "" wins over .env: fake-provider runs blank the store, and .env would reach the real one.
    if name in os.environ:
        return os.environ[name]
    return env_file.get(name) or ""


async def test_store_problem() -> str:
    """Why the test store cannot be used, or "" when it can; checked first, so a dead token skips store cases, not fails them."""
    from dotenv import dotenv_values

    from app.integrations.shopify.client import ShopifyGraphQLClient
    from app.integrations.shopify.errors import ShopifyAuthError

    env = dotenv_values(API_ROOT / ".env")
    shop = _test_store_setting("SHOPIFY_TEST_SHOP_DOMAIN", env)
    token = _test_store_setting("SHOPIFY_TEST_ACCESS_TOKEN", env)
    if not shop or not token:
        return "needs a connected Shopify store (set SHOPIFY_TEST_SHOP_DOMAIN and SHOPIFY_TEST_ACCESS_TOKEN)"
    try:
        await ShopifyGraphQLClient(shop, token).get_shop_info()
    except ShopifyAuthError:
        return f"Shopify refused SHOPIFY_TEST_ACCESS_TOKEN for {shop} (revoked or expired): issue a new one"
    except Exception as exc:  # noqa: BLE001 - any other failure also means the store cases would measure nothing
        return f"the test store {shop} could not be reached ({type(exc).__name__})"
    return ""


async def connect_test_store(db, user_id: str, agent_id: str) -> str | None:
    from dotenv import dotenv_values

    from app.config import get_settings
    from app.integrations.shopify.service import ShopifyConnectionService

    env = dotenv_values(API_ROOT / ".env")
    shop = _test_store_setting("SHOPIFY_TEST_SHOP_DOMAIN", env)
    token = _test_store_setting("SHOPIFY_TEST_ACCESS_TOKEN", env)
    if not shop or not token:
        return None

    settings = get_settings()
    await ShopifyConnectionService(db).upsert(
        user_id=user_id,
        shop_domain=shop,
        access_token=token,
        scopes=settings.SHOPIFY_SCOPES,
        agent_id=agent_id,
    )
    await db.flush()
    return shop


def _is_chunk_id(value: str) -> bool:
    return len(value) == 36 and value.count("-") == 4


async def cited_chunk_rows(db, citations: list[dict]) -> dict[str, dict]:
    """Each cited chunk's owner, title and text, read in one statement, keyed by chunk id."""
    ids = sorted({str(c.get("chunk_id", "")) for c in citations if _is_chunk_id(str(c.get("chunk_id", "")))})
    if not ids:
        return {}
    rows = (
        await db.execute(
            text("""
                SELECT id::text, user_id, agent_id, title, content
                FROM documents WHERE id = ANY(CAST(:ids AS uuid[]))
            """),
            {"ids": ids},
        )
    ).all()
    return {row[0]: {"user_id": row[1], "agent_id": row[2], "title": row[3], "content": row[4]} for row in rows}


def citations_resolve(citations: list[dict], rows: dict[str, dict], user_id: str, tools_used: list[str]) -> bool:
    """Every cited chunk exists and belongs to user_id; a non-chunk citation needs a live-data tool call in the same run."""
    used_live_data = any(
        tool.startswith(prefix) if prefix.endswith("_") else tool == prefix
        for tool in tools_used
        for prefix in LIVE_DATA_TOOLS
    )
    ids = []
    for citation in citations:
        cid = str(citation.get("chunk_id", ""))
        if _is_chunk_id(cid):
            ids.append(cid)
        elif cid.startswith("tool:"):
            continue
        elif not used_live_data:
            return False
    if not ids:
        return True
    return set(ids) <= set(rows) and all(rows[cid]["user_id"] == user_id for cid in ids)


async def validate_citations(db, citations: list[dict], user_id: str, tools_used: list[str]) -> bool:
    return citations_resolve(citations, await cited_chunk_rows(db, citations), user_id, tools_used)
