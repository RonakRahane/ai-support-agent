from __future__ import annotations

import os

import pytest

# Keys stay set so providers read as configured, but the base URL is a closed port: tests must mock answers.
_PROVIDERS_UNREACHABLE = {
    "OPENROUTER_API_KEY": "sk-or-unit-tests-reach-no-provider",
    "OPENROUTER_BASE_URL": "http://127.0.0.1:9/v1",
    "OPENAI_API_KEY": "sk-unit-tests-reach-no-provider",
    "GEMINI_API_KEY": "unit-tests-reach-no-provider",
    "COHERE_API_KEY": "unit-tests-reach-no-provider",
    "FIRECRAWL_API_KEY": "fc-unit-tests-reach-no-provider",
}


@pytest.fixture(autouse=True, scope="session")
def _no_paid_provider_in_unit_tests():
    from app import config

    previous = {name: os.environ.get(name) for name in _PROVIDERS_UNREACHABLE}
    os.environ.update(_PROVIDERS_UNREACHABLE)
    config._settings = None
    yield
    for name, value in previous.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
    config._settings = None
