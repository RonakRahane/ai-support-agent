"""Not for production: an API container's disk is invisible to a worker in another container."""

from __future__ import annotations

import asyncio
import os
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

from app.core.storage.base import (
    DEFAULT_CHUNK_BYTES,
    InvalidKey,
    ObjectNotFound,
    ObjectStore,
    StorageUnavailable,
)
from app.core.storage.keys import validate_key


class LocalObjectStore(ObjectStore):
    backend = "local"

    def __init__(self, root: str | os.PathLike[str]) -> None:
        self._root = Path(root).expanduser().resolve()

    def __repr__(self) -> str:  # pragma: no cover - diagnostics only
        return f"LocalObjectStore(root={self._root})"

    @property
    def root(self) -> Path:
        return self._root

    def _resolve(self, key: str) -> Path:
        """Second containment check after validate_key, for a symlink inside the root that points outside it."""
        validate_key(key)
        candidate = (self._root / key).resolve()
        if candidate != self._root and self._root not in candidate.parents:
            raise InvalidKey(f"Storage key {key!r} resolves outside the storage root.")
        return candidate

    async def put(
        self, key: str, data: bytes, *, content_type: str = "application/octet-stream"
    ) -> str:
        path = self._resolve(key)
        await asyncio.to_thread(_write_atomically, path, data)
        return key

    async def stream(  # type: ignore[override]
        self, key: str, *, chunk_bytes: int = DEFAULT_CHUNK_BYTES
    ) -> AsyncIterator[bytes]:
        path = self._resolve(key)
        try:
            handle = await asyncio.to_thread(path.open, "rb")
        except FileNotFoundError as exc:
            raise ObjectNotFound(f"No stored original at {key}.") from exc
        except IsADirectoryError as exc:
            raise ObjectNotFound(f"No stored original at {key}.") from exc
        except OSError as exc:
            raise StorageUnavailable(f"Could not read {key}: {exc}") from exc

        try:
            while True:
                try:
                    chunk = await asyncio.to_thread(handle.read, chunk_bytes)
                except OSError as exc:
                    raise StorageUnavailable(f"Could not read {key}: {exc}") from exc
                if not chunk:
                    return
                yield chunk
        finally:
            await asyncio.to_thread(handle.close)

    async def delete(self, key: str) -> bool:
        path = self._resolve(key)
        try:
            return await asyncio.to_thread(_unlink_and_prune, path, self._root)
        except OSError as exc:
            raise StorageUnavailable(f"Could not delete {key}: {exc}") from exc

    async def exists(self, key: str) -> bool:
        path = self._resolve(key)
        return await asyncio.to_thread(path.is_file)


def _write_atomically(path: Path, data: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Temp file beside the destination: os.replace is atomic only within one filesystem.
        temporary = path.parent / f".{path.name}.{uuid.uuid4().hex}.part"
        try:
            temporary.write_bytes(data)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    except OSError as exc:
        raise StorageUnavailable(f"Could not write {path.name}: {exc}") from exc


def _unlink_and_prune(path: Path, root: Path) -> bool:
    existed = path.is_file()
    path.unlink(missing_ok=True)

    directory = path.parent
    while directory != root and root in directory.parents:
        try:
            directory.rmdir()
        except OSError:
            break
        directory = directory.parent

    return existed
