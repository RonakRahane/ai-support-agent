from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass

CAPACITY = 2000
MESSAGE_CHARS = 600


@dataclass(frozen=True)
class LogLine:
    at: float
    level: str
    logger: str
    message: str
    request_id: str | None


class RingBufferHandler(logging.Handler):
    def __init__(self, capacity: int = CAPACITY) -> None:
        super().__init__(level=logging.INFO)
        self._lines: deque[LogLine] = deque(maxlen=capacity)
        self._lock = threading.Lock()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 — a bad format string must not kill logging
            message = str(record.msg)
        if record.exc_info and record.exc_info[1] is not None:
            message = f"{message} — {type(record.exc_info[1]).__name__}: {record.exc_info[1]}"
        line = LogLine(
            at=record.created,
            level=record.levelname,
            logger=record.name,
            message=message[:MESSAGE_CHARS],
            request_id=getattr(record, "request_id", None),
        )
        with self._lock:
            self._lines.append(line)

    def recent(self, *, limit: int = 200, min_level: str = "INFO", contains: str = "") -> list[dict]:
        floor = logging.getLevelName(min_level.upper()) if isinstance(min_level, str) else min_level
        floor = floor if isinstance(floor, int) else logging.INFO
        needle = (contains or "").lower()
        with self._lock:
            lines = list(self._lines)
        out: list[dict] = []
        for line in reversed(lines):
            if logging.getLevelName(line.level) < floor:
                continue
            if needle and needle not in line.message.lower() and needle not in line.logger.lower():
                continue
            out.append(asdict(line))
            if len(out) >= limit:
                break
        return out


_HANDLER: RingBufferHandler | None = None
_STARTED_AT = time.time()


def install() -> RingBufferHandler:
    global _HANDLER
    if _HANDLER is None:
        _HANDLER = RingBufferHandler()
        logging.getLogger().addHandler(_HANDLER)
    return _HANDLER


def recent_log_lines(*, limit: int = 200, min_level: str = "INFO", contains: str = "") -> dict:
    handler = install()
    return {
        "lines": handler.recent(limit=limit, min_level=min_level, contains=contains),
        "capacity": handler._lines.maxlen,
        "process_started_at": _STARTED_AT,
    }
