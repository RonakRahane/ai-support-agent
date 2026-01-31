"""StorageUnavailable is temporary, ObjectNotFound is final, InvalidKey means a bug or an attack."""

from __future__ import annotations

import abc
from collections.abc import AsyncIterator

DEFAULT_CHUNK_BYTES = 1024 * 1024


class StorageError(RuntimeError):
    """Base for every object store failure."""


class StorageUnavailable(StorageError):
    """The store could not be reached or could not complete the operation."""


class ObjectNotFound(StorageError):
    """The key does not exist. Retrying will not change that."""


class InvalidKey(StorageError):
    """The key is not one this store will accept — see `keys.validate_key`."""


class ObjectStore(abc.ABC):
    backend: str = "unknown"

    @abc.abstractmethod
    async def put(
        self, key: str, data: bytes, *, content_type: str = "application/octet-stream"
    ) -> str:
        """Store `data` under `key`, overwriting. Returns the key."""

    @abc.abstractmethod
    def stream(self, key: str, *, chunk_bytes: int = DEFAULT_CHUNK_BYTES) -> AsyncIterator[bytes]:
        """Yield the object's bytes in order. Raises `ObjectNotFound` if absent."""

    @abc.abstractmethod
    async def delete(self, key: str) -> bool:
        """Deleting an absent object succeeds, so deletion paths converge and retried deletes never raise."""

    @abc.abstractmethod
    async def exists(self, key: str) -> bool:
        """Whether the key resolves to an object."""

    async def get(self, key: str) -> bytes:
        buffer = bytearray()
        async for chunk in self.stream(key):
            buffer.extend(chunk)
        return bytes(buffer)
