import asyncio
import time
import logging
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text as sa_text
from starlette.requests import Request
from app.db import round_trips
from app.db.transaction_settings import (
    _apply_statement_timeout,
    _reapply_statement_timeout_per_transaction,
    settings_probe_pending,
)

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


_engine = None
_async_session = None


def build_connection_config(database_url: str) -> tuple[str, dict]:
    import re
    import ssl as ssl_module

    url = database_url
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)

    needs_ssl = "sslmode=require" in url

    url = re.sub(r"[?&]sslmode=[^&]*", "", url)
    url = re.sub(r"[?&]channel_binding=[^&]*", "", url)
    url = url.rstrip("?&")

    from app.config import get_settings

    cache_size = max(0, int(get_settings().DB_STATEMENT_CACHE_SIZE))
    connect_args: dict = {
        "timeout": 60,
        "statement_cache_size": cache_size,
        "prepared_statement_cache_size": cache_size,
        # Pin search_path: a transaction pooler reuses backends, and a stray SET search_path would hide every table.
        "server_settings": {"search_path": "public"},
    }

    if needs_ssl:
        # Verify the chain and hostname; never CERT_NONE, which encrypts without proving who answered.
        connect_args["ssl"] = ssl_module.create_default_context()

    return url, connect_args


def _get_engine():
    global _engine
    if _engine is None:
        from app.config import get_settings

        settings = get_settings()
        db_url, connect_args = build_connection_config(settings.DATABASE_URL)

        _engine = create_async_engine(
            db_url,
            echo=False,
            pool_size=max(1, int(settings.DB_POOL_SIZE)),
            max_overflow=max(0, int(settings.DB_MAX_OVERFLOW)),
            pool_timeout=max(1, int(settings.DB_POOL_TIMEOUT_SECONDS)),
            pool_pre_ping=False,
            pool_recycle=1800,
            connect_args=connect_args,
        )
        _install_stale_ping(_engine, settings.DB_PRE_PING_IDLE_SECONDS)
        round_trips.install(_engine)
    return _engine


def _stamp_used(connection_record) -> None:
    connection_record.info["last_used"] = (time.monotonic(), time.time())


def _idle_seconds(info: dict) -> float | None:
    stamp = info.get("last_used")
    if stamp is None:
        return None
    monotonic_at, wall_at = stamp
    return max(time.monotonic() - monotonic_at, time.time() - wall_at)


def _install_stale_ping(engine, idle_seconds: int) -> None:
    from sqlalchemy import event, exc

    threshold = max(0, int(idle_seconds))

    @event.listens_for(engine.sync_engine, "connect")
    def _fresh(dbapi_connection, connection_record):
        _stamp_used(connection_record)

    @event.listens_for(engine.sync_engine, "checkin")
    def _returned(dbapi_connection, connection_record):
        _stamp_used(connection_record)

    @event.listens_for(engine.sync_engine, "checkout")
    def _ping_when_stale(dbapi_connection, connection_record, connection_proxy):
        raw = getattr(dbapi_connection, "_connection", None)
        if raw is not None and getattr(raw, "is_closed", lambda: False)():
            raise exc.DisconnectionError()
        idle = _idle_seconds(connection_record.info)
        if idle is not None and threshold and idle < threshold:
            return
        round_trips.note(round_trips.PING)
        try:
            dbapi_connection.ping()
        except Exception as error:  # noqa: BLE001 - any failure means "replace it"
            raise exc.DisconnectionError() from error
        _stamp_used(connection_record)


async def dispose_engine() -> None:
    global _engine
    if _engine is not None:
        await _engine.dispose()


def get_session_factory():
    global _async_session
    if _async_session is None:
        _async_session = async_sessionmaker(
            _get_engine(), class_=AsyncSession, expire_on_commit=False
        )
    return _async_session


def pool_counts() -> dict | None:
    """In-use and idle connections, capacity and saturation for this process; None before the engine exists."""
    if _engine is None:
        return None
    pool = _engine.pool
    in_use = pool.checkedout()
    size = pool.size()
    overflow = getattr(pool, "_max_overflow", 0)
    capacity = size + overflow
    return {
        "in_use": in_use,
        "idle": pool.checkedin(),
        "size": size,
        "max_overflow": overflow,
        "capacity": capacity,
        "saturation": round(in_use / capacity, 3) if capacity else 0.0,
    }


def _checkout_would_wait(pool) -> bool:
    try:
        idle = pool.checkedin()
        overflow = pool.overflow()
        max_overflow = pool._max_overflow
    except AttributeError:
        return False
    if max_overflow < 0:
        return False
    return idle <= 0 and overflow >= max_overflow


