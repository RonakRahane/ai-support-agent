import logging

from sqlalchemy import text as sa_text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


_pgvector_iterative_scan: bool | None = None

_PGVECTOR_ITERATIVE_SCAN_SINCE = (0, 8, 0)


def _pgvector_has_iterative_scan(extversion: str | None) -> bool:
    import re

    match = re.match(r"\s*(\d+)\.(\d+)(?:\.(\d+))?", extversion or "")
    if match is None:
        return False
    version = tuple(int(part or 0) for part in match.groups())
    return version >= _PGVECTOR_ITERATIVE_SCAN_SINCE


def settings_probe_pending() -> bool:
    return _pgvector_iterative_scan is None


async def _server_has_iterative_scan(session: AsyncSession) -> bool:
    """Before pgvector 0.8.0, hnsw.* names error once its library loads (reserved prefix); gate by version."""
    global _pgvector_iterative_scan
    if _pgvector_iterative_scan is None:
        extversion = (
            await session.execute(
                sa_text("SELECT extversion FROM pg_catalog.pg_extension WHERE extname = 'vector'")
            )
        ).scalar()
        supported = _pgvector_has_iterative_scan(extversion)
        if not supported:
            logger.warning(
                "pgvector %s has no iterative index scans (0.8.0+): a tenant-filtered "
                "vector search that uses the HNSW index can return fewer rows than it asked for.",
                extversion or "(not installed)",
            )
        _pgvector_iterative_scan = supported
    return _pgvector_iterative_scan


def _transaction_settings_sql(*, hnsw: bool) -> str:
    """Uses transaction-local set_config because a transaction pooler ignores connection-level settings."""
    from app.config import get_settings

    settings = get_settings()
    values: list[tuple[str, object]] = [
        ("statement_timeout", int(settings.DB_STATEMENT_TIMEOUT_MS)),
    ]
    if hnsw:
        values += [
            ("hnsw.iterative_scan", settings.RAG_HNSW_ITERATIVE_SCAN),
            ("hnsw.ef_search", int(settings.RAG_HNSW_EF_SEARCH)),
            ("hnsw.max_scan_tuples", int(settings.RAG_HNSW_MAX_SCAN_TUPLES)),
        ]
    return "SELECT " + ", ".join(
        f"set_config('{name}', '{value}', true)" for name, value in values
    )


async def _apply_statement_timeout(session: AsyncSession) -> None:
    hnsw = await _server_has_iterative_scan(session)
    await session.execute(sa_text(_transaction_settings_sql(hnsw=hnsw)))


def _reapply_statement_timeout_per_transaction(session: AsyncSession) -> None:
    from sqlalchemy import event

    statement = sa_text(_transaction_settings_sql(hnsw=_pgvector_iterative_scan is True))

    def _on_begin(_session, _transaction, connection):
        if not _transaction.nested:
            connection.execute(statement)

    event.listen(session.sync_session, "after_begin", _on_begin)


async def apply_request_settings(session: AsyncSession) -> None:
    await _apply_statement_timeout(session)
    _reapply_statement_timeout_per_transaction(session)
