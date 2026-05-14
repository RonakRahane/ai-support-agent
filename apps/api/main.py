import asyncio
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    account,
    admin,
    admin_notices,
    admin_ops,
    admin_plans,
    agent_embed,
    agents,
    analytics,
    billing,
    chat,
    chat_public,
    credits,
    deletes,
    documents,
    gaps,
    health,
    improvement,
    inbox,
    inbox_actions,
    live,
    live_actions,
    metrics,
    memory,
    memory_lifecycle,
    notes,
    preferences,
    qa,
    shopify,
    shopify_connections,
    shopify_webhooks,
    teaching,
    threshold_suggestion,
    traces,
    webhooks,
    widget,
    notices,
)
from app.api.errors import register_error_handlers
from app.config import get_settings
from app.core.observability.logbuffer import install as _install_log_buffer
from app.core.observability.error_tracking import init_error_tracking
from app.core.observability.logging import RequestContextMiddleware, configure_logging
from app.core.inbox.delivery import shutdown as stop_live_channels
from app.core.security.rate_limit_http import install_rate_limit_handler
from app.core.security.body_limit import BodySizeLimitMiddleware
from app.core.security.public_cors import PublicDoorCORSMiddleware
from app.db.base import check_db_schema, drain_after_commit_hooks, get_session_factory, start_db_keepalive
import app.db.models

_startup_settings = get_settings()
configure_logging(
    level=_startup_settings.LOG_LEVEL,
    json_output=_startup_settings.is_production,
)
init_error_tracking("api")
_install_log_buffer()

logger = logging.getLogger(__name__)


# Bounded wait for after-commit writes (run row, trace, credit charge), which uvicorn's drain skips;
# it keeps shutdown inside the container's stop_grace_period.
AFTER_COMMIT_DRAIN_SECONDS = 4.0


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db_revision = await check_db_schema()
    await _seed_plans()
    await _reconcile_admins()
    keepalive = start_db_keepalive()
    from app.core.resilience.load_shed import start_loop_lag_monitor

    loop_lag = start_loop_lag_monitor()
    yield
    loop_lag.cancel()
    if keepalive is not None:
        keepalive.cancel()
    try:
        await asyncio.wait_for(drain_after_commit_hooks(), timeout=AFTER_COMMIT_DRAIN_SECONDS)
    except asyncio.TimeoutError:
        logger.warning(
            "Shutdown: after-commit writes still running after %ss; stopping anyway.",
            AFTER_COMMIT_DRAIN_SECONDS,
        )
    await stop_live_channels()


async def _reconcile_admins() -> None:
    from app.core.account.roles import reconcile_platform_admins

    settings = get_settings()
    try:
        session_factory = get_session_factory()
        async with session_factory() as session:
            promoted, demoted = await reconcile_platform_admins(
                session, settings.platform_admin_allowlist
            )
            await session.commit()
        if promoted or demoted:
            logger.info(
                "Platform admins reconciled from PLATFORM_ADMIN_EMAILS: "
                "%d promoted, %d demoted.", promoted, demoted,
            )
        elif not settings.platform_admin_allowlist:
            logger.warning(
                "PLATFORM_ADMIN_EMAILS is empty, so no account can reach "
                "/api/v1/admin. Set it to the verified email of whoever "
                "administers this deployment."
            )
    except Exception:
        logger.exception("Could not reconcile platform admins; roles are unchanged.")


async def _seed_plans() -> None:
    from app.core.billing.plans import seed_default_plans

    try:
        session_factory = get_session_factory()
        async with session_factory() as session:
            inserted = await seed_default_plans(session)
            await session.commit()
        if inserted:
            logger.info("Seeded %d billing plan(s).", inserted)
    except Exception:
        logger.warning("Could not seed billing plans on startup.", exc_info=True)


settings = get_settings()

_docs_enabled = not _startup_settings.is_production

app = FastAPI(
    title="Questo API",
    description="Backend API for the Questo dashboard and chat widget",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if _docs_enabled else None,
    redoc_url="/redoc" if _docs_enabled else None,
    openapi_url="/openapi.json" if _docs_enabled else None,
)

app.include_router(agents.router)
app.include_router(agent_embed.router)
app.include_router(account.router)
app.include_router(chat.router)
app.include_router(chat_public.router)
app.include_router(documents.router)
app.include_router(webhooks.router)
app.include_router(admin.router)
app.include_router(admin_notices.router)
app.include_router(admin_ops.router)
app.include_router(admin_plans.router)
app.include_router(notices.router)
app.include_router(analytics.router)
app.include_router(traces.router)
app.include_router(metrics.router)
app.include_router(shopify.router)
app.include_router(shopify_connections.router)
app.include_router(shopify_webhooks.router)
app.include_router(billing.router)
app.include_router(credits.router)
app.include_router(health.router)
app.include_router(inbox.router)
app.include_router(inbox_actions.router)
app.include_router(deletes.router)
app.include_router(live.router)
app.include_router(live_actions.router)
app.include_router(gaps.router)
app.include_router(memory.router)
app.include_router(memory_lifecycle.router)
app.include_router(notes.router)
app.include_router(qa.router)
app.include_router(preferences.router)
app.include_router(improvement.router)
app.include_router(teaching.router)
app.include_router(threshold_suggestion.router)
app.include_router(widget.router)

register_error_handlers(app)
install_rate_limit_handler(app)

# Starlette makes the last middleware added the outermost.
# The body limit sits inside the CORS layers so its 413 keeps Access-Control-Allow-Origin.
app.add_middleware(BodySizeLimitMiddleware)

# Dashboard routes use the explicit CORS_ORIGINS list. Public widget paths reflect any origin, without
# credentials: the per-agent origin allowlist decides who may call, and CORS must not pre-empt it.
_origins = settings.cors_origin_list
_allow_credentials = "*" not in _origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(PublicDoorCORSMiddleware)

app.add_middleware(RequestContextMiddleware)


@app.get("/")
async def read_root():
    if _docs_enabled:
        return {"message": "Questo API. See /docs for the OpenAPI UI."}
    return {"message": "Questo API."}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
