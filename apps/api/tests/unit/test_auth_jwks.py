from __future__ import annotations

import asyncio
import time
from unittest.mock import patch

import pytest

from app.api.dependencies import auth


@pytest.fixture(autouse=True)
def clean_client_cache():
    auth._jwk_clients.clear()
    yield
    auth._jwk_clients.clear()


def _configured(monkeypatch, issuer="https://clerk.example.test"):
    from app.config import Settings

    settings = Settings(
        _env_file=None, LLM_PROVIDER="ollama", LLM_MODEL="t", CLERK_ISSUER=issuer
    )
    monkeypatch.setattr(auth, "get_settings", lambda: settings)


def test_the_jwks_client_is_reused_across_requests(monkeypatch):
    _configured(monkeypatch)

    _, first, _ = auth._get_clerk_config()
    _, second, _ = auth._get_clerk_config()

    assert first is not None
    assert first is second, "a new JWKS client per call discards the key cache"


def test_a_changed_issuer_gets_its_own_client(monkeypatch):
    _configured(monkeypatch, "https://clerk-one.example.test")
    _, first, _ = auth._get_clerk_config()

    _configured(monkeypatch, "https://clerk-two.example.test")
    _, second, _ = auth._get_clerk_config()

    assert first is not second
    assert len(auth._jwk_clients) == 2


def test_the_client_is_configured_with_a_short_timeout(monkeypatch):
    _configured(monkeypatch)
    _, client, _ = auth._get_clerk_config()

    assert client.timeout == auth.JWKS_TIMEOUT_SECONDS
    assert auth.JWKS_TIMEOUT_SECONDS <= 10


@pytest.mark.asyncio
async def test_key_resolution_does_not_block_the_event_loop(monkeypatch):
    class _SlowClient:
        def get_signing_key_from_jwt(self, token):  # noqa: D401 - mimics PyJWKClient
            time.sleep(0.3)
            return "key"

    ticks = 0

    async def _ticker():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.01)
            ticks += 1

    ticker = asyncio.create_task(_ticker())
    try:
        result = await auth._signing_key(_SlowClient(), "token")
    finally:
        ticker.cancel()

    assert result == "key"
    assert ticks >= 5, (
        f"the event loop only ticked {ticks} times during a 300ms key lookup — "
        "the blocking call is still on the loop"
    )


@pytest.mark.asyncio
async def test_a_missing_issuer_yields_no_client(monkeypatch):
    from app.config import Settings

    settings = Settings(_env_file=None, LLM_PROVIDER="ollama", LLM_MODEL="t", CLERK_ISSUER=None)
    monkeypatch.setattr(auth, "get_settings", lambda: settings)

    issuer, client, _ = auth._get_clerk_config()

    assert not issuer
    assert client is None
    assert auth._jwk_clients == {}


