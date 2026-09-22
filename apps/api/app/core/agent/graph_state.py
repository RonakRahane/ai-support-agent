"""The database and other dependencies reach a step through config, never through state."""

from __future__ import annotations

from typing import Any, TypedDict

from langchain_core.runnables import RunnableConfig

NODE_PREFLIGHT = "preflight"
NODE_HYDRATE = "hydrate"
NODE_AGENT_LOOP = "agent_loop"
NODE_VERIFY = "verify"
NODE_PERSIST = "persist"


class AgentState(TypedDict, total=False):
    """Steps return partial updates: keys overwrite rather than merge, and undeclared keys are dropped."""

    query: str
    conversation_id: str
    user_id: str
    agent_snapshot: dict
    # The answering model and its credits per message, priced once at preflight.
    message_price: dict
    # Set by preflight only when the account's plan may not use the agent's model: the model to answer on instead.
    answer_model: str
    source: str
    agent_id: str
    visitor_id: str
    messages: list[dict]

    trace_id: str
    start_time: float
    finished_at: float
    runtime_version: str

    classification: dict
    policy_result: dict
    # A keyword guardrail's refusal, held until the model's screen decides.
    keyword_hit: dict
    commerce_tools_available: bool
    halt: str

    memory: dict
    seed_observation: dict
    product_seed: dict
    order_seed: dict

    escalation_threshold: float
    memory_ids_included: list[str]

    tool_calls: list[dict]
    observations: list[dict]
    iteration_count: int
    response_type: str
    draft_answer: dict | None

    answer: str
    citations: list[dict]
    confidence: dict
    follow_up_question: str
    escalation: dict
    verification_passed: bool
    verification: dict
    guardrails: dict
    faithfulness_verdict: str

    tokens_used: int
    prompt_tokens: int
    completion_tokens: int

    trace_entries: list[dict]
    rag_stages: dict
    deferred_persist: bool
    classification_pending: bool


def _runtime(config: RunnableConfig | None) -> Any:
    runtime = (config or {}).get("configurable", {}).get("runtime")
    if runtime is None:
        raise RuntimeError(
            "Agent graph invoked without a runtime in config['configurable']. "
            "Nodes cannot reach the database, the tool registry or the safety "
            "buffer, and would produce an empty answer."
        )
    return runtime


def replaying(runtime: Any) -> bool:
    """True inside a replay test, which runs in a rolled-back savepoint; `is True` because mocks are truthy."""
    return getattr(runtime, "replay", False) is True
