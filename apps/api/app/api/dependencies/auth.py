"""Roles come from the users table, never from token claims; every role refusal is the same bare 403."""

import asyncio
import logging
import secrets
from concurrent.futures import ThreadPoolExecutor

import jwt
from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jwt import PyJWKClient
from pydantic import BaseModel

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.account.roles import ADMIN, SUPER_ADMIN, at_least
from app.db.base import get_db
from app.db.models import User as UserRow

logger = logging.getLogger(__name__)

security = HTTPBearer(auto_error=False)

JWKS_LIFESPAN_SECONDS = 300

JWKS_TIMEOUT_SECONDS = 5

_jwks_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="jwks")

_jwk_clients: dict[str, PyJWKClient] = {}


def _get_clerk_config():
    settings = get_settings()

    issuer = settings.CLERK_ISSUER
    if issuer and not issuer.endswith("/"):
        issuer += "/"

    if not issuer:
        return issuer, None, settings.APP_ENV

    jwks_url = f"{issuer}.well-known/jwks.json"
    client = _jwk_clients.get(jwks_url)
    if client is None:
        client = PyJWKClient(
            jwks_url,
            cache_jwk_set=True,
            lifespan=JWKS_LIFESPAN_SECONDS,
            timeout=JWKS_TIMEOUT_SECONDS,
        )
        _jwk_clients[jwks_url] = client

    return issuer, client, settings.APP_ENV


async def _signing_key(jwk_client: PyJWKClient, token: str):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        _jwks_executor, jwk_client.get_signing_key_from_jwt, token
    )


class User(BaseModel):
    id: str


def _dev_bypass_allowed(app_env: str) -> bool:
    """Both APP_ENV=development and DEV_AUTH_BYPASS are required; APP_ENV defaults to development."""
    if app_env != "development":
        return False
    return bool(get_settings().DEV_AUTH_BYPASS)


async def verify_token(credentials: HTTPAuthorizationCredentials | None = Security(security)) -> User:
    issuer, jwk_client, app_env = _get_clerk_config()

    if not credentials or not credentials.credentials:
        if _dev_bypass_allowed(app_env):
            return User(id="dev-user")
        raise HTTPException(status_code=401, detail="Not authenticated")

    if not issuer:
        if _dev_bypass_allowed(app_env):
            return User(id="dev-user")
        raise HTTPException(status_code=500, detail="Authentication is not configured")

    issuer_str = issuer.rstrip('/') if issuer else ""

    token = credentials.credentials
    audience = (get_settings().CLERK_AUDIENCE or "").strip()
    try:
        signing_key = await _signing_key(jwk_client, token)

        decode_options = {"verify_aud": bool(audience), "require": ["exp", "iss", "sub"]}
        data = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=issuer_str,
            audience=audience or None,
            options=decode_options,
        )
        return User(id=data["sub"])
    except (jwt.ExpiredSignatureError, jwt.PyJWKClientError, jwt.InvalidTokenError) as e:
        logger.warning("Clerk token verification failed: %s", e)
        if isinstance(e, jwt.ExpiredSignatureError):
            raise HTTPException(status_code=401, detail="Token has expired")
        if isinstance(e, jwt.PyJWKClientError):
            raise HTTPException(status_code=401, detail="Unable to get signing key")
        raise HTTPException(status_code=401, detail="Invalid token")
    except RecursionError:
        # A deeply nested forged header makes PyJWT raise a bare RecursionError; return 401, not a 500.
        logger.warning("Clerk token verification failed: payload nested too deeply")
        raise HTTPException(status_code=401, detail="Invalid token")


async def require_admin(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
) -> User:
    return await _require_rank(user, db, SUPER_ADMIN, "Platform admin")


async def require_workspace_admin(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
) -> User:
    return await _require_rank(user, db, ADMIN, "Workspace admin")


async def _require_rank(user: User, db: AsyncSession, required: str, label: str) -> User:
    role = await db.scalar(select(UserRow.role).where(UserRow.id == user.id))

    if not at_least(role, required):
        logger.warning("%s route refused for user %s.", label, user.id)
        raise HTTPException(status_code=403, detail="Not permitted.")

    return user


async def require_metrics_reader(
    credentials: HTTPAuthorizationCredentials | None = Security(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    settings = get_settings()
    presented = credentials.credentials if credentials else ""
    expected = settings.METRICS_SCRAPE_TOKEN

    if expected and presented and secrets.compare_digest(presented, expected):
        return User(id="metrics-scraper")

    return await require_admin(await verify_token(credentials), db)


# No get_optional_user on purpose: a bad token must never pass as anonymous. Public routes pick their own credential.