async def open_session_without_waiting() -> AsyncSession | None:
    """Second pooled session for a caller already holding one; None instead of waiting, which can deadlock."""
    if _checkout_would_wait(_get_engine().pool):
        return None
    session = get_session_factory()()
    try:
        await session.connection()
    except BaseException:
        await session.close()
        raise
    return session


_AFTER_COMMIT_TASKS: set[asyncio.Task] = set()
_AFTER_COMMIT_KEY = "after_commit"


async def release_connection_for_model_call(session) -> bool:
    from app.config import get_settings

    if not isinstance(session, AsyncSession) or not get_settings().DB_RELEASE_DURING_MODEL_CALLS:
        return False
    if not session.in_transaction() or session.in_nested_transaction():
        return False
    await session.commit()
    return True


def after_commit(session: AsyncSession, hook) -> None:
    session.info.setdefault(_AFTER_COMMIT_KEY, []).append(hook)


def _start_after_commit_hooks(session: AsyncSession) -> None:
    hooks = session.info.pop(_AFTER_COMMIT_KEY, None) or []
    started: list[asyncio.Task] = []
    for hook in hooks:
        try:
            task = asyncio.get_running_loop().create_task(hook())
        except Exception:
            logger.exception("Could not start an after-commit hook.")
            continue
        _AFTER_COMMIT_TASKS.add(task)
        task.add_done_callback(_AFTER_COMMIT_TASKS.discard)
        started.append(task)
    round_trips.report_when_done(started)


async def drain_after_commit_hooks() -> None:
    if _AFTER_COMMIT_TASKS:
        await asyncio.gather(*list(_AFTER_COMMIT_TASKS), return_exceptions=True)


def start_db_keepalive() -> asyncio.Task | None:
    from app.config import get_settings

    every = int(get_settings().DB_KEEPALIVE_SECONDS or 0)
    if every <= 0:
        return None

    async def _ping_forever() -> None:
        while True:
            await asyncio.sleep(every)
            try:
                async with get_session_factory()() as session:
                    await session.execute(sa_text("SELECT 1"))
            except Exception:
                logger.warning("Database keepalive ping failed.", exc_info=True)

    logger.info("Database keepalive: pinging every %ds.", every)
    return asyncio.create_task(_ping_forever())


_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _commit_before_response(request: Request | None, session: AsyncSession) -> None:
    """Commits a mutating request before the response is sent, so a failed commit reaches the client."""
    if request is None or request.method not in _MUTATING_METHODS:
        return
    function_stack = request.scope.get("fastapi_function_astack")
    if function_stack is None:
        return

    async def _commit_on_success(exc_type, exc, _tb) -> bool:
        deferred = session.info.get(_COMMIT_AT_END_KEY)
        if exc_type is None and not deferred and session.is_active and session.in_transaction():
            await session.commit()
        return False

    function_stack.push_async_exit(_commit_on_success)


_COMMIT_AT_END_KEY = "commit_at_end"


def commit_at_end(session: AsyncSession) -> None:
    """For a streamed answer that keeps using the session: no early commit; get_db commits when the stream ends."""
    info = getattr(session, "info", None)
    if isinstance(info, dict):
        info[_COMMIT_AT_END_KEY] = True


def commits_at_end(session) -> bool:
    info = getattr(session, "info", None)
    return isinstance(info, dict) and bool(info.get(_COMMIT_AT_END_KEY))


async def get_db(request: Request = None) -> AsyncSession:  # type: ignore[assignment]
    round_trips.start()
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            # Once the pgvector version is known, settings ride on each transaction's first statement.
            if settings_probe_pending():
                await _apply_statement_timeout(session)
            _reapply_statement_timeout_per_transaction(session)
            _commit_before_response(request, session)
            yield session
            if session.is_active:
                if session.in_transaction():
                    try:
                        await session.commit()
                    except Exception:
                        await session.rollback()
                        raise
                _start_after_commit_hooks(session)
        except Exception:
            if session.is_active:
                await session.rollback()
            raise


async def check_db_schema() -> str | None:
    import asyncio

    engine = _get_engine()
    max_retries = 3

    for attempt in range(1, max_retries + 1):
        try:
            async with engine.connect() as conn:
                result = await conn.execute(sa_text("SELECT version_num FROM alembic_version"))
                revision = result.scalar_one_or_none()

            if revision:
                logger.info("Database reachable at migration %s.", revision)
            else:
                logger.error(
                    "Database has no Alembic revision. Run 'alembic upgrade head' "
                    "before serving traffic."
                )
            return revision

        except Exception as e:
            logger.warning("Database check failed (attempt %d/%d): %s", attempt, max_retries, e)
            if attempt < max_retries:
                await asyncio.sleep(5)

    logger.error(
        "Could not reach the database after %d attempts — starting anyway; requests will retry.",
        max_retries,
    )
    return None
