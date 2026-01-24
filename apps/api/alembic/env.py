import asyncio
import logging
import os
from logging.config import fileConfig
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool
from alembic import context

from dotenv import load_dotenv
load_dotenv()

config = context.config

def clean_asyncpg_url(url: str) -> str:
    if not url:
        return url
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)

    parsed = urlparse(url)
    if not parsed.query:
        return url

    query_params = parse_qs(parsed.query)
    valid_params = {}
    for key, val in query_params.items():
        if key == "sslmode":
            ssl_val = val[0]
            if ssl_val in ("disable", "allow", "prefer"):
                valid_params["ssl"] = ["disable"]
            else:
                valid_params["ssl"] = ["require"]
        elif key in ("ssl", "timeout", "command_timeout", "statement_cache_size", "direct_connection"):
            valid_params[key] = val

    new_query = urlencode(valid_params, doseq=True)
    return urlunparse((
        parsed.scheme,
        parsed.netloc,
        parsed.path,
        parsed.params,
        new_query,
        parsed.fragment
    ))

def direct_endpoint(url: str) -> str:
    """Use the direct host: a transaction pooler would silently drop the session-level lock."""
    override = os.environ.get("ALEMBIC_DATABASE_URL")
    if override:
        return override
    return url.replace("-pooler.", ".", 1) if "-pooler." in url else url


db_url = os.environ.get("DATABASE_URL", "")
if db_url:
    config.set_main_option("sqlalchemy.url", clean_asyncpg_url(direct_endpoint(db_url)))

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

from app.db.base import Base
import app.db.models  # registers every model on the metadata
from app.db.migration_filters import include_object
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        # Never propose dropping objects the models do not declare.
        include_object=include_object,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


logger = logging.getLogger("alembic.env")

# Every replica migrates on boot; a session-level lock (it outlives Alembic's transaction) makes the others wait.
MIGRATION_LOCK_KEY = int.from_bytes(b"alembic", "big")

# Caps waits on table locks, which block every later query on that table; a timeout rolls the whole run back.
LOCK_TIMEOUT = os.environ.get("ALEMBIC_LOCK_TIMEOUT") or "30s"


def _take_migration_lock(connection) -> None:
    """Lock first, then lock_timeout, then commit: Alembic never commits a connection it got mid-transaction."""
    params = {"key": MIGRATION_LOCK_KEY}
    if not connection.execute(text("SELECT pg_try_advisory_lock(:key)"), params).scalar():
        logger.info("Another process is migrating this database; waiting for it to finish.")
        connection.execute(text("SELECT pg_advisory_lock(:key)"), params)
    connection.execute(
        text("SELECT set_config('lock_timeout', :timeout, false)"), {"timeout": LOCK_TIMEOUT}
    )
    connection.commit()


def _release_migration_lock(connection) -> None:
    """Release the lock; never raises, so it cannot mask the migration's own error."""
    try:
        held = connection.execute(
            text("SELECT pg_advisory_unlock(:key)"), {"key": MIGRATION_LOCK_KEY}
        ).scalar()
        connection.commit()
    except Exception:  # noqa: BLE001 - see the docstring
        logger.warning(
            "Could not release the migration lock; closing the connection will.", exc_info=True
        )
        return
    if not held:
        logger.warning(
            "This session did not hold the migration lock it took. The migration connection "
            "is probably going through a transaction pooler; point ALEMBIC_DATABASE_URL at "
            "the direct endpoint."
        )


def do_run_migrations(connection):
    _take_migration_lock(connection)
    try:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # Never propose dropping objects the models do not declare.
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == "55P03":  # lock_not_available
            logger.error(
                "A migration waited longer than ALEMBIC_LOCK_TIMEOUT (%s) for a table lock "
                "and was cancelled. Nothing from this run was applied. Deploy again once the "
                "long-running query holding the lock has finished.",
                LOCK_TIMEOUT,
            )
        raise
    finally:
        _release_migration_lock(connection)


async def run_async_migrations() -> None:
    """Dedicated engine on the direct endpoint: a pooler breaks session locks and leaks search_path."""
    from app.db.base import build_connection_config

    url, connect_args = build_connection_config(
        direct_endpoint(os.environ.get("DATABASE_URL", ""))
    )
    connect_args = {**connect_args, "server_settings": {"search_path": "public"}}

    connectable = create_async_engine(url, poolclass=NullPool, connect_args=connect_args)
    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
