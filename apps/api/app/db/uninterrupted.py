"""A cancelled query makes SQLAlchemy drop its connection, so short work is shielded; the caller still sees the cancellation at once."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from typing import TypeVar

T = TypeVar("T")


async def finish_db_work(work: Awaitable[T]) -> T:
    task = asyncio.ensure_future(work)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        # Read its later error so it is never logged as unretrieved.
        task.add_done_callback(_consume_outcome)
        raise


def _consume_outcome(task: asyncio.Task) -> None:
    if not task.cancelled():
        task.exception()
