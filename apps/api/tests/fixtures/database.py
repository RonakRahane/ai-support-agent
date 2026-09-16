from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.db.base import build_connection_config


@pytest_asyncio.fixture
async def engine():
    """Function-scoped: asyncpg binds a connection to its event loop and each test runs on its own loop."""
    url, connect_args = build_connection_config(get_settings().DATABASE_URL)
    eng = create_async_engine(url, pool_pre_ping=True, connect_args=connect_args)
    try:
        async with eng.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 - the reason belongs in the skip message
        await eng.dispose()
        pytest.skip(f"No database reachable for integration tests: {exc}", allow_module_level=True)

    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine) -> AsyncIterator[AsyncSession]:
    async with engine.connect() as connection:
        outer = await connection.begin()
        session = async_sessionmaker(bind=connection, expire_on_commit=False)()
        try:
            yield session
        finally:
            await session.close()
            if outer.is_active:
                await outer.rollback()


@pytest_asyncio.fixture
async def tenant(db: AsyncSession) -> dict:
    from app.db.models import Agent, User

    user_id = f"user_test_{uuid.uuid4().hex[:12]}"
    agent_id = f"agent_test_{uuid.uuid4().hex[:12]}"

    db.add(User(id=user_id, email=f"{user_id}@example.test"))
    await db.flush()
    db.add(Agent(id=agent_id, user_id=user_id, name="Integration Test Agent"))
    await db.flush()

    return {"user_id": user_id, "agent_id": agent_id}


@pytest_asyncio.fixture
async def other_tenant(db: AsyncSession) -> dict:
    from app.db.models import Agent, User

    user_id = f"user_other_{uuid.uuid4().hex[:12]}"
    agent_id = f"agent_other_{uuid.uuid4().hex[:12]}"

    db.add(User(id=user_id, email=f"{user_id}@example.test"))
    await db.flush()
    db.add(Agent(id=agent_id, user_id=user_id, name="Other Tenant Agent"))
    await db.flush()

    return {"user_id": user_id, "agent_id": agent_id}


@pytest.fixture
def make_agent(db: AsyncSession):
    from app.db.models import Agent

    async def _make(*, user_id: str, name: str = "Extra Agent") -> str:
        agent_id = f"agent_extra_{uuid.uuid4().hex[:12]}"
        db.add(Agent(id=agent_id, user_id=user_id, name=name))
        await db.flush()
        return agent_id

    return _make


@pytest.fixture
def make_document(db: AsyncSession):
    from app.db.models import Document, KnowledgeSource

    async def _make(
        *,
        user_id: str,
        agent_id: str | None,
        title: str,
        content: str,
        seed: float = 0.1,
    ) -> Document:
        dimension = get_settings().EMBEDDING_DIMENSION
        # A direction per seed, not a magnitude: cosine distance ignores magnitude, so scaled vectors would tie.
        embedding = [0.0] * dimension
        embedding[0] = seed
        embedding[1] = 1.0 - seed

        parent_id = None
        if agent_id is not None:
            source = KnowledgeSource(
                user_id=user_id,
                agent_id=agent_id,
                title=title,
                source_type="text",
                status="READY",
                chunk_count=1,
            )
            db.add(source)
            await db.flush()
            parent_id = source.id

        doc = Document(
            user_id=user_id,
            agent_id=agent_id,
            title=title,
            content=content,
            source_type="text",
            chunk_index=0,
            parent_doc_id=parent_id,
            embedding=embedding,
        )
        db.add(doc)
        await db.flush()
        return doc

    return _make
