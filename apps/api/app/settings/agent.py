from __future__ import annotations

from pydantic import BaseModel


class AgentSettings(BaseModel):
    AGENT_SPECULATIVE_RETRIEVAL: bool = True

    AGENT_SPECULATIVE_PRODUCTS: bool = True

    AGENT_EMPTY_SEED_SETTLES: bool = True

    AGENT_DIRECT_ANSWER: bool = True
    AGENT_DIRECT_ANSWER_MIN_SCORE: float = 0.55

    AGENT_CONCURRENT_HYDRATION: bool = True

    AGENT_EMPTY_SEARCH_LIMIT: int = 2

    AGENT_REQUIRE_TOOL_CALL: bool = True

    AGENT_PERSIST_AFTER_RESPONSE: bool = True

    AGENT_STREAM_DRAFTS: bool = True

    AGENT_SCREEN_MESSAGES: bool = True
    AGENT_SCREEN_TIMEOUT_SECONDS: float = 5.0

    AGENT_ESCALATION_CONFIDENCE_THRESHOLD: float = 0.35

    AGENT_RUNTIME_ENABLED: bool = True
    AGENT_MAX_TOOL_CALLS: int = 5

    AGENT_TOOL_CHOICE_TEMPERATURE: float = 0.0

    AGENT_EXECUTE_ALL_TOOL_CALLS: bool = False

    AGENT_MEMORY_INJECTION_ENABLED: bool = True

    AGENT_MAX_SECONDS: int = 90
    AGENT_REQUIRE_CITATIONS: bool = True
    AGENT_ENABLE_MEMORY: bool = True
    AGENT_ENABLE_COMMERCE_TOOLS: bool = False
    AGENT_MAX_INPUT_CHARS: int = 2000

    # Answered turns per agent per UTC day on any plan, the last bound on spend; keep above the busiest day. 0 = off.
    AGENT_DAILY_ANSWER_CEILING: int = 5000

    VERIFICATION_LLM_JUDGE_ENABLED: bool = True
    VERIFICATION_JUDGE_BAND_LOW: float = 0.4
    VERIFICATION_JUDGE_BAND_HIGH: float = 0.7
