"""Reflects the caller's origin; Allow-Credentials is left out on purpose (bearer token, no cookies)."""

from __future__ import annotations

import json
import logging

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import BUSY_MESSAGE, BUSY_RETRY_AFTER_SECONDS, INTERNAL_ERROR_MESSAGE
from app.core.observability.logging import get_request_id
from app.db.transient import is_transient_db_error

PUBLIC_PREFIXES: tuple[str, ...] = (
    "/api/v1/public/",
    "/api/v1/agents/public/",
)

_ALLOW_METHODS = "GET, POST, OPTIONS"
_ALLOW_HEADERS = "Authorization, Content-Type, Accept, If-None-Match, X-Request-ID"
_EXPOSE_HEADERS = "ETag, Retry-After, X-Request-ID"


def is_public_path(path: str) -> bool:
    return path.startswith(PUBLIC_PREFIXES)

logger = logging.getLogger(__name__)


class PublicDoorCORSMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not is_public_path(scope.get("path", "")):
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        origin = headers.get("origin")
        if not origin:
            await self.app(scope, receive, send)
            return

        cors = [
            (b"access-control-allow-origin", origin.encode("latin-1")),
            (b"vary", b"Origin"),
            (b"access-control-expose-headers", _EXPOSE_HEADERS.encode()),
        ]

        if scope["method"] == "OPTIONS" and "access-control-request-method" in headers:
            preflight = cors + [
                (b"access-control-allow-methods", _ALLOW_METHODS.encode()),
                (b"access-control-allow-headers", _ALLOW_HEADERS.encode()),
                (b"access-control-max-age", b"600"),
                (b"content-length", b"0"),
            ]
            await send({"type": "http.response.start", "status": 204, "headers": preflight})
            await send({"type": "http.response.body", "body": b""})
            return

        started = False

        async def send_with_cors(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                existing = [
                    (k, v) for k, v in message.get("headers", [])
                    if k.lower() not in (b"access-control-allow-origin", b"access-control-expose-headers")
                ]
                message = {**message, "headers": existing + cors}
            await send(message)

        try:
            await self.app(scope, receive, send_with_cors)
        except Exception as exc:
            # An unhandled error is rendered outside this middleware without CORS headers, so the browser would
            # report a CORS block for a 500; the 500 is sent from here instead.
            if started:
                raise
            if is_transient_db_error(exc):
                # A dropped database connection: the widget retries once after Retry-After.
                logger.warning("Database connection dropped on the public door; asking the widget to retry.")
                status, code, message = 503, "service_busy", BUSY_MESSAGE
                extra = [(b"retry-after", str(BUSY_RETRY_AFTER_SECONDS).encode())]
            else:
                logger.exception("Unhandled exception on the public door")
                status, code, message, extra = 500, "internal_error", INTERNAL_ERROR_MESSAGE, []
            body = json.dumps({
                "error": {
                    "code": code,
                    "message": message,
                    "request_id": get_request_id(),
                }
            }).encode()
            await send({
                "type": "http.response.start",
                "status": status,
                "headers": cors + extra + [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            })
            await send({"type": "http.response.body", "body": body})
