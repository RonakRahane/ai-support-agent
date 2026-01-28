from __future__ import annotations

from typing import Awaitable, Callable

from fastapi import Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.exceptions import HTTPException

from app.core.security.rate_limit import Decision, client_ip, enforce
from app.core.security.rate_limit_plans import plan_multiplier_for_user

RATE_LIMITED_MESSAGE = "Too many requests. Please wait a moment and try again."


class RateLimited(HTTPException):
    def __init__(self, decision: Decision) -> None:
        retry_after = max(1, decision.retry_after_seconds)
        super().__init__(
            status_code=429,
            detail=RATE_LIMITED_MESSAGE,
            headers={"Retry-After": str(retry_after)},
        )
        self.decision = decision


def rate_limited_response(decision: Decision, message: str = RATE_LIMITED_MESSAGE) -> JSONResponse:
    from app.core.observability.logging import get_request_id

    response = JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "rate_limited",
                "message": message,
                "request_id": get_request_id(),
            }
        },
    )
    response.headers["Retry-After"] = str(max(1, decision.retry_after_seconds))
    return response


def install_rate_limit_handler(app) -> None:
    @app.exception_handler(RateLimited)
    async def _handle_rate_limited(_: Request, exc: RateLimited) -> JSONResponse:
        return rate_limited_response(exc.decision, exc.detail)


def limit_by_user(endpoint_class: str) -> Callable[..., Awaitable[None]]:
    from app.api.dependencies.auth import User, verify_token
    from app.db.base import get_db

    async def _limit(
        user: User = Depends(verify_token),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        decision = await enforce(
            endpoint_class,
            identities={"user": user.id},
            multiplier=await plan_multiplier_for_user(db, user.id),
        )
        if not decision.allowed:
            raise RateLimited(decision)

    return _limit


def limit_by_ip(endpoint_class: str) -> Callable[..., Awaitable[None]]:
    async def _limit(request: Request) -> None:
        decision = await enforce(endpoint_class, identities={"ip": client_ip(request)})
        if not decision.allowed:
            raise RateLimited(decision)

    return _limit
