from __future__ import annotations

import logging

from app.core.storage.base import (
    DEFAULT_CHUNK_BYTES,
    InvalidKey,
    ObjectNotFound,
    ObjectStore,
    StorageError,
    StorageUnavailable,
)
from app.core.storage.keys import (
    ORIGINALS_PREFIX,
    content_type_for,
    is_stored_original,
    original_key,
    validate_key,
)
from app.core.storage.local import LocalObjectStore
from app.core.storage.s3 import S3ObjectStore, boto3_client_factory

logger = logging.getLogger(__name__)

_store: ObjectStore | None = None


def build_object_store(settings=None) -> ObjectStore:
    from app.config import get_settings

    settings = settings or get_settings()
    backend = (settings.STORAGE_BACKEND or "local").strip().casefold()

    if backend == "local":
        return LocalObjectStore(settings.STORAGE_LOCAL_ROOT)

    if backend == "s3":
        return S3ObjectStore(
            bucket=settings.STORAGE_S3_BUCKET,
            prefix=settings.STORAGE_S3_PREFIX,
            client_factory=boto3_client_factory(
                endpoint_url=settings.STORAGE_S3_ENDPOINT_URL,
                region=settings.STORAGE_S3_REGION,
                access_key_id=settings.STORAGE_S3_ACCESS_KEY_ID,
                secret_access_key=settings.STORAGE_S3_SECRET_ACCESS_KEY,
            ),
        )

    # No silent fallback to local: a mistyped s3 would write originals to the container disk and lose them on restart.
    raise StorageError(
        f"STORAGE_BACKEND={backend!r} is not a known backend. Use 'local' or 's3'."
    )


def get_object_store() -> ObjectStore:
    global _store
    if _store is None:
        _store = build_object_store()
        logger.info("Object storage backend: %s", _store.backend)
    return _store


def set_object_store(store: ObjectStore | None) -> None:
    global _store
    _store = store


__all__ = [
    "DEFAULT_CHUNK_BYTES",
    "InvalidKey",
    "LocalObjectStore",
    "ORIGINALS_PREFIX",
    "ObjectNotFound",
    "ObjectStore",
    "S3ObjectStore",
    "StorageError",
    "StorageUnavailable",
    "boto3_client_factory",
    "build_object_store",
    "content_type_for",
    "get_object_store",
    "is_stored_original",
    "original_key",
    "set_object_store",
    "validate_key",
]
