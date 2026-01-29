from __future__ import annotations

import logging

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

DEFAULT_MAX_BYTES = 1 * 1024 * 1024

# 20 MB of file plus room for multipart framing: the limit is on the envelope, not the file.
UPLOAD_MAX_BYTES = 24 * 1024 * 1024

UPLOAD_PATHS = ("/api/v1/documents/upload",)

_METHODS_WITH_BODIES = frozenset({"POST", "PUT", "PATCH"})


def _limit_for(path: str, default: int = DEFAULT_MAX_BYTES) -> int:
    return UPLOAD_MAX_BYTES if path.startswith(UPLOAD_PATHS) else default


class BodySizeLimitMiddleware:
    def __init__(self, app: ASGIApp, *, default_max_bytes: int = DEFAULT_MAX_BYTES):
        self.app = app
        self.default_max_bytes = default_max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in _METHODS_WITH_BODIES:
            await self.app(scope, receive, send)
            return

        limit = _limit_for(scope.get("path", ""), self.default_max_bytes)

        declared = Headers(scope=scope).get("content-length")
        if declared is not None:
            try:
                if int(declared) > limit:
                    await self._refuse(scope, send, limit, int(declared))
                    return
            except ValueError:
                pass

        seen = 0
        too_big = False

        async def counting_receive() -> Message:
            nonlocal seen, too_big
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    too_big = True
                    # End with an empty final chunk, not http.disconnect, which raises before the 413 is sent.
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        swapped = False

        async def guarded_send(message: Message) -> None:
            nonlocal swapped
            if swapped:
                return
            if too_big and message["type"] == "http.response.start":
                swapped = True
                logger.warning(
                    "Refused an over-sized body on %s: more than %d bytes "
                    "(no Content-Length was declared).",
                    scope.get("path"), limit,
                )
                await _too_large(limit)(scope, _empty_receive, send)
                return
            await send(message)

        await self.app(scope, counting_receive, guarded_send)

    @staticmethod
    async def _refuse(scope: Scope, send: Send, limit: int, declared: int) -> None:
        logger.warning(
            "Refused a %d-byte body on %s: the limit is %d.",
            declared, scope.get("path"), limit,
        )
        await _too_large(limit)(scope, _empty_receive, send)


def _too_large(limit: int) -> JSONResponse:
    return JSONResponse(
        status_code=413,
        content={
            "error": {
                "code": "payload_too_large",
                "message": (
                    f"That request is larger than the "
                    f"{limit // (1024 * 1024)}MB limit for this endpoint."
                ),
            }
        },
    )


async def _empty_receive() -> Message:
    return {"type": "http.disconnect"}
