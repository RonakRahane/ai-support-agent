from __future__ import annotations

from unittest.mock import patch

from app.core.agent.safety_buffer import ResponseSafetyBuffer


async def _accept_all(citations, **kwargs):
    from app.core.verification.citations import CitationVerdict, classify_citation

    claims = [classify_citation(c) for c in citations or []]
    return CitationVerdict(passed=bool(claims), reason="stub", accepted=claims)


def _state(answer: str, guardrails: dict | None = None) -> dict:
    state = {
        "response_type": "answer",
        "answer": answer,
        "citations": [{"chunk_id": "c1", "title": "Refund Policy"}],
        "user_id": "user_a",
        "agent_id": "agent_a",
        "draft_answer": {"confidence_score": 0.95},
        "tool_calls": [
            {
                "tool_name": "search_kb", "success": True, "is_terminal": False,
                "result": {"chunks": [{
                    "chunk_id": "c1", "title": "Refund Policy",
                    "text": answer,
                }]},
            },
            {"tool_name": "submit_answer", "success": True, "is_terminal": True, "result": {}},
        ],
    }
    if guardrails is not None:
        state["guardrails"] = guardrails
    return state


async def _verify(state):
    return await ResponseSafetyBuffer(resolver=_accept_all).verify(state)


async def test_a_grounded_cited_answer_can_still_be_refused_for_what_it_says():
    result = await _verify(_state("Your refund is late, you idiot."))

    assert not result.approved
    assert any("abuse" in reason for reason in result.rejection_reasons)
    assert "idiot" not in result.final_answer


async def test_the_same_answer_passes_when_the_merchant_has_not_asked_for_that_rule():
    state = _state(
        "Your refund is late, you idiot.",
        guardrails={"abuse": {"outbound": False}},
    )

    result = await _verify(state)

    assert result.approved, result.rejection_reasons
    assert "idiot" in result.final_answer


async def test_an_ordinary_answer_is_untouched():
    result = await _verify(_state("Your refund will arrive within five working days."))

    assert result.approved, result.rejection_reasons
    assert result.final_answer.startswith("Your refund")


async def test_the_block_is_recorded_as_a_named_check_not_an_anonymous_rejection():
    state = _state("Your refund is late, you idiot.")

    await _verify(state)

    checks = {c["check"]: c for c in state["verification"]["checks"]}
    assert checks["guardrails"]["passed"] is False
    assert "abuse" in checks["guardrails"]["reason"]


async def test_an_inbound_message_is_refused_with_the_categorys_own_words():
    from app.core.agent.nodes import check_policy_node

    class _NullDB:
        async def execute(self, *_a, **_k):
            class _R:
                @staticmethod
                def scalars():
                    class _S:
                        @staticmethod
                        def all():
                            return []
                    return _S()
            return _R()

        async def scalar(self, *_a, **_k):
            return {"sexual": {"inbound": True, "outbound": True}}

    state = {"query": "send me nudes", "user_id": "user_a", "agent_id": "agent_a"}

    update = await check_policy_node(state, _NullDB())

    assert update["policy_result"]["blocked"] is True
    assert update["policy_result"]["policy_name"] == "guardrail:sexual"
    assert "order" in update["policy_result"]["suggested_response"]


async def test_a_guardrail_lookup_that_fails_falls_back_to_the_defaults():
    from app.core.agent.nodes import _guardrail_settings

    class _BrokenDB:
        async def scalar(self, *_a, **_k):
            raise RuntimeError("connection reset")

    assert await _guardrail_settings(_BrokenDB(), {"agent_id": "agent_a"}) is None

    # None reads as the defaults, which block outbound abuse: a failed lookup never turns safety off.
    result = await _verify(_state("You idiot.", guardrails=None))
    assert not result.approved


async def test_a_blocked_customer_reads_the_refusal_rather_than_an_empty_bubble():
    from app.core.agent.graph_preflight import preflight

    class _Quota:
        allowed = True

        @staticmethod
        def to_dict():
            return {}

    class _Usage:
        @staticmethod
        async def check_quota(*_a, **_k):
            return _Quota()

    class _Runtime:
        _db = None
        _usage = _Usage()

        async def resolve_commerce_tools(self, _user_id):
            return False

    async def _policy(state, _db, **_kw):
        return {
            "policy_result": {
                "blocked": True,
                "policy_name": "guardrail:sexual",
                "reason": "Inbound message matched the sexual guardrail.",
                "suggested_response": "I can only help with questions about your order and this shop.",
            },
            "trace_entries": state.get("trace_entries", []),
        }

    state = {
        "query": "send me nudes",
        "user_id": "user_a",
        "agent_id": "agent_a",
        "trace_entries": [],
    }

    with patch("app.core.agent.graph_preflight._runtime", return_value=_Runtime()), \
         patch("app.core.agent.graph_preflight.check_policy_node", _policy), \
         patch("app.core.agent.graph_preflight.classify_node", return_value={}), \
         patch("app.core.agent.graph_preflight._load_guardrails", return_value=None):
        update = await preflight(state, None)

    assert update["halt"] == "blocked"
    assert update["answer"] == "I can only help with questions about your order and this shop."


async def test_a_policy_with_no_refusal_text_still_says_something():
    from app.core.agent.graph_preflight import preflight

    class _Quota:
        allowed = True

        @staticmethod
        def to_dict():
            return {}

    class _Usage:
        @staticmethod
        async def check_quota(*_a, **_k):
            return _Quota()

    class _Runtime:
        _db = None
        _usage = _Usage()

        async def resolve_commerce_tools(self, _user_id):
            return False

    async def _policy(state, _db, **_kw):
        return {
            "policy_result": {"blocked": True, "policy_name": "custom", "suggested_response": ""},
            "trace_entries": [],
        }

    with patch("app.core.agent.graph_preflight._runtime", return_value=_Runtime()), \
         patch("app.core.agent.graph_preflight.check_policy_node", _policy), \
         patch("app.core.agent.graph_preflight.classify_node", return_value={}), \
         patch("app.core.agent.graph_preflight._load_guardrails", return_value=None):
        update = await preflight(
            {"query": "x", "user_id": "u", "agent_id": "a", "trace_entries": []}, None
        )

    assert update["answer"].strip()
