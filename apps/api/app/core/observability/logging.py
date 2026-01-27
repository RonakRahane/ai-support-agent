from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from contextvars import ContextVar
from typing import Any

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_request_context: ContextVar[dict[str, Any]] = ContextVar("request_context", default={})

REQUEST_ID_HEADER = "X-Request-ID"

PROBE_PATHS = frozenset({"/health", "/livez", "/ready", "/readyz", "/startupz"})

_STANDARD_ATTRS = frozenset(
    logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys()
) | {"message", "asctime", "taskName"}


def bind_context(**fields: Any) -> None:
    _request_context.set({**_request_context.get(), **fields})


def get_request_id() -> str | None:
    return _request_context.get().get("request_id")


class ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        for key, value in _request_context.get().items():
            if not hasattr(record, key):
                setattr(record, key, value)
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created))
            + f".{int(record.msecs):03d}Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for key, value in record.__dict__.items():
            if key not in _STANDARD_ATTRS and not key.startswith("_"):
                payload[key] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


class ConsoleFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        rid = getattr(record, "request_id", None)
        if rid:
            return f"{base}  [req={rid}]"
        jid = getattr(record, "job_id", None)
        return f"{base}  [job={jid}]" if jid else base


def configure_logging(level: str = "INFO", json_output: bool = False) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        JsonFormatter()
        if json_output
        else ConsoleFormatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")
    )
    handler.addFilter(ContextFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    for noisy in ("sqlalchemy.engine", "httpx", "httpcore", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


class RequestContextMiddleware:
    """Plain ASGI, not BaseHTTPMiddleware, which buffers every response frame; logs at response start."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = Headers(scope=scope).get(REQUEST_ID_HEADER) or f"req_{uuid.uuid4().hex[:16]}"
        method, path = scope.get("method", ""), scope.get("path", "")

        # Fresh dict per request: mutating a shared one would leak fields between concurrent requests.
        _request_context.set({"request_id": request_id, "path": path})
        scope.setdefault("state", {})["request_id"] = request_id

        logger = logging.getLogger("app.request")
        started = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            if message["type"] != "http.response.start":
                await send(message)
                return
            MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)
            status = message["status"]
            if path in PROBE_PATHS:
                level = logging.WARNING if status >= 400 else logging.DEBUG
            else:
                level = logging.INFO
            logger.log(
                level,
                "%s %s -> %d",
                method,
                path,
                status,
                extra={
                    "method": method,
                    "status": status,
                    "duration_ms": int((time.perf_counter() - started) * 1000),
                },
            )

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            logger.exception(
                "Request failed",
                extra={
                    "method": method,
                    "duration_ms": int((time.perf_counter() - started) * 1000),
                },
            )
            raise
