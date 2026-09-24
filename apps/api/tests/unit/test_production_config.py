from __future__ import annotations

import io
import json
import logging
import re

import pytest

from app import config as config_module
from app.config import (
    ProductionConfigError,
    Settings,
    _check_production_config,
    get_settings,
    reset_settings_cache,
)
from app.config_checks import _names_this_machine, _production_config_problems
from app.core.observability.logging import ContextFilter, JsonFormatter

SENTINELS = {
    "ENCRYPTION_KEY": "c2VudGluZWwtZmVybmV0LWtleS1mb3ItdGVzdHMtMDE=",
    "OPENAI_API_KEY": "sk-sentinel-0000000000000000000000000000",
    "OPENROUTER_API_KEY": "sk-or-sentinel-1111111111111111111111",
    "COHERE_API_KEY": "sentinel-cohere-2222222222222222222222",
    "CLERK_WEBHOOK_SECRET": "whsec_sentinel3333333333333333333333",
    "POLAR_API_KEY": "polar_sentinel_4444444444444444444444",
    "POLAR_WEBHOOK_SECRET": "polar_whsec_sentinel55555555555555555",
    "SHOPIFY_API_SECRET": "shpss_sentinel666666666666666666666",
    "METRICS_SCRAPE_TOKEN": "sentinel-scrape-777777777777777777777",
}

