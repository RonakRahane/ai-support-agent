from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


@pytest_asyncio.fixture
async def app(db: AsyncSession):
    from app.api.dependencies.auth import verify_token
    from app.db.base import get_db
    from main import app as fastapi_app

    async def _override_db():
        yield db

    # Persist-after-response and concurrent hydration use a second session that cannot see this transaction.
    from app.config import get_settings

    settings = get_settings()
    previous = (settings.AGENT_PERSIST_AFTER_RESPONSE, settings.AGENT_CONCURRENT_HYDRATION)
    settings.AGENT_PERSIST_AFTER_RESPONSE = False
    settings.AGENT_CONCURRENT_HYDRATION = False

    fastapi_app.dependency_overrides[get_db] = _override_db
    try:
        yield fastapi_app
    finally:
        fastapi_app.dependency_overrides.pop(get_db, None)
        fastapi_app.dependency_overrides.pop(verify_token, None)
        settings.AGENT_PERSIST_AFTER_RESPONSE, settings.AGENT_CONCURRENT_HYDRATION = previous


@pytest_asyncio.fixture
async def client(app) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest.fixture
def authenticate(app):
    from app.api.dependencies.auth import User, verify_token

    def _as(user_id: str) -> None:
        app.dependency_overrides[verify_token] = lambda: User(id=user_id)

    return _as
