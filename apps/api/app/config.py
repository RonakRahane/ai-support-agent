"""A production process refuses to start when configuration is missing or unsafe."""

from __future__ import annotations

import logging

from pydantic_settings import BaseSettings

from app.config_checks import _production_config_problems, _production_config_warnings
from app.settings.agent import AgentSettings
from app.settings.billing import BillingSettings
from app.settings.improvement import ImprovementSettings
from app.settings.limits import LimitSettings
from app.settings.llm import LLMSettings
from app.settings.platform import PlatformSettings
from app.settings.rag import RagSettings
from app.settings.shopify import ShopifySettings

logger = logging.getLogger(__name__)


class Settings(
    BillingSettings,
    ShopifySettings,
    LimitSettings,
    RagSettings,
    ImprovementSettings,
    AgentSettings,
    LLMSettings,
    PlatformSettings,
    BaseSettings,
):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        loaded = Settings()
        logging.basicConfig(
            level=getattr(logging, loaded.LOG_LEVEL.upper(), logging.INFO),
            format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
        )
        logger.info(
            "Config loaded: provider=%s model=%s env=%s agent_runtime=%s commerce_tools=%s billing=%s",
            loaded.LLM_PROVIDER,
            loaded.LLM_MODEL,
            loaded.APP_ENV,
            loaded.AGENT_RUNTIME_ENABLED,
            loaded.AGENT_ENABLE_COMMERCE_TOOLS,
            loaded.BILLING_ENABLED,
        )
        _check_production_config(loaded)
        _log_effective_overrides(loaded)
        _settings = loaded
    return _settings


def _log_effective_overrides(settings: Settings) -> None:
    overrides = []
    for name, field in type(settings).model_fields.items():
        default = field.default
        if not isinstance(default, (bool, int, float)):
            continue
        actual = getattr(settings, name)
        if actual != default:
            overrides.append(f"{name}={actual} (default {default})")

    if overrides:
        logger.info("Config overrides in effect: %s", "; ".join(sorted(overrides)))


class ProductionConfigError(RuntimeError):
    """Production is missing a secret, or is still carrying a development default."""


def _check_production_config(settings: Settings) -> None:
    if not settings.is_production:
        _warn_on_unsafe_development_config(settings)
        return

    for warning in _production_config_warnings(settings):
        logger.warning("Production configuration: %s", warning)

    problems = _production_config_problems(settings)
    if not problems:
        return

    raise ProductionConfigError(
        "Refusing to start: APP_ENV is production and the configuration is not "
        "safe to serve customers with.\n\n"
        + "\n".join(f"  - {problem}" for problem in problems)
        + "\n\nSet these in the deployment environment (see .env.example), or run "
        "with APP_ENV=development if this is not a production process."
    )


def _warn_on_unsafe_development_config(settings: Settings) -> None:
    problems = _production_config_problems(settings)
    if problems:
        logger.warning(
            "Configuration that would stop a production start (harmless here):\n%s",
            "\n".join(f"  - {problem}" for problem in problems),
        )


def reset_settings_cache() -> None:
    global _settings
    _settings = None
