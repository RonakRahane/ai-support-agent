from __future__ import annotations

from pydantic import BaseModel


class LLMSettings(BaseModel):
    LLM_PROVIDER: str = "openrouter"
    LLM_MODEL: str = "deepseek/deepseek-v4-pro"

    OPENAI_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""

    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

    LLM_MAX_CONCURRENCY: int = 256
    LLM_CHECK_CONCURRENCY: int = 64

    LLM_PROVIDER_SORT: str = "throughput"

    LLM_PROVIDER_ORDER: str = "Baidu,Wafer,CoreWeave,Makora"

    LLM_PROVIDER_IGNORE: str = "OpenInference,Inceptron,Morph,NextBit,Sail Research,Mancer 2,Venice,Together,Cohere,DigitalOcean"

    LLM_REASONING_EFFORT: str = "none"

    LLM_REQUEST_TIMEOUT_SECONDS: float = 120.0

    PROVIDER_KEEPALIVE_SECONDS: float = 90.0

    LLM_HEDGE_AFTER_SECONDS: float = 3.0

    LLM_HEDGE_MAX_SHARE: float = 0.1

    LLM_INPUT_COST_PER_1M: float = 0.15
    LLM_OUTPUT_COST_PER_1M: float = 0.60
