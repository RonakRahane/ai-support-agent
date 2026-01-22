from __future__ import annotations

from sqlalchemy.exc import DBAPIError, PendingRollbackError

# The connection itself went away (sleep, network blip, server restart).
_DROPPED = ("ConnectionDoesNotExistError", "connection was closed", "connection is closed", "ConnectionResetError")
# SQLAlchemy raises this on the next statement once a dropped connection has invalidated the transaction.
_INVALIDATED = "Can't reconnect until invalid transaction is rolled back"


def is_transient_db_error(exc: BaseException | None) -> bool:
    if isinstance(exc, PendingRollbackError):
        return _INVALIDATED in str(exc)
    if isinstance(exc, DBAPIError):
        return bool(exc.connection_invalidated) or any(marker in str(exc) for marker in _DROPPED)
    return False


def reraise_if_transient(exc: BaseException) -> None:
    """Best-effort reads call this so a dead connection ends the request instead of being skipped."""
    if is_transient_db_error(exc):
        raise exc
