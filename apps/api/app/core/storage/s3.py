"""boto3 is imported lazily in the client factory; every SDK call runs in a worker thread."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any, Callable

from app.core.storage.base import (
    DEFAULT_CHUNK_BYTES,
    ObjectNotFound,
    ObjectStore,
    StorageUnavailable,
)
from app.core.storage.keys import validate_key


# NoSuchBucket is left out so a misconfigured bucket stays retryable, not a final "original missing".
# HeadObject returns no parsed code, hence 404 and NotFound.
_NOT_FOUND_CODES = frozenset({"NoSuchKey", "NotFound", "404"})


class S3ObjectStore(ObjectStore):
    backend = "s3"

    def __init__(
        self,
        *,
        bucket: str,
        prefix: str = "",
        client_factory: Callable[[], Any],
    ) -> None:
        if not bucket:
            raise StorageUnavailable(
                "STORAGE_S3_BUCKET is empty; the S3 backend has nowhere to write."
            )
        self._bucket = bucket
        self._prefix = prefix.strip("/")
        self._client_factory = client_factory
        self._client: Any | None = None

    def __repr__(self) -> str:  # pragma: no cover - diagnostics only
        return f"S3ObjectStore(bucket={self._bucket!r}, prefix={self._prefix!r})"

    def _object_key(self, key: str) -> str:
        validate_key(key)
        return f"{self._prefix}/{key}" if self._prefix else key

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = self._client_factory()
        return self._client

    async def _call(self, operation: str, **kwargs: Any) -> Any:
        client = self._get_client()
        try:
            return await asyncio.to_thread(getattr(client, operation), **kwargs)
        except Exception as exc:
            if _is_not_found(exc):
                raise ObjectNotFound(f"No stored object at {kwargs.get('Key')}.") from exc
            raise StorageUnavailable(f"S3 {operation} failed: {exc}") from exc

    async def put(
        self, key: str, data: bytes, *, content_type: str = "application/octet-stream"
    ) -> str:
        await self._call(
            "put_object",
            Bucket=self._bucket,
            Key=self._object_key(key),
            Body=data,
            ContentType=content_type,
        )
        return key

    async def stream(  # type: ignore[override]
        self, key: str, *, chunk_bytes: int = DEFAULT_CHUNK_BYTES
    ) -> AsyncIterator[bytes]:
        response = await self._call("get_object", Bucket=self._bucket, Key=self._object_key(key))
        body = response["Body"]
        try:
            while True:
                try:
                    chunk = await asyncio.to_thread(body.read, chunk_bytes)
                except Exception as exc:
                    raise StorageUnavailable(f"S3 read of {key} was interrupted: {exc}") from exc
                if not chunk:
                    return
                yield chunk
        finally:
            close = getattr(body, "close", None)
            if close is not None:
                await asyncio.to_thread(close)

    async def delete(self, key: str) -> bool:
        existed = await self.exists(key)
        await self._call("delete_object", Bucket=self._bucket, Key=self._object_key(key))
        return existed

    async def exists(self, key: str) -> bool:
        try:
            await self._call("head_object", Bucket=self._bucket, Key=self._object_key(key))
        except ObjectNotFound:
            return False
        return True


def _is_not_found(exc: BaseException) -> bool:
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        error = response.get("Error") or {}
        code = str(error.get("Code", ""))
        status = str((response.get("ResponseMetadata") or {}).get("HTTPStatusCode", ""))
        if code == "NoSuchBucket":
            return False
        if code in _NOT_FOUND_CODES or status == "404":
            return True
    return type(exc).__name__ in ("NoSuchKey", "404")


def boto3_client_factory(
    *,
    endpoint_url: str = "",
    region: str = "",
    access_key_id: str = "",
    secret_access_key: str = "",
) -> Callable[[], Any]:
    """Empty credentials are omitted so boto3's own chain (environment, instance role, IRSA) applies."""

    def build() -> Any:
        try:
            import boto3  # noqa: PLC0415 - deliberately lazy; see module docstring
        except ImportError as exc:  # pragma: no cover - depends on the environment
            raise StorageUnavailable(
                "STORAGE_BACKEND is 's3' but boto3 is not installed. "
                "Add boto3 to the API dependencies for this deployment."
            ) from exc

        options: dict[str, Any] = {}
        if endpoint_url:
            options["endpoint_url"] = endpoint_url
        if region:
            options["region_name"] = region
        if access_key_id and secret_access_key:
            options["aws_access_key_id"] = access_key_id
            options["aws_secret_access_key"] = secret_access_key
        return boto3.client("s3", **options)

    return build