SECRET_SHAPES = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bwhsec_[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bshp(at|ss|ca)_[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bpolar_[A-Za-z0-9_-]{16,}"),
]


def _production(**overrides) -> Settings:
    """Every field is explicit: Settings reads the repo .env, which must not decide these tests."""
    base = dict(
        APP_ENV="production",
        DEV_AUTH_BYPASS=False,
        DATABASE_URL="postgresql+asyncpg://real:real@db.example.com:5432/app",
        LLM_PROVIDER="openrouter",
        LLM_MODEL="a-model",
        OPENROUTER_API_KEY=SENTINELS["OPENROUTER_API_KEY"],
        ENCRYPTION_KEY=SENTINELS["ENCRYPTION_KEY"],
        CLERK_ISSUER="https://clerk.example.com",
        CORS_ORIGINS="https://app.example.com",
        AGENT_ENABLE_COMMERCE_TOOLS=False,
        BILLING_ENABLED=False,
        STORAGE_BACKEND="s3",
        STORAGE_S3_BUCKET="merchant-originals",
        SHOPIFY_API_KEY="",
        SHOPIFY_API_SECRET="",
        POLAR_API_KEY="",
        POLAR_WEBHOOK_SECRET="",
        COHERE_API_KEY=SENTINELS["COHERE_API_KEY"],
        CLERK_WEBHOOK_SECRET=SENTINELS["CLERK_WEBHOOK_SECRET"],
        REDIS_URL="redis://redis:6379/0",
        POLAR_SUCCESS_URL="https://app.example.com/billing?checkout=success",
    )
    base.update(overrides)
    return Settings(**base)


def test_a_complete_production_configuration_starts():
    _check_production_config(_production())


@pytest.mark.parametrize(
    "removed,expected",
    [
        ({"ENCRYPTION_KEY": ""}, "ENCRYPTION_KEY"),
        ({"CLERK_ISSUER": None}, "CLERK_ISSUER"),
        ({"CORS_ORIGINS": "*"}, "CORS_ORIGINS"),
        ({"CORS_ORIGINS": ""}, "CORS_ORIGINS"),
        ({"OPENROUTER_API_KEY": ""}, "OPENROUTER_API_KEY"),
        (
            {"DATABASE_URL": "postgresql+asyncpg://support_agent:support_agent_dev@localhost:5432/support_agent"},
            "DATABASE_URL",
        ),
    ],
)
def test_production_refuses_to_start_and_names_what_is_missing(removed, expected):
    with pytest.raises(ProductionConfigError) as refused:
        _check_production_config(_production(**removed))

    assert expected in str(refused.value)


def test_the_refusal_lists_every_problem_at_once():
    with pytest.raises(ProductionConfigError) as refused:
        _check_production_config(
            _production(
                ENCRYPTION_KEY="",
                CLERK_ISSUER=None,
                CORS_ORIGINS="*",
                OPENROUTER_API_KEY="",
            )
        )

    message = str(refused.value)
    for name in ("ENCRYPTION_KEY", "CLERK_ISSUER", "CORS_ORIGINS", "OPENROUTER_API_KEY"):
        assert name in message


def test_an_enabled_feature_that_cannot_work_stops_the_deploy():
    with pytest.raises(ProductionConfigError) as commerce:
        _check_production_config(_production(AGENT_ENABLE_COMMERCE_TOOLS=True))
    assert "AGENT_ENABLE_COMMERCE_TOOLS" in str(commerce.value)

    with pytest.raises(ProductionConfigError) as billing:
        _check_production_config(
            _production(BILLING_ENABLED=True, POLAR_API_KEY=SENTINELS["POLAR_API_KEY"])
        )
    assert "POLAR_WEBHOOK_SECRET" in str(billing.value)


def test_a_feature_left_off_needs_no_credentials():
    _check_production_config(_production(AGENT_ENABLE_COMMERCE_TOOLS=False, BILLING_ENABLED=False))


def test_ollama_needs_no_api_key():
    _check_production_config(_production(LLM_PROVIDER="ollama", OPENROUTER_API_KEY=""))


@pytest.mark.parametrize(
    "overrides,expected",
    [
        ({"COHERE_API_KEY": ""}, "COHERE_API_KEY"),
        ({"CLERK_WEBHOOK_SECRET": None}, "CLERK_WEBHOOK_SECRET"),
        ({"CLERK_WEBHOOK_SECRET": ""}, "CLERK_WEBHOOK_SECRET"),
        ({"REDIS_URL": "redis://localhost:6379/0"}, "REDIS_URL"),
        ({"REDIS_URL": "redis://127.0.0.1:6379/0"}, "REDIS_URL"),
        ({"REDIS_URL": "redis://[::1]:6379/0"}, "REDIS_URL"),
        ({"REDIS_URL": "redis://0.0.0.0:6379/0"}, "REDIS_URL"),
        ({"REDIS_URL": "rediss://default:pw@LOCALHOST:6380/1"}, "REDIS_URL"),
        ({"REDIS_URL": ""}, "REDIS_URL"),
        (
            {"BILLING_ENABLED": True, "POLAR_API_KEY": "k", "POLAR_WEBHOOK_SECRET": "s",
             "POLAR_SUCCESS_URL": "http://localhost:3000/billing?checkout=success"},
            "POLAR_SUCCESS_URL",
        ),
        (
            {"BILLING_ENABLED": True, "POLAR_API_KEY": "k", "POLAR_WEBHOOK_SECRET": "s",
             "POLAR_SUCCESS_URL": "http://127.0.0.1:3000/billing"},
            "POLAR_SUCCESS_URL",
        ),
    ],
)
def test_cohere_clerk_redis_polar_misconfig_stops_deploy(overrides, expected):
    with pytest.raises(ProductionConfigError) as refused:
        _check_production_config(_production(**overrides))

    message = str(refused.value)
    assert expected in message
    assert message.count("\n  - ") == 1, message


@pytest.mark.parametrize(
    "overrides",
    [
        {"REDIS_URL": "redis://localhost.example.com:6379/0"},
        {"REDIS_URL": "rediss://default:pw@red-abc123.render.com:6379"},
        {"REDIS_URL": "redis://10.0.0.5:6379/0"},
        {"BILLING_ENABLED": False, "POLAR_SUCCESS_URL": "http://localhost:3000/billing"},
    ],
)
def test_no_false_refusal_for_a_setting_that_cannot_fail(overrides):
    _check_production_config(_production(**overrides))


@pytest.mark.parametrize(
    "url,local",
    [
        ("redis://localhost:6379/0", True),
        ("redis://127.0.0.1:6379", True),
        ("redis://127.0.0.2:6379", True),
        ("redis://[::1]:6379/0", True),
        ("redis://0.0.0.0:6379", True),
        ("redis://[::]:6379", True),
        ("redis://[::ffff:127.0.0.1]:6379", True),
        ("http://app.localhost:3000/billing", True),
        ("http://localhost./billing", True),
        ("localhost:6379", True),
        ("redis://redis:6379/0", False),
        ("redis://localhost.example.com", False),
        ("redis://10.0.0.5:6379", False),
        ("https://app.example.com/billing", False),
        ("unix:///var/run/redis.sock", False),
        ("redis://[::1:6379", False),
        ("", False),
    ],
)
def test_names_this_machine(url, local):
    assert _names_this_machine(url) is local


def test_in_development_the_checks_are_warnings_not_refusals(caplog):
    dev = Settings(
        APP_ENV="development",
        COHERE_API_KEY="",
        CLERK_WEBHOOK_SECRET=None,
        REDIS_URL="redis://localhost:6379/0",
        BILLING_ENABLED=True,
        POLAR_SUCCESS_URL="http://localhost:3000/billing?checkout=success",
    )

    with caplog.at_level(logging.WARNING, logger="app.config"):
        _check_production_config(dev)

    warned = "\n".join(record.getMessage() for record in caplog.records)
    for name in ("COHERE_API_KEY", "CLERK_WEBHOOK_SECRET", "REDIS_URL", "POLAR_SUCCESS_URL"):
        assert name in warned, name


def test_the_messages_name_the_variable_and_quote_no_value():
    problems = _production_config_problems(
        _production(
            REDIS_URL="rediss://default:sentinel-redis-password-8888@localhost:6380/0",
            BILLING_ENABLED=True,
            POLAR_API_KEY=SENTINELS["POLAR_API_KEY"],
            POLAR_WEBHOOK_SECRET=SENTINELS["POLAR_WEBHOOK_SECRET"],
            POLAR_SUCCESS_URL="http://localhost:3000/billing?sentinel-query-9999",
        )
    )
    text = "\n".join(problems)
    assert "REDIS_URL" in text and "POLAR_SUCCESS_URL" in text
    assert "sentinel-redis-password-8888" not in text
    assert "sentinel-query-9999" not in text
    _assert_no_secret(text)


def test_a_half_filled_development_env_still_boots(caplog):
    empty = Settings(
        APP_ENV="development",
        ENCRYPTION_KEY="",
        CLERK_ISSUER=None,
        CORS_ORIGINS="*",
        LLM_PROVIDER="openrouter",
        OPENROUTER_API_KEY="",
    )

    with caplog.at_level(logging.WARNING, logger="app.config"):
        _check_production_config(empty)

    warned = "\n".join(record.getMessage() for record in caplog.records)
    assert "ENCRYPTION_KEY" in warned
    assert "CLERK_ISSUER" in warned


def test_an_unsafe_production_configuration_is_never_cached(monkeypatch):
    monkeypatch.setattr(config_module, "_settings", None)
    monkeypatch.setattr(
        config_module, "Settings", lambda: _production(ENCRYPTION_KEY="", CLERK_ISSUER=None)
    )

    with pytest.raises(ProductionConfigError):
        get_settings()

    assert config_module._settings is None


class _Capture:
    def __init__(self) -> None:
        self.buffer = io.StringIO()
        self.handler = logging.StreamHandler(self.buffer)
        self.handler.setFormatter(JsonFormatter())
        self.handler.addFilter(ContextFilter())

    def __enter__(self) -> _Capture:
        root = logging.getLogger()
        self._saved_handlers = root.handlers[:]
        self._saved_level = root.level
        root.handlers = [self.handler]
        root.setLevel(logging.DEBUG)
        return self

    def __exit__(self, *_exc) -> None:
        root = logging.getLogger()
        root.handlers = self._saved_handlers
        root.setLevel(self._saved_level)

    @property
    def text(self) -> str:
        return self.buffer.getvalue()

    def records(self) -> list[dict]:
        return [json.loads(line) for line in self.text.splitlines() if line.strip()]


def _assert_no_secret(emitted: str) -> None:
    for name, value in SENTINELS.items():
        assert value not in emitted, f"{name}'s value reached the log output"
    for shape in SECRET_SHAPES:
        found = shape.search(emitted)
        assert not found, f"a secret-shaped token reached the log output: {found.group()[:12]}…"


def test_startup_logging_never_emits_a_secret(monkeypatch):
    monkeypatch.setattr(config_module, "_settings", None)
    monkeypatch.setattr(
        config_module,
        "Settings",
        lambda: _production(
            OPENAI_API_KEY=SENTINELS["OPENAI_API_KEY"],
            COHERE_API_KEY=SENTINELS["COHERE_API_KEY"],
            CLERK_WEBHOOK_SECRET=SENTINELS["CLERK_WEBHOOK_SECRET"],
            SHOPIFY_API_SECRET=SENTINELS["SHOPIFY_API_SECRET"],
            METRICS_SCRAPE_TOKEN=SENTINELS["METRICS_SCRAPE_TOKEN"],
        ),
    )

    with _Capture() as captured:
        get_settings()

    monkeypatch.setattr(config_module, "_settings", None)

    assert captured.records(), "startup logged nothing — the test proves nothing"
    _assert_no_secret(captured.text)


def test_the_production_refusal_names_variables_without_quoting_values(monkeypatch):
    monkeypatch.setattr(config_module, "_settings", None)
    monkeypatch.setattr(
        config_module,
        "Settings",
        lambda: _production(
            CLERK_ISSUER=None,
            CORS_ORIGINS="*",
            BILLING_ENABLED=True,
            POLAR_API_KEY=SENTINELS["POLAR_API_KEY"],
            OPENAI_API_KEY=SENTINELS["OPENAI_API_KEY"],
            SHOPIFY_API_SECRET=SENTINELS["SHOPIFY_API_SECRET"],
        ),
    )

    with _Capture() as captured:
        try:
            get_settings()
        except ProductionConfigError:
            logging.getLogger("startup").exception("Startup refused")

    monkeypatch.setattr(config_module, "_settings", None)

    emitted = captured.text
    assert "CLERK_ISSUER" in emitted
    assert "CORS_ORIGINS" in emitted
    assert "POLAR_WEBHOOK_SECRET" in emitted
    _assert_no_secret(emitted)


def test_a_secret_in_extra_would_be_caught(monkeypatch):
    with _Capture() as captured:
        logging.getLogger("app.test").info(
            "Connected to the provider.", extra={"api_key": SENTINELS["OPENAI_API_KEY"]}
        )

    with pytest.raises(AssertionError):
        _assert_no_secret(captured.text)


@pytest.fixture(autouse=True)
def _restore_settings_cache():
    yield
    reset_settings_cache()


@pytest.mark.parametrize("env", ["development", "dev", "local", "test", "ci"])
def test_recognised_dev_envs_are_not_production(env: str) -> None:
    assert Settings(LLM_PROVIDER="ollama", LLM_MODEL="t", APP_ENV=env).is_production is False


@pytest.mark.parametrize("env", ["production", "prod", "staging", "prUduction", "", "   "])
def test_an_unrecognised_or_blank_env_is_treated_as_production(env: str) -> None:
    assert Settings(LLM_PROVIDER="ollama", LLM_MODEL="t", APP_ENV=env).is_production is True
