# pytest honours pytest_plugins only in the top-level conftest, so the database fixtures register here.
pytest_plugins = ["tests.fixtures.database"]

import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.fixture(autouse=True, scope="session")
def _billing_off_unless_a_test_says_otherwise():
    """A developer's .env billing state would add plan lookups that consume the replies scripted for the test."""
    import os

    from app import config

    previous = os.environ.get("BILLING_ENABLED")
    os.environ["BILLING_ENABLED"] = "false"
    config._settings = None
    yield
    if previous is None:
        os.environ.pop("BILLING_ENABLED", None)
    else:
        os.environ["BILLING_ENABLED"] = previous
    config._settings = None


@pytest.fixture(autouse=True, scope="session")
def _message_screen_off_unless_a_test_says_otherwise():
    """The screen is a real model call and .env holds a real key, so a graph test would bill the account."""
    import os

    from app import config

    previous = os.environ.get("AGENT_SCREEN_MESSAGES")
    os.environ["AGENT_SCREEN_MESSAGES"] = "false"
    config._settings = None
    yield
    if previous is None:
        os.environ.pop("AGENT_SCREEN_MESSAGES", None)
    else:
        os.environ["AGENT_SCREEN_MESSAGES"] = previous
    config._settings = None


@pytest.fixture(autouse=True)
def _rate_limit_isolation():
    """Redis is shared and the limiter real, so each test gets its own keyspace; unlike a flush, it deletes nothing."""
    from app.core.security import rate_limit

    original = rate_limit.RATE_LIMIT_VERSION
    rate_limit.RATE_LIMIT_VERSION = f"{original}:test:{uuid.uuid4().hex[:12]}"
    try:
        yield
    finally:
        rate_limit.RATE_LIMIT_VERSION = original


@pytest.fixture(autouse=True)
def _cache_isolation():
    from app.core.billing import pricing
    from app.core.cache import layer

    original = layer.CACHE_VERSION
    layer.CACHE_VERSION = f"{original}:test:{uuid.uuid4().hex[:12]}"
    # Model prices are cached per process; one test's registry must not price the next test's runs.
    pricing.forget()
    try:
        yield
    finally:
        layer.CACHE_VERSION = original
        pricing.forget()


@pytest.fixture(autouse=True)
def _load_shed_isolation():
    from app.core.resilience import load_shed

    load_shed.reset()
    yield
    load_shed.reset()


@pytest.fixture(autouse=True)
def _hedge_budget_isolation():
    from app.core.agent import hedge

    hedge.reset_hedge_budget()
    yield
    hedge.reset_hedge_budget()


@pytest.fixture(autouse=True)
def _settlement_memo_isolation():
    from app.core.billing import credit_expiry

    credit_expiry.reset_settlement_memo()
    yield
    credit_expiry.reset_settlement_memo()


@pytest.fixture
def mock_db():
    db = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.execute = AsyncMock()
    # A bare AsyncMock's begin_nested() returns a coroutine, which `async with` cannot enter.
    db.begin_nested = MagicMock(return_value=AsyncMock())
    return db
