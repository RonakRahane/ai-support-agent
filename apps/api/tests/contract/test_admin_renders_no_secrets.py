from __future__ import annotations


import pytest
from sqlalchemy import text

pytestmark = pytest.mark.asyncio

# Deliberately broad: a false positive costs one assertion, a false negative is a leaked key nobody notices.
SECRET_MARKERS = ("KEY", "SECRET", "TOKEN", "PASSWORD", "DSN", "CREDENTIAL")

# Shorter values match response bodies by accident; an empty string is in every one.
MIN_SECRET_LENGTH = 12


def _configured_secrets() -> dict[str, str]:
    from app.config import get_settings

    settings = get_settings()
    found: dict[str, str] = {}
    for name in type(settings).model_fields:
        if not any(marker in name.upper() for marker in SECRET_MARKERS):
            continue
        value = getattr(settings, name, None)
        if isinstance(value, str) and len(value.strip()) >= MIN_SECRET_LENGTH:
            found[name] = value.strip()
    return found


READABLE = [
    "/api/v1/admin/models",
    "/api/v1/admin/rate-limits",
    "/api/v1/metrics",
    "/api/v1/metrics/prometheus",
    "/api/v1/account/me",
]


@pytest.fixture
async def admin(app, db, tenant):
    """A promoted tenant; require_metrics_reader calls verify_token directly, outside the graph, so it is overridden too."""
    from app.api.dependencies.auth import User, require_metrics_reader

    await db.execute(
        text("UPDATE users SET role = 'super_admin' WHERE id = :u"),
        {"u": tenant["user_id"]},
    )
    app.dependency_overrides[require_metrics_reader] = lambda: User(id=tenant["user_id"])
    try:
        yield tenant
    finally:
        app.dependency_overrides.pop(require_metrics_reader, None)


@pytest.mark.parametrize("path", READABLE)
async def test_no_configured_secret_reaches_an_admin_response(
    client, db, admin, authenticate, path
):
    authenticate(admin["user_id"])
    secrets = _configured_secrets()
    if not secrets:
        pytest.skip("this environment configures no credentials to look for")

    response = await client.get(path)
    assert response.status_code in (200, 503), f"{path} answered {response.status_code}"

    haystack = response.text + "\n" + "\n".join(
        f"{k}: {v}" for k, v in response.headers.items()
    )

    leaked = sorted(name for name, value in secrets.items() if value in haystack)
    assert not leaked, (
        f"{path} rendered the value of {leaked} to its caller. A console is a "
        "surface people screenshot and paste into tickets; a credential in one "
        "of these bodies is disclosed the moment it is read."
    )