@pytest.mark.asyncio
async def test_verification_reports_a_key_failure_as_401(monkeypatch):
    from fastapi import HTTPException
    from fastapi.security import HTTPAuthorizationCredentials

    _configured(monkeypatch)

    async def _boom(client, token):
        raise __import__("jwt").PyJWKClientError("jwks unreachable")

    monkeypatch.setattr(auth, "_signing_key", _boom)

    with pytest.raises(HTTPException) as exc:
        await auth.verify_token(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials="tok")
        )

    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_a_token_with_a_deeply_nested_payload_is_401_not_500(monkeypatch):
    import base64
    import json

    from fastapi import HTTPException
    from fastapi.security import HTTPAuthorizationCredentials

    _configured(monkeypatch)

    def segment(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    # Past the json scanner's C recursion limit (~10k levels): the parse raises RecursionError, which must map to 401.
    depth = 50_000
    token = ".".join((
        segment(json.dumps({"alg": "RS256", "typ": "JWT", "kid": "k1"}).encode()),
        segment(('{"a":' * depth + "1" + "}" * depth).encode()),
        segment(b"signature"),
    ))

    with pytest.raises(HTTPException) as exc:
        await auth.verify_token(HTTPAuthorizationCredentials(scheme="Bearer", credentials=token))

    assert exc.value.status_code == 401


def test_the_cohere_clients_are_genuinely_async():
    import inspect

    import cohere

    client = cohere.AsyncClient(api_key="not-used")

    assert inspect.iscoroutinefunction(client.embed)
    assert inspect.iscoroutinefunction(client.rerank)


def _env(monkeypatch, app_env: str, issuer: str | None = None, bypass: bool = True):
    from app.config import Settings

    settings = Settings(
        _env_file=None,
        LLM_PROVIDER="ollama",
        LLM_MODEL="t",
        CLERK_ISSUER=issuer,
        APP_ENV=app_env,
        DEV_AUTH_BYPASS=bypass,
    )
    monkeypatch.setattr(auth, "get_settings", lambda: settings)


NON_DEVELOPMENT = ["staging", "production", "prod", "test", "local", "preview"]


@pytest.mark.parametrize("app_env", NON_DEVELOPMENT)
async def test_no_credentials_outside_development_is_401(monkeypatch, app_env):
    from fastapi import HTTPException

    _env(monkeypatch, app_env, issuer="https://clerk.example.test")

    with pytest.raises(HTTPException) as exc:
        await auth.verify_token(None)

    assert exc.value.status_code == 401, (
        f"APP_ENV={app_env!r} admitted an unauthenticated caller — the "
        "development bypass activated outside development"
    )


@pytest.mark.parametrize("app_env", NON_DEVELOPMENT)
async def test_an_unconfigured_issuer_outside_development_never_yields_a_user(
    monkeypatch, app_env
):
    from fastapi import HTTPException
    from fastapi.security import HTTPAuthorizationCredentials

    _env(monkeypatch, app_env, issuer=None)

    with pytest.raises(HTTPException) as exc:
        await auth.verify_token(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials="anything")
        )

    assert exc.value.status_code == 500, (
        f"APP_ENV={app_env!r} with no issuer returned instead of raising — "
        "unverifiable credentials became an authenticated user"
    )


@pytest.mark.parametrize("app_env", NON_DEVELOPMENT)
async def test_a_bad_token_outside_development_is_401_not_a_bypass(monkeypatch, app_env):
    import jwt
    from fastapi import HTTPException
    from fastapi.security import HTTPAuthorizationCredentials

    _env(monkeypatch, app_env, issuer="https://clerk.example.test")

    async def _reject(client, token):
        raise jwt.InvalidTokenError("forged")

    monkeypatch.setattr(auth, "_signing_key", _reject)

    with pytest.raises(HTTPException) as exc:
        await auth.verify_token(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials="forged.token.here")
        )

    assert exc.value.status_code == 401


async def test_development_still_bypasses(monkeypatch):
    _env(monkeypatch, "development", issuer=None, bypass=True)

    assert (await auth.verify_token(None)).id == "dev-user"


async def test_development_alone_does_not_bypass(monkeypatch):
    """APP_ENV defaults to development, so the bypass also needs the explicit DEV_AUTH_BYPASS flag."""
    from fastapi import HTTPException
    from fastapi.security import HTTPAuthorizationCredentials

    _env(monkeypatch, "development", issuer=None, bypass=False)

    with pytest.raises(HTTPException) as absent:
        await auth.verify_token(None)
    assert absent.value.status_code == 401

    with pytest.raises(HTTPException) as unconfigured:
        await auth.verify_token(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials="anything")
        )
    assert unconfigured.value.status_code in (401, 500)


async def test_a_bad_token_is_401_even_in_development(monkeypatch):
    import jwt
    from fastapi import HTTPException
    from fastapi.security import HTTPAuthorizationCredentials

    _env(monkeypatch, "development", issuer="https://clerk.example.test")

    async def _reject(client, token):
        raise jwt.InvalidTokenError("forged")

    monkeypatch.setattr(auth, "_signing_key", _reject)

    with pytest.raises(HTTPException) as exc:
        await auth.verify_token(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials="forged.token.here")
        )

    assert exc.value.status_code == 401


def test_there_is_no_fail_open_anonymous_user():
    import inspect

    assert not hasattr(auth, "get_optional_user"), (
        "get_optional_user is back; if a public route needs an anonymous "
        "caller it needs the 10.3 credential model, not a fail-open dependency"
    )

    code = "\n".join(
        line for line in inspect.getsource(auth).splitlines()
        if not line.lstrip().startswith("#")
    )
    assert "anonymous-user" not in code, (
        "a synthetic anonymous identity is being returned from the auth module"
    )
