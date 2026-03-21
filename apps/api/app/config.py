from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://support_agent:support_agent_dev@localhost:5432/support_agent"

    # ═══ LLM Provider ═══
    # Options: openai | openrouter | gemini | anthropic | ollama
    LLM_PROVIDER: str
    LLM_MODEL: str

    # Provider API keys (only the active provider's key is required)
    OPENAI_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""

    # Legacy (kept for backward compat, prefer LLM_PROVIDER + LLM_MODEL)
    OPENROUTER_MODEL: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

    # Embeddings (Cohere)
    COHERE_API_KEY: str = ""
    COHERE_MODEL: str = "embed-english-v3.0"
    EMBEDDING_DIMENSION: int = 1024

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # App
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    # Confidence thresholds
    CONFIDENCE_HIGH: float = 0.75
    CONFIDENCE_MEDIUM: float = 0.45

    # Authentication
    CLERK_ISSUER: str | None = None
    CLERK_WEBHOOK_SECRET: str | None = None

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


_settings = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
        print(f"⚙️  Loaded config: provider={_settings.LLM_PROVIDER}, model={_settings.LLM_MODEL}")
    return _settings
