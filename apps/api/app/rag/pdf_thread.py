"""MuPDF is single-threaded, so every PyMuPDF call runs on one background thread."""

from __future__ import annotations

import asyncio
import os
import queue
import threading
from collections.abc import Callable
from concurrent.futures import Future
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
T = TypeVar("T")

THREAD_NAME = "pymupdf"


class _OneThread:
    def __init__(self, name: str) -> None:
        self._name = name
        self._reset()

    def _reset(self) -> None:
        self._start_lock = threading.Lock()
        self._calls: queue.SimpleQueue = queue.SimpleQueue()
        self._thread: threading.Thread | None = None

    def submit(self, fn: Callable[..., T], /, *args, **kwargs) -> Future:
        future: Future = Future()
        self._calls.put((future, fn, args, kwargs))
        # Started under a lock so only one thread ever exists, and assigned before start() so a call that
        # re-dispatches sees itself on this thread instead of queueing behind itself.
        if self._thread is None:
            with self._start_lock:
                if self._thread is None:
                    self._thread = threading.Thread(
                        target=self._drain, name=self._name, daemon=True
                    )
                    self._thread.start()
        return future

    def is_current(self) -> bool:
        return self._thread is not None and threading.current_thread() is self._thread

    @property
    def ident(self) -> int | None:
        return self._thread.ident if self._thread is not None else None

    def _drain(self) -> None:
        while True:
            future, fn, args, kwargs = self._calls.get()
            if future.set_running_or_notify_cancel():
                try:
                    result = fn(*args, **kwargs)
                except BaseException as exc:
                    future.set_exception(exc)
                else:
                    future.set_result(result)
                    del result
            del future, fn, args, kwargs


_worker = _OneThread(THREAD_NAME)

# A forked child inherits a handle to a thread that does not exist there; reset so its first PDF call starts one.
os.register_at_fork(after_in_child=_worker._reset)


def on_pdf_thread() -> bool:
    return _worker.is_current()


def thread_ident() -> int | None:
    return _worker.ident


def call(fn: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> T:
    if _worker.is_current():
        return fn(*args, **kwargs)
    return _worker.submit(fn, *args, **kwargs).result()


async def run(fn: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> T:
    return await asyncio.wrap_future(_worker.submit(fn, *args, **kwargs))
