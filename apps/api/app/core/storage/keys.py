"""Keys come only from ids, never from an upload filename, and validate_key guards every backend call."""

from __future__ import annotations

import hashlib
import re
import uuid

from app.core.storage.base import InvalidKey

ORIGINALS_PREFIX = "originals"

_EXTENSION_BY_SOURCE_TYPE = {
    "pdf": ".pdf",
    "text": ".txt",
}

_CONTENT_TYPE_BY_SOURCE_TYPE = {
    "pdf": "application/pdf",
    "text": "text/plain; charset=utf-8",
}

# Starts alphanumeric so '.' and '..' cannot match; safe in URLs, S3 keys and every filesystem.
_SAFE_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")

MAX_KEY_LENGTH = 512


def safe_segment(value: str) -> str:
    if _SAFE_SEGMENT.fullmatch(value or ""):
        return value
    digest = hashlib.sha256((value or "").encode("utf-8")).hexdigest()[:32]
    return f"h_{digest}"


def extension_for(source_type: str) -> str:
    return _EXTENSION_BY_SOURCE_TYPE.get(source_type, "")


def content_type_for(source_type: str) -> str:
    return _CONTENT_TYPE_BY_SOURCE_TYPE.get(source_type, "application/octet-stream")


def original_key(*, user_id: str, source_id: uuid.UUID | str, source_type: str) -> str:
    key = "/".join((
        ORIGINALS_PREFIX,
        safe_segment(str(user_id)),
        safe_segment(str(source_id)),
        f"original{extension_for(source_type)}",
    ))
    return validate_key(key)


def is_stored_original(uri: str | None) -> bool:
    return bool(uri) and uri.startswith(f"{ORIGINALS_PREFIX}/")


def validate_key(key: str) -> str:
    if not key or len(key) > MAX_KEY_LENGTH:
        raise InvalidKey("Storage key is empty or too long.")
    if key.startswith("/") or key.endswith("/"):
        raise InvalidKey("Storage key must be a relative path with no trailing slash.")
    if "\\" in key or "\x00" in key:
        raise InvalidKey("Storage key contains a path separator or NUL this store rejects.")

    for segment in key.split("/"):
        if not _SAFE_SEGMENT.fullmatch(segment):
            raise InvalidKey(f"Storage key segment {segment!r} is not permitted.")

    return key
