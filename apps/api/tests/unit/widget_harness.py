from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.dependencies.auth import User, verify_token
from app.api.errors import register_error_handlers
from app.api.routes import agent_embed
from app.api.routes import agents as agents_route
from app.api.routes import widget as widget_route
from app.core.widget.config import DESIGN_DEFAULTS
from app.db.base import get_db
from tests.route_table import mounted_routes

OWNER = "user_merchant_1"
AGENT_ID = "agent_merchant_1"
ORIGINS_KEY = "allowed_origins"


class _Result:
    def __init__(self, row):
        self._row = row

    def scalar_one_or_none(self):
        return self._row

    def scalars(self):
        return SimpleNamespace(first=lambda: self._row, all=lambda: [self._row])


class _Session:
    def __init__(self, agent):
        self.agent = agent
        self.commits = 0

    async def execute(self, statement):
        rendered = str(statement.compile(compile_kwargs={"literal_binds": True}))
        by_id = f"agents.id = '{self.agent.id}'" in rendered
        # Public config filters on id alone, signed-in routes also on user id; reading the SQL keeps tenancy real.
        owner = re.search(r"agents\.user_id = '([^']*)'", rendered)
        by_owner = owner is None or owner.group(1) == self.agent.user_id
        return _Result(self.agent if by_id and by_owner else None)

    async def commit(self):
        self.commits += 1


@pytest.fixture
def agent():
    return SimpleNamespace(
        id=AGENT_ID,
        user_id=OWNER,
        name="Acme Support",
        config={ORIGINS_KEY: ["https://shop.example.com"]},
    )


@pytest.fixture
def caller():
    return {"id": OWNER}


@pytest.fixture
async def client(agent, caller):
    app = FastAPI()
    app.include_router(widget_route.router)
    app.include_router(agents_route.router)
    app.include_router(agent_embed.router)
    register_error_handlers(app)

    session = _Session(agent)

    async def _db():
        yield session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[verify_token] = lambda: User(id=caller["id"])
    # Rate limits need Redis (tested in test_rate_limits.py); mounted_routes sees past FastAPI's router wrappers.
    for route in mounted_routes(app):
        for dependency in getattr(route, "dependencies", []):
            app.dependency_overrides[dependency.dependency] = lambda: None

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http:
        yield http


def design(**overrides) -> dict:
    return {**DESIGN_DEFAULTS, **overrides}


async def served(client) -> dict:
    response = await client.get(f"/api/v1/agents/public/{AGENT_ID}/config")
    assert response.status_code == 200, response.text
    return response.json()
