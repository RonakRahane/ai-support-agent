"""Per-process cache: call forget() whenever a users row is deleted."""

from __future__ import annotations

import time

# Kept short: a stale entry breaks later inserts' foreign keys, while a miss only re-runs the upsert.
TTL_SECONDS = 600

_seen: dict[str, float] = {}


def is_known(user_id: str) -> bool:
    seen_at = _seen.get(user_id)
    if seen_at is None:
        return False
    if time.monotonic() - seen_at > TTL_SECONDS:
        del _seen[user_id]
        return False
    return True


def mark_known(user_id: str) -> None:
    _seen[user_id] = time.monotonic()


def forget(user_id: str) -> None:
    _seen.pop(user_id, None)


def clear() -> None:
    _seen.clear()
