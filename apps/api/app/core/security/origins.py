from __future__ import annotations

from urllib.parse import urlsplit

ORIGIN_ALLOWLIST_KEY = "allowed_origins"


_DEFAULT_PORTS = {"http": "80", "https": "443"}


def normalise_origin(value: str | None) -> str | None:
    if not value:
        return None

    candidate = value.strip()
    if not candidate or candidate.lower() == "null":
        return None

    if "://" not in candidate:
        candidate = f"https://{candidate}"

    parts = urlsplit(candidate)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None

    host = parts.hostname.lower()
    try:
        port = parts.port
    except ValueError:
        return None

    if port is None or str(port) == _DEFAULT_PORTS[parts.scheme]:
        return f"{parts.scheme}://{host}"
    return f"{parts.scheme}://{host}:{port}"


def normalise_entry(raw: str | None) -> str | None:
    if not raw:
        return None
    candidate = raw.strip()
    if not candidate or candidate.lower() == "null" or any(c.isspace() for c in candidate):
        return None

    scheme, separator, rest = candidate.partition("://")
    if not separator:
        scheme, rest = "", candidate
    scheme = scheme.lower()
    if scheme and scheme not in ("http", "https"):
        return None

    wildcard = rest.startswith("*.")
    if wildcard:
        rest = rest[2:]
    if not rest or rest.startswith(("*", ".")):
        return None

    typed_port = ""
    if not scheme and ":" in rest.split("/")[0].rsplit("]", 1)[-1]:
        typed_port = rest.split("/")[0].rsplit(":", 1)[-1]
        if not typed_port.isdigit():
            return None
        if typed_port == "80":
            scheme = "http"
        elif typed_port == "443":
            scheme = "https"

    normalised = normalise_origin(f"{scheme or 'https'}://{rest}")
    if not normalised:
        return None
    host_port = normalised.partition("://")[2]
    if not scheme and typed_port and ":" not in host_port:
        host_port = f"{host_port}:{int(typed_port)}"
    prefix = "*." if wildcard else ""
    return f"{scheme}://{prefix}{host_port}" if scheme else f"{prefix}{host_port}"


def _matches(pattern: str, origin: str) -> bool:
    entry = normalise_entry(pattern)
    if not entry:
        return False
    entry_scheme, separator, rest = entry.partition("://")
    if not separator:
        entry_scheme, rest = "", entry

    wildcard = rest.startswith("*.")
    if wildcard:
        rest = rest[2:]

    origin_scheme, _, origin_host = origin.partition("://")
    if entry_scheme and origin_scheme != entry_scheme:
        return False
    if not wildcard:
        return origin_host == rest

    # The leading dot matters: without it *.shop.com would match evilshop.com. The bare apex must be registered itself.
    return origin_host.endswith(f".{rest}")


def registered_origins(agent) -> list[str]:
    config = getattr(agent, "config", None) or {}
    entries = config.get(ORIGIN_ALLOWLIST_KEY) or []
    if isinstance(entries, str):
        entries = [entries]
    return [entry for entry in entries if isinstance(entry, str) and entry.strip()]
