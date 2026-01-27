from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

# Starlette's HTTPException, so the handler also catches the 404 and 405 that Starlette raises itself.
from sqlalchemy.exc import DBAPIError, PendingRollbackError, TimeoutError as SQLAlchemyTimeoutError
from starlette.exceptions import HTTPException

from app.core.observability.logging import get_request_id
from app.db.transient import is_transient_db_error

logger = logging.getLogger(__name__)

INTERNAL_ERROR_MESSAGE = (
    "Something went wrong on our side. If it keeps happening, quote the request "
    "id when you get in touch."
)

BUSY_MESSAGE = "We are handling more messages than usual right now. Please try again in a moment."

BUSY_RETRY_AFTER_SECONDS = 5


class ApiError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _envelope(
    code: str, message: str, status_code: int, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": get_request_id(),
            }
        },
        headers=headers,
    )


def _code_for_status(status_code: int) -> str:
    return {
        400: "bad_request",
        401: "unauthenticated",
        403: "forbidden",
        404: "not_found",
        409: "conflict",
        413: "payload_too_large",
        422: "validation_error",
        429: "rate_limited",
        503: "unavailable",
    }.get(status_code, "error")


def _busy() -> JSONResponse:
    return _envelope(
        "service_busy",
        BUSY_MESSAGE,
        status.HTTP_503_SERVICE_UNAVAILABLE,
        headers={"Retry-After": str(BUSY_RETRY_AFTER_SECONDS)},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
        logger.info("API error: %s (%s)", exc.code, exc.message)
        return _envelope(exc.code, exc.message, exc.status_code)

    @app.exception_handler(HTTPException)
    async def _handle_http_exception(_: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return _envelope(
            _code_for_status(exc.status_code), detail, exc.status_code,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in err['loc'][1:]) or 'body'}: {err['msg']}"
            for err in exc.errors()
        )
        return _envelope(
            "validation_error",
            problems or "The request body was not valid.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    @app.exception_handler(SQLAlchemyTimeoutError)
    async def _handle_pool_exhausted(_: Request, exc: SQLAlchemyTimeoutError) -> JSONResponse:
        logger.warning("Database pool exhausted: %s", exc)
        return _busy()

    @app.exception_handler(DBAPIError)
    async def _handle_dbapi_error(_: Request, exc: DBAPIError) -> JSONResponse:
        """A cancelled statement (DB_STATEMENT_TIMEOUT_MS) or a dropped connection means busy; others stay 500."""
        if type(exc.orig).__name__ == "QueryCanceledError":
            logger.warning("Statement cancelled by the server-side timeout: %s", exc.orig)
            return _busy()
        if is_transient_db_error(exc):
            logger.warning("Database connection dropped mid-request; asking the client to retry: %s", exc.orig)
            return _busy()
        logger.exception("Database error", exc_info=exc)
        return _envelope(
            "internal_error", INTERNAL_ERROR_MESSAGE, status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    @app.exception_handler(PendingRollbackError)
    async def _handle_invalidated_session(_: Request, exc: PendingRollbackError) -> JSONResponse:
        if is_transient_db_error(exc):
            logger.warning("Request continued on a dropped database connection; asking the client to retry.")
            return _busy()
        logger.exception("Database session left unusable by an earlier error", exc_info=exc)
        return _envelope(
            "internal_error", INTERNAL_ERROR_MESSAGE, status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception")
        return _envelope(
            "internal_error",
            INTERNAL_ERROR_MESSAGE,
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
