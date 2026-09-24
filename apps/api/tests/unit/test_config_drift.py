from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.config import Settings

API_ROOT = next(p for p in Path(__file__).parents if (p / "pyproject.toml").exists())
ENV_EXAMPLE = API_ROOT / ".env.example"

INTENTIONALLY_ABSENT: dict[str, str] = {
    "LLM_MAX_CONCURRENCY": "host-dependent; set per deployment",
    "EMBEDDING_DIMENSION": "fixed by the embedding model, not an operator choice",
}


def _parse_env_example() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in ENV_EXAMPLE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip()
    return values


def _tunable_fields() -> dict[str, object]:
    return {
        name: field.default
        for name, field in Settings.model_fields.items()
        if isinstance(field.default, (bool, int, float))
    }


def _coerce(raw: str, expected: object) -> object:
    if isinstance(expected, bool):
        return raw.lower() in ("1", "true", "yes", "on")
    if isinstance(expected, int):
        return int(raw)
    return float(raw)


@pytest.mark.parametrize("name", sorted(_tunable_fields()))
def test_tunable_is_documented_in_env_example(name: str) -> None:
    if name in INTENTIONALLY_ABSENT:
        pytest.skip(f"{name}: {INTENTIONALLY_ABSENT[name]}")

    assert name in _parse_env_example(), (
        f"{name} is a tunable in Settings (app/settings/) but is missing from .env.example. "
        f"An operator reading .env.example cannot discover it, and a deployment "
        f"that omits it silently inherits the code default. Add it there, or "
        f"add it to INTENTIONALLY_ABSENT with a reason."
    )


@pytest.mark.parametrize("name,default", sorted(_tunable_fields().items()))
def test_env_example_matches_code_default(name: str, default: object) -> None:
    if name in INTENTIONALLY_ABSENT:
        pytest.skip(f"{name}: {INTENTIONALLY_ABSENT[name]}")

    raw = _parse_env_example().get(name)
    if raw is None:
        pytest.skip("covered by test_tunable_is_documented_in_env_example")

    documented = _coerce(raw, default)
    assert documented == default, (
        f"{name} disagrees: the Settings default is {default!r}, "
        f".env.example documents {documented!r}. A deployment that does not set "
        f"this variable gets {default!r}, so .env.example is describing behaviour "
        f"the system does not have."
    )


def test_every_documented_tunable_is_read_by_code() -> None:
    app_dir = API_ROOT / "app"
    sources = "\n".join(
        path.read_text()
        for path in app_dir.rglob("*.py")
        if "__pycache__" not in str(path)
    )

    unread = [
        name
        for name in _tunable_fields()
        # The declaration in app/settings/ is one match; a second match means some code actually reads it.
        if len(re.findall(rf"\b{re.escape(name)}\b", sources)) < 2
    ]

    assert not unread, (
        f"These settings are declared but never read: {sorted(unread)}. "
        f"Either wire them up or delete them — configuration that affects "
        f"nothing still tells operators it does."
    )


def test_no_print_statements_in_application_code() -> None:
    import ast

    app_dir = API_ROOT / "app"
    offenders: list[str] = []

    for path in sorted(app_dir.rglob("*.py")):
        if "__pycache__" in str(path):
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "print"
            ):
                offenders.append(f"{path.relative_to(app_dir.parent)}:{node.lineno}")

    assert not offenders, (
        "print() found in application code: "
        + ", ".join(offenders)
        + ". Use logging — see app/core/observability/logging.py."
    )
