"""The widget key is public by design; origin binding, short-lived tokens and rate limits bound misuse."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from dataclasses import dataclass

from fastapi import HTTPException

from app.config import get_settings
from app.core.security.origins import _matches, normalise_origin, registered_origins

logger = logging.getLogger(__name__)


def session_ttl_seconds() -> int:
    return get_settings().WIDGET_SESSION_TTL_SECONDS

SESSION_TOKEN_VERSION = "w1"

DEV_DASHBOARD_ORIGINS = frozenset({"http://localhost:3000", "http://127.0.0.1:3000"})


_rejections = {
    "missing_origin": 0,
    "unregistered_origin": 0,
    "malformed_token": 0,
    "bad_signature": 0,
    "expired_token": 0,
    "origin_mismatch": 0,
    "unknown_public_credential": 0,
    "rotated_key": 0,
}

_ephemeral_key = secrets.token_bytes(32)


def rejection_stats() -> dict[str, int]:
    return dict(_rejections)


@dataclass(frozen=True)
class PublicSession:
    agent_id: str
    origin: str
    session_id: str
    expires_at: int
    key_fingerprint: str | None = None
    visitor_id: str | None = None


def origin_is_allowed(agent, origin: str | None) -> bool:
    """An agent with no registered domains serves nobody: unconfigured must never mean any origin."""
    if origin is None:
        return False

    if origin in dashboard_origins():
        return True

    return any(_matches(entry, origin) for entry in registered_origins(agent))


def dashboard_origins() -> frozenset[str]:
    settings = get_settings()
    origins = {
        normalise_origin(o) for o in settings.cors_origin_list if o != "*"
    }
    # Gated on DEV_AUTH_BYPASS, not APP_ENV: this set skips every agent's allowlist, and APP_ENV may keep its default.
    if settings.DEV_AUTH_BYPASS and not settings.is_production:
        origins.update(DEV_DASHBOARD_ORIGINS)
    return frozenset(o for o in origins if o)


def _signing_key() -> bytes:
    settings = get_settings()
    secret = (settings.ENCRYPTION_KEY or "").strip()

    if secret:
        return hashlib.sha256(f"public-widget-session|{SESSION_TOKEN_VERSION}|{secret}".encode()).digest()

    if settings.is_production:
        logger.error("ENCRYPTION_KEY is unset; public widget sessions cannot be signed.")
        raise HTTPException(status_code=503, detail="Widget sessions are not available.")

    return _ephemeral_key


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _sign(payload: str) -> str:
    return _b64(hmac.new(_signing_key(), payload.encode(), hashlib.sha256).digest())


_VISITOR_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,100}$")


def clean_visitor_id(raw: str | None) -> str | None:
    value = (raw or "").strip()
    return value if _VISITOR_ID_RE.match(value) else None


def issue_session(
    agent, origin: str, *, by_key: bool = True, visitor_id: str | None = None,
) -> tuple[str, int]:
    now = int(time.time())
    ttl = session_ttl_seconds()
    payload = {
        "aid": agent.id,
        "org": origin,
        "sid": secrets.token_urlsafe(12),
        "iat": now,
        "exp": now + ttl,
    }
    fingerprint = key_fingerprint(getattr(agent, "public_key", None)) if by_key else None
    if fingerprint:
        payload["kfp"] = fingerprint
    visitor = clean_visitor_id(visitor_id)
    if visitor:
        payload["vid"] = visitor
    encoded = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    return f"{SESSION_TOKEN_VERSION}.{encoded}.{_sign(encoded)}", ttl


PUBLIC_KEY_PREFIX = "wk_"
PUBLIC_KEY_BYTES = 32


def new_public_key() -> str:
    return f"{PUBLIC_KEY_PREFIX}{secrets.token_urlsafe(PUBLIC_KEY_BYTES)}"


async def resolve_public_agent(db, *, public_key: str | None, agent_id: str | None):
    from sqlalchemy import select

    from app.db.models import Agent

    missing = _refuse("unknown_public_credential", 404, "Agent not found.")

    if public_key:
        agent = (
            await db.execute(select(Agent).where(Agent.public_key == public_key))
        ).scalars().first()
        if agent is None:
            raise missing
        return agent

    if not agent_id:
        raise missing

    agent = (await db.execute(select(Agent).where(Agent.id == agent_id))).scalars().first()
    if agent is None:
        raise missing

    if agent.public_key_rotated_at is not None:
        # Same refusal as an unknown agent, so a revoked snippet cannot learn that the agent is real.
        logger.info(
            "Legacy agent-id handshake refused for %s: this agent has rotated its widget key.",
            agent.id,
        )
        raise missing

    return agent


def key_fingerprint(public_key: str | None) -> str | None:
    if not public_key:
        return None
    return hashlib.sha256(public_key.encode()).hexdigest()[:16]


def session_matches_key(session: PublicSession, agent) -> bool:
    """A fingerprint-free legacy session is valid only until the agent rotates, so rotation revokes it too."""
    if session.key_fingerprint is None:
        return getattr(agent, "public_key_rotated_at", None) is None
    return session.key_fingerprint == key_fingerprint(getattr(agent, "public_key", None))


def _refuse(reason: str, status_code: int, message: str) -> HTTPException:
    _rejections[reason] += 1
    return HTTPException(status_code=status_code, detail=message)


def verify_session(authorization: str | None, origin_header: str | None) -> PublicSession:
    generic = "A valid widget session is required."

    if not authorization or not authorization.lower().startswith("bearer "):
        raise _refuse("malformed_token", 401, generic)

    token = authorization[7:].strip()
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != SESSION_TOKEN_VERSION:
        raise _refuse("malformed_token", 401, generic)

    _, encoded, signature = parts

    if not hmac.compare_digest(signature, _sign(encoded)):
        raise _refuse("bad_signature", 401, generic)

    try:
        payload = json.loads(_unb64(encoded))
        agent_id = str(payload["aid"])
        claimed_origin = str(payload["org"])
        session_id = str(payload["sid"])
        expires_at = int(payload["exp"])
        fingerprint = payload.get("kfp")
        fingerprint = str(fingerprint) if fingerprint else None
        visitor = clean_visitor_id(payload.get("vid"))
    except (ValueError, KeyError, TypeError):
        logger.warning("Widget session passed signature check but its payload is unreadable.")
        raise _refuse("malformed_token", 401, generic) from None

    if expires_at <= int(time.time()):
        raise _refuse("expired_token", 401, generic)

    if normalise_origin(origin_header) != claimed_origin:
        raise _refuse("origin_mismatch", 403, "This origin is not registered for that agent.")

    return PublicSession(
        agent_id=agent_id,
        origin=claimed_origin,
        session_id=session_id,
        expires_at=expires_at,
        key_fingerprint=fingerprint,
        visitor_id=visitor,
    )


def require_registered_origin_if_present(agent, origin_header: str | None) -> str | None:
    if not (origin_header or "").strip():
        return None
    return require_registered_origin(agent, origin_header)


def require_registered_origin(agent, origin_header: str | None) -> str:
    """Runs on the exchange and on every chat, so removing a domain takes effect at once."""
    origin = normalise_origin(origin_header)

    if origin is None:
        raise _refuse("missing_origin", 403, "This origin is not registered for that agent.")

    if not origin_is_allowed(agent, origin):
        logger.warning(
            "Public chat refused: origin %s is not registered for agent %s.",
            origin, getattr(agent, "id", "?"),
        )
        raise _refuse(
            "unregistered_origin", 403,
            f"{origin} is not a registered domain for this agent. Add it in the "
            f"dashboard under Deploy → Domains.",
        )

    return origin
