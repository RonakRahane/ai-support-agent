import asyncio
import json
import time
import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.core.agent.budget import BudgetEnforcer, BudgetStatus


class TestBudgetEnforcer:
    def test_fresh_budget_not_exceeded(self):
        budget = BudgetEnforcer(max_calls=5, max_seconds=15)
        status = budget.check()
        assert not status.exceeded
        assert status.remaining_calls == 5
        assert status.reason == ""

    def test_budget_exceeded_after_max_calls(self):
        budget = BudgetEnforcer(max_calls=3, max_seconds=60)
        budget.record_call()
        budget.record_call()
        budget.record_call()
        status = budget.check()
        assert status.exceeded
        assert status.remaining_calls == 0
        assert "maximum tool call limit" in status.reason.lower()

    def test_budget_remaining_decrements(self):
        budget = BudgetEnforcer(max_calls=5, max_seconds=60)
        assert budget.check().remaining_calls == 5
        budget.record_call()
        assert budget.check().remaining_calls == 4
        budget.record_call()
        assert budget.check().remaining_calls == 3

    def test_budget_tracks_call_count(self):
        budget = BudgetEnforcer(max_calls=5, max_seconds=60)
        assert budget.call_count == 0
        budget.record_call()
        budget.record_call()
        assert budget.call_count == 2

    def test_budget_time_exceeded(self):
        budget = BudgetEnforcer(max_calls=100, max_seconds=0)
        time.sleep(0.01)
        status = budget.check()
        assert status.exceeded
        assert "time limit" in status.reason.lower()

    def test_budget_call_limit_checked_before_time(self):
        budget = BudgetEnforcer(max_calls=0, max_seconds=60)
        status = budget.check()
        assert status.exceeded
        assert "tool call limit" in status.reason.lower()

    def test_budget_status_is_frozen_dataclass(self):
        budget = BudgetEnforcer(max_calls=5, max_seconds=15)
        status = budget.check()
        with pytest.raises(AttributeError):
            status.exceeded = True


class TestAgentLoop:
    @pytest.fixture
    def mock_db(self):
        """DB session mock; execute returns a result-shaped object because the loop reads system_prompt."""
        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.execute = AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None))
        return db

    @pytest.fixture
    def mock_registry(self):
        registry = MagicMock()
        registry.list_schemas.return_value = [
            {
                "type": "function",
                "function": {
                    "name": "search_kb",
                    "description": "Search the knowledge base",
                    "parameters": {
                        "type": "object",
                        "properties": {"query": {"type": "string"}},
                        "required": ["query"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "submit_answer",
                    "description": "Submit final answer",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "answer": {"type": "string"},
                            "citations": {"type": "array"},
                            "confidence": {"type": "number"},
                        },
                        "required": ["answer", "citations", "confidence"],
                    },
                },
            },
        ]
        registry.list_descriptions.return_value = (
            "- search_kb(query): Search the knowledge base\n"
            "- submit_answer(answer, citations, confidence): Submit final answer"
        )
        return registry

    @pytest.fixture
    def mock_executor(self):
        return AsyncMock()

    @pytest.mark.asyncio
    async def test_loop_calls_search_then_submit(self, mock_db, mock_registry, mock_executor):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        search_result = ToolResult(
            success=True,
            data={"chunks": [{"title": "Refund Policy", "content": "30 day refund"}]},
            is_terminal=False,
        )
        submit_result = ToolResult(
            success=True,
            data={
                "answer": "Our refund policy allows returns within 30 days.",
                "citations": [{"title": "Refund Policy", "chunk_id": "c1"}],
                "confidence_score": 0.85,
                "citation_count": 1,
            },
            is_terminal=True,
        )
        mock_executor.execute = AsyncMock(side_effect=[search_result, submit_result])

        llm_call_count = 0

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            nonlocal llm_call_count
            llm_call_count += 1
            if llm_call_count == 1:
                return {
                    "content": None,
                    "tool_calls": [{
                        "id": "call_1",
                        "function": {
                            "name": "search_kb",
                            "arguments": json.dumps({"query": "refund policy"}),
                        },
                    }],
                    "finish_reason": "tool_calls",
                }
            else:
                return {
                    "content": None,
                    "tool_calls": [{
                        "id": "call_2",
                        "function": {
                            "name": "submit_answer",
                            "arguments": json.dumps({
                                "answer": "Our refund policy allows returns within 30 days.",
                                "citations": [{"title": "Refund Policy", "chunk_id": "c1", "excerpt": "30 day refund"}],
                                "confidence": 0.85,
                            }),
                        },
                    }],
                    "finish_reason": "tool_calls",
                }

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="What is the refund policy?",
                agent_id="agent_test",
                user_id="user_123",
                conversation_id="conv_abc",
                messages=[],
                registry=mock_registry,
                executor=mock_executor,
                db=mock_db,
                budget=BudgetEnforcer(max_calls=5, max_seconds=30),
            )

        assert result.response_type == "answer"
        assert result.iteration_count == 2
        assert len(result.tool_calls) == 2
        assert result.tool_calls[0]["tool_name"] == "search_kb"
        assert result.tool_calls[1]["tool_name"] == "submit_answer"

    @pytest.mark.asyncio
    async def test_loop_escalates_on_text_response(self, mock_db, mock_registry, mock_executor):
        from app.core.agent.loop import run_agent_loop

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return {
                "content": "I think the answer is 42",
                "tool_calls": [],
                "finish_reason": "stop",
            }

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="What is the meaning of life?",
                agent_id="agent_test",
                user_id="user_123",
                conversation_id="conv_abc",
                messages=[],
                registry=mock_registry,
                executor=mock_executor,
                db=mock_db,
                budget=BudgetEnforcer(max_calls=5, max_seconds=30),
            )

        assert result.response_type == "escalate"
        assert result.terminal_result is not None
        assert not result.terminal_result.success

    @pytest.mark.asyncio
    async def test_loop_stops_on_budget_exceeded(self, mock_db, mock_registry, mock_executor):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        non_terminal = ToolResult(
            success=True,
            data={"chunks": []},
            is_terminal=False,
        )
        mock_executor.execute = AsyncMock(return_value=non_terminal)

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return {
                "content": None,
                "tool_calls": [{
                    "id": "call_x",
                    "function": {
                        "name": "search_kb",
                        "arguments": json.dumps({"query": "something"}),
                    },
                }],
                "finish_reason": "tool_calls",
            }

        budget = BudgetEnforcer(max_calls=2, max_seconds=30)

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="keep searching",
                agent_id="agent_test",
                user_id="user_123",
                conversation_id="conv_abc",
                messages=[],
                registry=mock_registry,
                executor=mock_executor,
                db=mock_db,
                budget=budget,
            )

        assert result.response_type == "budget_exceeded"
        assert result.iteration_count == 2
        assert len(result.tool_calls) == 2
        assert result.budget_reason != ""

    @pytest.mark.asyncio
    async def test_loop_handles_clarification(self, mock_db, mock_registry, mock_executor):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        clarify_result = ToolResult(
            success=True,
            data={"question": "Which order are you referring to?", "reason": "Ambiguous query"},
            is_terminal=True,
        )
        mock_executor.execute = AsyncMock(return_value=clarify_result)

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return {
                "content": None,
                "tool_calls": [{
                    "id": "call_1",
                    "function": {
                        "name": "ask_clarification",
                        "arguments": json.dumps({
                            "question": "Which order are you referring to?",
                            "reason": "Ambiguous query",
                        }),
                    },
                }],
                "finish_reason": "tool_calls",
            }

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="I need help with my order",
                agent_id="agent_test",
                user_id="user_123",
                conversation_id="conv_abc",
                messages=[],
                registry=mock_registry,
                executor=mock_executor,
                db=mock_db,
                budget=BudgetEnforcer(max_calls=5, max_seconds=30),
            )

        assert result.response_type == "clarify"
        assert result.iteration_count == 1


def _allowing_usage_service():
    from app.core.billing.usage import QuotaDecision

    usage = AsyncMock()
    usage.check_quota = AsyncMock(
        return_value=QuotaDecision(allowed=True, plan_slug="free", used=0, limit=50)
    )
    usage.increment = AsyncMock(return_value=1)
    return usage


class TestAgentRuntime:
    @pytest.mark.asyncio
    async def test_runtime_returns_state_with_agentic_fields(self):
        from app.core.agent.runtime import AgentRuntime
        from app.core.agent.loop import LoopResult
        from app.tools.base import ToolResult

        mock_db = AsyncMock()
        mock_db.add = MagicMock()
        mock_db.flush = AsyncMock()

        loop_result = LoopResult(
            response_type="answer",
            terminal_result=ToolResult(
                success=True,
                data={
                    "answer": "Test answer",
                    "citations": [{"title": "Doc A"}],
                    "confidence_score": 0.9,
                    "citation_count": 1,
                },
                is_terminal=True,
            ),
            tool_calls=[{"tool_name": "search_kb", "arguments": {}, "result": {}, "success": True, "duration_ms": 50, "is_terminal": False, "iteration": 1}],
            observations=[],
            iteration_count=1,
            budget_reason="",
        )

        with patch("app.core.agent.graph_preflight.classify_node", return_value={"classification": {"category": "billing", "intent": "refund"}, "trace_entries": []}), \
             patch("app.core.agent.graph_preflight.check_policy_node", return_value={"policy_result": {"blocked": False}}), \
             patch("app.core.agent.graph_agent_loop.run_agent_loop", return_value=loop_result), \
             patch("app.core.agent.runtime_persist.TracingService"), \
             patch("app.core.agent.runtime_persist.MetricsCollector"):

            mock_memory = MagicMock()
            mock_memory.active_messages = []
            mock_memory.recent_summaries = []
            mock_memory.open_escalations = []
            mock_memory.profile = MagicMock(is_repeat_customer=False)
            mock_memory.model_dump.return_value = {}

            hydrator = AsyncMock()
            hydrator.hydrate = AsyncMock(return_value=mock_memory)

            mock_buffer_res = MagicMock()
            mock_buffer_res.approved = True
            mock_buffer_res.final_answer = "Test answer"
            mock_buffer_res.redacted = False
            mock_buffer_res.rejection_reasons = []
            mock_buffer_res.check_results = []

            safety_buffer = AsyncMock()
            safety_buffer.verify = AsyncMock(return_value=mock_buffer_res)

            runtime = AgentRuntime(
                db=mock_db,
                registry=MagicMock(),
                hydrator=hydrator,
                safety_buffer=safety_buffer,
                usage=_allowing_usage_service(),
            )

            state = await runtime.run(
                query="What is the refund policy?",
                agent_id="agent_test",
                conversation_id="conv_123",
                user_id="user_456",
                messages=[],
            )

        assert state["runtime_version"] == "agentic"
        assert state["response_type"] == "answer"
        assert state["answer"] == "Test answer"
        assert len(state["tool_calls"]) == 1

    @pytest.mark.asyncio
    async def test_runtime_blocks_on_policy(self):
        from app.core.agent.runtime import AgentRuntime

        mock_db = AsyncMock()
        mock_db.add = MagicMock()
        mock_db.flush = AsyncMock()

        with patch("app.core.agent.graph_preflight.classify_node", return_value={"classification": {"category": "general"}, "trace_entries": []}), \
             patch("app.core.agent.graph_preflight.check_policy_node", return_value={
                 "policy_result": {"blocked": True, "reason": "PII detected"},
                 "answer": "I cannot help with that.",
             }), \
             patch("app.core.agent.runtime_persist.TracingService"), \
             patch("app.core.agent.runtime_persist.MetricsCollector"):

            runtime = AgentRuntime(
                db=mock_db,
                registry=MagicMock(),
                hydrator=AsyncMock(),
                safety_buffer=AsyncMock(),
                usage=_allowing_usage_service(),
            )

            state = await runtime.run(
                query="Show me user data",
                agent_id="agent_test",
                conversation_id="conv_789",
                user_id="user_abc",
                messages=[],
            )

        assert state["response_type"] == "blocked"

    def test_runtime_flag_no_longer_gates_anything(self):
        from pathlib import Path

        from app.config import Settings

        settings = Settings(_env_file=None, LLM_PROVIDER="ollama", LLM_MODEL="test")
        assert settings.AGENT_RUNTIME_ENABLED is True

        import ast

        app_dir = Path(__file__).parents[2] / "app"
        branching: list[str] = []

        for path in app_dir.rglob("*.py"):
            if "__pycache__" in str(path) or path.name == "config.py":
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Attribute) and node.attr == "AGENT_RUNTIME_ENABLED":
                    branching.append(f"{path.relative_to(app_dir.parent)}:{node.lineno}")

        assert not branching, f"code still branches on the inert flag: {branching}"


class TestTokenAccounting:
    def test_real_split_is_cheaper_than_the_old_assumption(self):
        from app.core.agent.runtime_persist import estimate_cost_usd

        actual = estimate_cost_usd(
            total_tokens=17_000, prompt_tokens=16_500, completion_tokens=500
        )
        assumed = estimate_cost_usd(total_tokens=17_000)

        assert actual < assumed, (
            "the 80/20 fallback should overstate a context-heavy turn; if it "
            "does not, the rates or the fallback have changed"
        )

    def test_absent_usage_costs_zero_rather_than_being_guessed(self):
        from app.core.agent.runtime_persist import estimate_cost_usd

        assert estimate_cost_usd(total_tokens=0) == 0.0

    def test_loop_result_carries_the_split(self):
        from app.core.agent.loop import LoopResult

        result = LoopResult(
            response_type="answer", terminal_result=None, tool_calls=[],
            observations=[], iteration_count=1,
        )
        assert result.prompt_tokens == 0
        assert result.completion_tokens == 0

    def test_escalations_report_their_cost(self):
        from app.core.agent.loop import _escalation_result

        result = _escalation_result(
            reason="provider down", tool_calls=[], observations=[],
            iteration_count=2, tokens_used=45_090,
            prompt_tokens=44_000, completion_tokens=1_090,
        )

        assert result.tokens_used == 45_090
        assert result.prompt_tokens == 44_000
        assert result.completion_tokens == 1_090


class TestProseAfterASearchIsAnEscalation:
    @pytest.fixture
    def mock_db(self):
        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        return db

    @pytest.fixture
    def mock_registry(self):
        registry = MagicMock()
        registry.list_schemas.return_value = []
        registry.list_descriptions.return_value = "- search_kb(query): Search"
        return registry

    async def _run_with_prose_after_search(self, mock_db, mock_registry, prose: str):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()
        executor.execute = AsyncMock(
            return_value=ToolResult(
                success=True,
                data={"chunks": [{"title": "Policy", "text": "30 day refund", "chunk_id": "c1"}]},
                is_terminal=False,
            )
        )

        calls = 0

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                return {
                    "content": None,
                    "tool_calls": [{
                        "id": "call_1",
                        "function": {"name": "search_kb", "arguments": json.dumps({"query": "q"})},
                    }],
                    "finish_reason": "tool_calls",
                }
            return {"content": prose, "tool_calls": [], "finish_reason": "stop"}

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            return await run_agent_loop(
                query="How many employees does Acme have?",
                agent_id="agent_test",
                user_id="user_123",
                conversation_id="conv_abc",
                messages=[],
                registry=mock_registry,
                executor=executor,
                db=mock_db,
                budget=BudgetEnforcer(max_calls=5, max_seconds=30),
            )

    @pytest.mark.asyncio
    async def test_prose_after_search_escalates_and_never_answers(self, mock_db, mock_registry):
        result = await self._run_with_prose_after_search(
            mock_db, mock_registry,
            "I wasn't able to find information about Acme's employee count.",
        )

        assert result.response_type == "escalate"
        data = result.terminal_result.data or {}
        assert data.get("citations") is None, "an escalation cited something"
        assert "support team" in data.get("message", "").lower()

    @pytest.mark.asyncio
    async def test_the_prose_is_kept_on_the_escalation_for_the_trace(
        self, mock_db, mock_registry,
    ):
        prose = "Acme has around 500 employees."
        result = await self._run_with_prose_after_search(mock_db, mock_registry, prose)

        data = result.terminal_result.data or {}
        assert data["rejected_draft"] == prose
        assert prose not in data["message"]

    @pytest.mark.asyncio
    async def test_prose_never_cites_a_tool_name(self, mock_db, mock_registry):
        result = await self._run_with_prose_after_search(
            mock_db, mock_registry, "Acme has around 500 employees.",
        )

        cited_ids = {
            str(c.get("chunk_id")) for c in (result.terminal_result.data or {}).get("citations") or []
        }
        assert not cited_ids & {"search_kb", "search_kb_keyword", "tool", "tool_source"}, (
            f"a tool name was cited as a source: {cited_ids}"
        )

    @pytest.mark.asyncio
    async def test_prose_does_not_assert_high_confidence(self, mock_db, mock_registry):
        result = await self._run_with_prose_after_search(
            mock_db, mock_registry, "Acme has around 500 employees.",
        )

        data = result.terminal_result.data or {}
        assert data.get("confidence_score", 0.0) < 0.9


class TestFinalTurnLandsInsteadOfHittingTheWall:
    @pytest.fixture
    def mock_db(self):
        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        return db

    @pytest.fixture
    def registry(self):
        def schema(name: str) -> dict:
            return {
                "type": "function",
                "function": {
                    "name": name,
                    "description": name,
                    "parameters": {"type": "object", "properties": {}},
                },
            }

        registry = MagicMock()
        registry.list_schemas.return_value = [
            schema("search_kb"), schema("submit_answer"), schema("escalate_to_human"),
        ]
        registry.list_terminal_schemas.return_value = [
            schema("submit_answer"), schema("escalate_to_human"),
        ]
        registry.list_descriptions.return_value = "- search_kb(query): Search"
        return registry

    @pytest.mark.asyncio
    async def test_a_model_that_keeps_searching_still_answers(self, mock_db, registry):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()

        async def execute(name, args, context):
            if name == "submit_answer":
                return ToolResult(
                    success=True,
                    data={"answer": "Kartik built LazyCommit, Doable and Quotick.",
                          "citations": [{"chunk_id": "c1", "title": "Projects"}],
                          "confidence_score": 0.8},
                    is_terminal=True,
                )
            return ToolResult(
                success=True,
                data={"chunks": [{"chunk_id": "c1", "title": "Projects", "text": "LazyCommit"}]},
                is_terminal=False,
            )

        executor.execute = AsyncMock(side_effect=execute)

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            offered = {t["function"]["name"] for t in tools}
            name = "search_kb" if "search_kb" in offered else "submit_answer"
            return {
                "content": None,
                "tool_calls": [{
                    "id": "call",
                    "function": {"name": name, "arguments": json.dumps({"query": "q"})},
                }],
                "finish_reason": "tool_calls",
            }

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="What projects has Kartik built?",
                agent_id="agent_test",
                user_id="user_123",
                conversation_id="conv_abc",
                messages=[],
                registry=registry,
                executor=executor,
                db=mock_db,
                budget=BudgetEnforcer(max_calls=5, max_seconds=30),
            )

        assert result.response_type == "answer", (
            f"the loop ran out of calls instead of answering: "
            f"{result.response_type} — {result.budget_reason}"
        )
        assert result.iteration_count == 5, "the budget should still be fully spent"
        assert result.tool_calls[-1]["tool_name"] == "submit_answer"

    @pytest.mark.asyncio
    async def test_only_terminal_tools_are_offered_on_the_last_call(self, mock_db, registry):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()
        executor.execute = AsyncMock(return_value=ToolResult(
            success=True, data={"chunks": []}, is_terminal=False,
        ))

        offered_per_call: list[set[str]] = []

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            offered_per_call.append({t["function"]["name"] for t in tools})
            return {
                "content": None,
                "tool_calls": [{
                    "id": "call",
                    "function": {"name": "search_kb", "arguments": json.dumps({"query": "q"})},
                }],
                "finish_reason": "tool_calls",
            }

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            await run_agent_loop(
                query="q", agent_id="a", user_id="u", conversation_id="c",
                messages=[], registry=registry, executor=executor, db=mock_db,
                budget=BudgetEnforcer(max_calls=3, max_seconds=30),
            )

        assert "search_kb" in offered_per_call[0], "the first turn should offer search"
        assert "search_kb" not in offered_per_call[-1], (
            f"search was still offered on the final turn: {offered_per_call[-1]}"
        )
        assert "submit_answer" in offered_per_call[-1]

    @pytest.mark.asyncio
    async def test_the_final_turn_instruction_is_the_last_thing_the_model_reads(
        self, mock_db, registry
    ):
        from app.core.agent.loop import run_agent_loop
        from app.core.agent.prompts import FINAL_TURN_INSTRUCTION
        from app.tools.base import ToolResult

        executor = AsyncMock()
        executor.execute = AsyncMock(return_value=ToolResult(
            success=True, data={"chunks": []}, is_terminal=False,
        ))

        last_messages: list[list[dict]] = []

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            last_messages.append(messages)
            return {
                "content": None,
                "tool_calls": [{
                    "id": "call",
                    "function": {"name": "search_kb", "arguments": json.dumps({"query": "q"})},
                }],
                "finish_reason": "tool_calls",
            }

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            await run_agent_loop(
                query="q", agent_id="a", user_id="u", conversation_id="c",
                messages=[], registry=registry, executor=executor, db=mock_db,
                budget=BudgetEnforcer(max_calls=2, max_seconds=30),
            )

        first_turn, final_turn = last_messages[0], last_messages[-1]
        assert FINAL_TURN_INSTRUCTION not in [m.get("content") for m in first_turn]
        assert final_turn[-1]["content"] == FINAL_TURN_INSTRUCTION
        assert final_turn[-1]["role"] == "user"


class TestEveryRequestedToolCallRuns:
    @pytest.fixture
    def mock_db(self):
        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        return db

    @pytest.fixture(autouse=True)
    def execute_all(self, monkeypatch):
        import app.core.agent.loop as loop_mod
        from app.config import get_settings

        settings = get_settings().model_copy(update={"AGENT_EXECUTE_ALL_TOOL_CALLS": True})
        monkeypatch.setattr(loop_mod, "get_settings", lambda: settings)

    @pytest.fixture
    def registry(self):
        def schema(name):
            return {"type": "function", "function": {
                "name": name, "description": name,
                "parameters": {"type": "object", "properties": {}}}}

        registry = MagicMock()
        registry.list_schemas.return_value = [
            schema("search_kb"), schema("search_kb_keyword"), schema("submit_answer"),
        ]
        registry.list_terminal_schemas.return_value = [schema("submit_answer")]
        registry.list_descriptions.return_value = "- search_kb(query): Search"
        return registry

    @staticmethod
    def _response(*names: str) -> dict:
        return {
            "content": None,
            "tool_calls": [
                {"id": f"provider_id_{i}",
                 "function": {"name": n, "arguments": json.dumps({"query": n})}}
                for i, n in enumerate(names)
            ],
            "finish_reason": "tool_calls",
        }

    @pytest.mark.asyncio
    async def test_both_requested_searches_execute(self, mock_db, registry):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()

        async def execute(name, args, context):
            if name == "submit_answer":
                return ToolResult(success=True, is_terminal=True, data={
                    "answer": "done", "citations": [{"chunk_id": "c1", "title": "t"}],
                    "confidence_score": 0.8})
            return ToolResult(success=True, is_terminal=False, data={"chunks": []})

        executor.execute = AsyncMock(side_effect=execute)

        turns = [
            self._response("search_kb", "search_kb_keyword"),
            self._response("submit_answer"),
        ]

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return turns.pop(0)

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="q", agent_id="a", user_id="u", conversation_id="c",
                messages=[], registry=registry, executor=executor, db=mock_db,
                budget=BudgetEnforcer(max_calls=6, max_seconds=30),
            )

        names = [tc["tool_name"] for tc in result.tool_calls]
        assert names == ["search_kb", "search_kb_keyword", "submit_answer"], names
        assert result.response_type == "answer"

    @pytest.mark.asyncio
    async def test_each_call_costs_one_unit_of_budget(self, mock_db, registry):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()
        executor.execute = AsyncMock(return_value=ToolResult(
            success=True, is_terminal=False, data={"chunks": []}))

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return self._response("search_kb", "search_kb_keyword")

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="q", agent_id="a", user_id="u", conversation_id="c",
                messages=[], registry=registry, executor=executor, db=mock_db,
                budget=BudgetEnforcer(max_calls=4, max_seconds=30),
            )

        assert result.iteration_count == 4, (
            f"4 calls of budget bought {result.iteration_count} calls"
        )
        assert len(result.tool_calls) == 4

    @pytest.mark.asyncio
    async def test_the_transcript_pairs_every_call_with_its_own_result(
        self, mock_db, registry
    ):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()
        executor.execute = AsyncMock(return_value=ToolResult(
            success=True, is_terminal=False, data={"chunks": []}))

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return self._response("search_kb", "search_kb_keyword")

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="q", agent_id="a", user_id="u", conversation_id="c",
                messages=[], registry=registry, executor=executor, db=mock_db,
                budget=BudgetEnforcer(max_calls=2, max_seconds=30),
            )

        assistant = [m for m in result.observations if m["role"] == "assistant"]
        tool_msgs = [m for m in result.observations if m["role"] == "tool"]

        assert len(assistant) == 1, "one assistant turn should carry both calls"
        assert len(assistant[0]["tool_calls"]) == 2
        assert [c["id"] for c in assistant[0]["tool_calls"]] == [
            "provider_id_0", "provider_id_1",
        ], "the provider's call ids were not preserved"
        assert [m["tool_call_id"] for m in tool_msgs] == [
            "provider_id_0", "provider_id_1",
        ], "every requested call needs its own matching tool response"

    @pytest.mark.asyncio
    async def test_a_terminal_call_cancels_the_rest_of_the_turn(self, mock_db, registry):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()

        async def execute(name, args, context):
            if name == "submit_answer":
                return ToolResult(success=True, is_terminal=True, data={
                    "answer": "done", "citations": [{"chunk_id": "c1", "title": "t"}],
                    "confidence_score": 0.8})
            return ToolResult(success=True, is_terminal=False, data={"chunks": []})

        executor.execute = AsyncMock(side_effect=execute)

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return self._response("submit_answer", "search_kb")

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="q", agent_id="a", user_id="u", conversation_id="c",
                messages=[], registry=registry, executor=executor, db=mock_db,
                budget=BudgetEnforcer(max_calls=5, max_seconds=30),
            )

        names = [tc["tool_name"] for tc in result.tool_calls]
        assert names == ["submit_answer"], f"a tool ran after the answer: {names}"
        assert result.response_type == "answer"

    @pytest.mark.asyncio
    async def test_the_budget_stops_a_turn_part_way_through(self, mock_db, registry):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()
        executor.execute = AsyncMock(return_value=ToolResult(
            success=True, is_terminal=False, data={"chunks": []}))

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return self._response(
                "search_kb", "search_kb_keyword", "search_kb", "search_kb_keyword")

        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="q", agent_id="a", user_id="u", conversation_id="c",
                messages=[], registry=registry, executor=executor, db=mock_db,
                budget=BudgetEnforcer(max_calls=2, max_seconds=30),
            )

        assert len(result.tool_calls) == 2, (
            f"the budget allowed {len(result.tool_calls)} of a 2-call limit"
        )
        assert result.response_type == "budget_exceeded"


class TestTheDefaultRunsOneCallPerTurnButSaysSo:
    @pytest.fixture
    def mock_db(self):
        db = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        return db

    @pytest.fixture
    def registry(self):
        def schema(name):
            return {"type": "function", "function": {
                "name": name, "description": name,
                "parameters": {"type": "object", "properties": {}}}}

        registry = MagicMock()
        registry.list_schemas.return_value = [schema("search_kb"), schema("submit_answer")]
        registry.list_terminal_schemas.return_value = [schema("submit_answer")]
        registry.list_descriptions.return_value = "- search_kb(query): Search"
        return registry

    @pytest.mark.asyncio
    async def test_only_the_first_call_runs_by_default(self, mock_db, registry):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()
        executor.execute = AsyncMock(return_value=ToolResult(
            success=True, is_terminal=False, data={"chunks": []}))

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return {
                "content": None,
                "tool_calls": [
                    {"id": "a", "function": {"name": "search_kb",
                                             "arguments": json.dumps({"query": "one"})}},
                    {"id": "b", "function": {"name": "search_kb",
                                             "arguments": json.dumps({"query": "two"})}},
                ],
                "finish_reason": "tool_calls",
            }

        # Budget of 3, not 1: with a 1-call budget the budget decides and the flag is never exercised.
        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm):
            result = await run_agent_loop(
                query="q", agent_id="a", user_id="u", conversation_id="c",
                messages=[], registry=registry, executor=executor, db=mock_db,
                budget=BudgetEnforcer(max_calls=3, max_seconds=30),
            )

        assert [tc["arguments"]["query"] for tc in result.tool_calls] == ["one", "one", "one"]

    @pytest.mark.asyncio
    async def test_a_dropped_call_is_logged_with_its_name(self, mock_db, registry, caplog):
        import logging

        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        executor = AsyncMock()
        executor.execute = AsyncMock(return_value=ToolResult(
            success=True, is_terminal=False, data={"chunks": []}))

        async def mock_llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            return {
                "content": None,
                "tool_calls": [
                    {"id": "a", "function": {"name": "search_kb",
                                             "arguments": json.dumps({"query": "one"})}},
                    {"id": "b", "function": {"name": "get_customer_profile",
                                             "arguments": json.dumps({})}},
                ],
                "finish_reason": "tool_calls",
            }

        with caplog.at_level(logging.INFO, logger="app.core.agent.loop"), patch(
            "app.core.agent.loop._call_llm_with_tools", side_effect=mock_llm
        ):
            await run_agent_loop(
                query="q", agent_id="a", user_id="u", conversation_id="c",
                messages=[], registry=registry, executor=executor, db=mock_db,
                budget=BudgetEnforcer(max_calls=1, max_seconds=30),
            )

        dropped = [r for r in caplog.records if "executing the first only" in r.getMessage()]
        assert dropped, "a tool call was dropped with no log line"
        assert "get_customer_profile" in dropped[0].getMessage(), (
            "the log records that a call was dropped but not which one"
        )


class TestCommerceToolsRequireAConnectedStore:
    @pytest.fixture
    def db_with_stores(self):
        def _make(count: int):
            db = AsyncMock()
            db.add = MagicMock()
            db.flush = AsyncMock()
            result = MagicMock()
            result.scalar = MagicMock(return_value=count)
            db.execute = AsyncMock(return_value=result)
            return db
        return _make

    @pytest.mark.asyncio
    async def test_no_connected_store_removes_the_shopify_tools(self, db_with_stores):
        from app.core.agent.runtime import AgentRuntime

        runtime = AgentRuntime(db_with_stores(0))
        with patch("app.core.agent.runtime.get_settings") as settings:
            settings.return_value.AGENT_ENABLE_COMMERCE_TOOLS = True
            available = await runtime.resolve_commerce_tools("user_1")

        assert available is False
        names = runtime._registry.list_names()
        assert not [n for n in names if n.startswith("shopify_")], (
            f"commerce tools survived with no connected store: {names}"
        )
        assert "search_kb" in names

    @pytest.mark.asyncio
    async def test_a_connected_store_keeps_them(self, db_with_stores):
        from app.core.agent.runtime import AgentRuntime

        runtime = AgentRuntime(db_with_stores(1))
        with patch("app.core.agent.runtime.get_settings") as settings:
            settings.return_value.AGENT_ENABLE_COMMERCE_TOOLS = True
            available = await runtime.resolve_commerce_tools("user_1")

        assert available is True

    @pytest.mark.asyncio
    async def test_an_injected_registry_is_never_narrowed(self, db_with_stores):
        from app.core.agent.runtime import AgentRuntime

        injected = MagicMock()
        injected.list_names.return_value = ["only_this"]
        runtime = AgentRuntime(db_with_stores(0), registry=injected)

        with patch("app.core.agent.runtime.get_settings") as settings:
            settings.return_value.AGENT_ENABLE_COMMERCE_TOOLS = True
            await runtime.resolve_commerce_tools("user_1")

        assert runtime._registry is injected

    @pytest.mark.asyncio
    async def test_a_failed_lookup_leaves_the_tools_alone(self):
        from app.core.agent.runtime import AgentRuntime

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=RuntimeError("connection lost"))
        runtime = AgentRuntime(db)

        with patch("app.core.agent.runtime.get_settings") as settings:
            settings.return_value.AGENT_ENABLE_COMMERCE_TOOLS = True
            available = await runtime.resolve_commerce_tools("user_1")

        assert available is True


class TestThePromptNeverNamesAbsentTools:
    @staticmethod
    def _registry(names: list[str]):
        registry = MagicMock()
        registry.list_names.return_value = names
        registry.list_descriptions.return_value = "\n".join(f"- {n}()" for n in names)
        return registry

    def test_no_store_means_no_shopify_instruction(self):
        from app.core.agent.prompts import build_system_prompt

        prompt = build_system_prompt(
            self._registry(["search_kb", "submit_answer", "escalate_to_human"])
        )

        assert "shopify_search_products" not in prompt
        assert "shopify_get_order" not in prompt
        assert "no connected store" in prompt

    def test_a_connected_store_keeps_the_shopify_first_rule(self):
        from app.core.agent.prompts import build_system_prompt

        prompt = build_system_prompt(
            self._registry(["search_kb", "shopify_get_order", "submit_answer"])
        )

        assert "shopify_get_order" in prompt
        assert "no connected store" not in prompt

    def test_the_rule_follows_the_registry_not_the_config_flag(self):
        from app.core.agent.prompts import build_system_prompt

        with patch("app.core.agent.prompts.get_settings", create=True) as settings:
            settings.return_value.AGENT_ENABLE_COMMERCE_TOOLS = True
            prompt = build_system_prompt(self._registry(["search_kb", "submit_answer"]))

        assert "shopify" not in prompt.lower(), (
            "the prompt named Shopify tools that the registry does not contain"
        )

    def test_read_only_write_operations_rule_is_enforced(self):
        from app.core.agent.prompts import build_system_prompt

        prompt = build_system_prompt(self._registry(["search_kb", "submit_answer"]))
        assert "NO DIRECT ORDERS, PAYMENTS, OR WRITE ACTIONS" in prompt
        assert "Never offer or ask: \"Would you like me to place the order for you?\"" in prompt

    def test_connected_store_prompt_reinforces_read_only(self):
        from app.core.agent.prompts import build_system_prompt

        prompt = build_system_prompt(
            self._registry(["search_kb", "shopify_search_products", "submit_answer"])
        )
        assert "All tools are strictly READ-ONLY" in prompt
        assert "NO DIRECT ORDERS, PAYMENTS, OR WRITE ACTIONS" in prompt


class TestTransientProviderFailuresDoNotEscalate:
    @pytest.fixture
    def registry(self):
        def schema(name):
            return {"type": "function", "function": {
                "name": name, "description": name,
                "parameters": {"type": "object", "properties": {}}}}
        r = MagicMock()
        r.list_schemas.return_value = [schema("search_kb"), schema("submit_answer")]
        r.list_terminal_schemas.return_value = [schema("submit_answer")]
        r.list_descriptions.return_value = "- search_kb(query): Search"
        return r

    @pytest.mark.asyncio
    async def test_a_single_blip_is_retried_and_the_answer_survives(self, registry):
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        db = AsyncMock(); db.add = MagicMock(); db.flush = AsyncMock()
        executor = AsyncMock()
        executor.execute = AsyncMock(return_value=ToolResult(
            success=True, is_terminal=True,
            data={"answer": "30 days", "citations": [{"chunk_id": "c1", "title": "t"}],
                  "confidence_score": 0.9}))

        calls = {"n": 0}

        # Patched at the breaker: the retry lives inside _call_llm_with_tools, so patching that would skip it.
        async def flaky(invoke):
            calls["n"] += 1
            if calls["n"] == 1:
                raise ConnectionError("connection reset by peer")
            return {
                "content": None,
                "tool_calls": [{"id": "a", "function": {
                    "name": "submit_answer", "arguments": json.dumps({})}}],
                "finish_reason": "tool_calls",
                "tokens_used": 100,
            }

        breaker = MagicMock()
        breaker.call = AsyncMock(side_effect=flaky)

        with patch("app.core.agent.llm_call.get_breaker", return_value=breaker), \
             patch("app.core.agent.llm_call.get_async_llm_client", return_value=(MagicMock(), "m")), \
             patch("app.core.agent.llm_call._prepare_messages", return_value=[]), \
             patch("app.core.agent.llm_call.asyncio.sleep", new=AsyncMock()):
            result = await run_agent_loop(
                query="refund window?", agent_id="a", user_id="u",
                conversation_id="c", messages=[], registry=registry,
                executor=executor, db=db,
                budget=BudgetEnforcer(max_calls=3, max_seconds=30),
            )

        assert result.response_type == "answer", (
            "a single transient failure still escalated the customer"
        )
        assert calls["n"] == 2, "the failed call was not retried"

    @pytest.mark.asyncio
    async def test_the_circuit_breaker_is_not_retried(self):
        from unittest.mock import patch as _patch

        from app.core.agent.llm_call import _call_llm_with_tools
        from app.core.resilience import CircuitBreakerError

        breaker = MagicMock()
        breaker.call = AsyncMock(side_effect=CircuitBreakerError("llm", 5.0))

        with _patch("app.core.agent.llm_call.get_breaker", return_value=breaker), \
             _patch("app.core.agent.llm_call.get_async_llm_client", return_value=(MagicMock(), "m")), \
             _patch("app.core.agent.llm_call._prepare_messages", return_value=[]):
            result = await _call_llm_with_tools([], [], timeout_seconds=10)

        assert result["finish_reason"] == "error"
        assert breaker.call.await_count == 1, (
            f"breaker was called {breaker.call.await_count} times; an open breaker "
            f"must not be retried"
        )

    @pytest.mark.asyncio
    async def test_a_timeout_is_not_retried(self):
        from unittest.mock import patch as _patch

        from app.core.agent.llm_call import _call_llm_with_tools

        breaker = MagicMock()
        breaker.call = AsyncMock(side_effect=TimeoutError())

        with _patch("app.core.agent.llm_call.get_breaker", return_value=breaker), \
             _patch("app.core.agent.llm_call.get_async_llm_client", return_value=(MagicMock(), "m")), \
             _patch("app.core.agent.llm_call._prepare_messages", return_value=[]):
            result = await _call_llm_with_tools([], [], timeout_seconds=10)

        assert result["finish_reason"] == "error"
        assert breaker.call.await_count == 1

    @pytest.mark.asyncio
    async def test_a_model_the_provider_rejects_is_not_retried(self):
        from unittest.mock import patch as _patch

        from app.core.agent.llm_call import _call_llm_with_tools

        gone = Exception("404 No endpoints found for google/gemma-3n-e2b-it:free")
        gone.status_code = 404  # type: ignore[attr-defined]
        breaker = MagicMock()
        breaker.call = AsyncMock(side_effect=gone)

        with _patch("app.core.agent.llm_call.get_breaker", return_value=breaker), \
             _patch("app.core.agent.llm_call.get_async_llm_client",
                    return_value=(MagicMock(), "google/gemma-3n-e2b-it:free")), \
             _patch("app.core.agent.llm_call._prepare_messages", return_value=[]), \
             _patch("app.core.agent.llm_call.asyncio.sleep", new=AsyncMock()):
            result = await _call_llm_with_tools([], [], timeout_seconds=10)

        assert breaker.call.await_count == 1, (
            f"a withdrawn model was retried {breaker.call.await_count} times; "
            f"the provider's answer will not change"
        )
        assert result["failure"] == "model"
        assert result["model"] == "google/gemma-3n-e2b-it:free"

    @pytest.mark.asyncio
    async def test_a_rate_limit_is_still_a_blip_and_is_retried(self):
        from unittest.mock import patch as _patch

        from app.core.agent.llm_call import LLM_RETRY_ATTEMPTS, _call_llm_with_tools

        busy = Exception("429 rate limited")
        busy.status_code = 429  # type: ignore[attr-defined]
        breaker = MagicMock()
        breaker.call = AsyncMock(side_effect=busy)

        with _patch("app.core.agent.llm_call.get_breaker", return_value=breaker), \
             _patch("app.core.agent.llm_call.get_async_llm_client", return_value=(MagicMock(), "m")), \
             _patch("app.core.agent.llm_call._prepare_messages", return_value=[]), \
             _patch("app.core.agent.llm_call.asyncio.sleep", new=AsyncMock()):
            result = await _call_llm_with_tools([], [], timeout_seconds=10)

        assert breaker.call.await_count == LLM_RETRY_ATTEMPTS
        assert result["failure"] == "", "a rate limit was reported as a broken model"

    def test_the_escalation_names_the_model_rather_than_blaming_the_agent(self):
        from app.core.agent.budget import BudgetEnforcer
        from app.core.agent.loop import _result_from_state
        from app.core.agent.react_state import FINISH_PROVIDER_UNAVAILABLE

        result = _result_from_state(
            {
                "finish": {
                    "kind": FINISH_PROVIDER_UNAVAILABLE,
                    "failure": "model",
                    "model": "google/gemma-3n-e2b-it:free",
                },
                "tool_calls": [],
                "observations": [],
                "tokens_used": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
            },
            BudgetEnforcer(max_calls=3, max_seconds=30),
        )

        reason = result.terminal_result.error
        assert "google/gemma-3n-e2b-it:free" in reason, "the dead model is not named"
        assert "settings" in reason.lower(), "nothing tells the merchant where to fix it"
        assert "grounded" not in reason.lower(), (
            "a configuration failure is still being reported as the agent's judgement"
        )

    def test_a_400_is_read_by_message_not_status(self):
        from app.core.agent.llm_call import FAILURE_CONTEXT, FAILURE_CREDENTIALS, FAILURE_MODEL, _configuration_failure
        from app.core.agent.loop import _provider_failure_reason

        def http(status, message):
            exc = Exception(message)
            exc.status_code = status  # type: ignore[attr-defined]
            return exc

        assert _configuration_failure(http(400, "deepseek/typo is not a valid model ID")) == FAILURE_MODEL
        assert _configuration_failure(
            http(400, "This endpoint's maximum context length is 163840 tokens. However, you requested about 170000 tokens")
        ) == FAILURE_CONTEXT
        assert _configuration_failure(http(400, "Invalid parameter: temperature")) == "", (
            "a malformed request is not a verdict on the model"
        )
        assert _configuration_failure(http(402, "Insufficient credits")) == FAILURE_CREDENTIALS
        assert _configuration_failure(http(404, "No endpoints found")) == FAILURE_MODEL

        too_long = _provider_failure_reason(FAILURE_CONTEXT, "deepseek/deepseek-v4-flash-0731")
        assert "settings" not in too_long.lower(), "a long conversation is not fixed in the model dropdown"
        assert "new conversation" in too_long.lower()

    @pytest.mark.asyncio
    async def test_the_agents_model_is_what_reaches_the_provider(self):
        from unittest.mock import patch as _patch

        from app.core.agent.llm_call import _call_llm_with_tools

        seen: dict = {}

        class _Client:
            class chat:  # noqa: N801 — mirroring the SDK's shape
                class completions:
                    @staticmethod
                    def create(**kwargs):
                        seen.update(kwargs)
                        message = SimpleNamespace(content="hi", tool_calls=[])
                        return SimpleNamespace(
                            choices=[SimpleNamespace(message=message, finish_reason="stop")],
                            usage=None,
                        )

        breaker = MagicMock()
        # The real breaker awaits what it is given; an AsyncMock would leave the provider call unawaited.
        breaker.call = lambda fn: fn()

        with _patch("app.core.agent.llm_call.get_breaker", return_value=breaker), \
             _patch("app.core.agent.llm_call.get_async_llm_client",
                    return_value=(_Client(), "env/deployment-default")), \
             _patch("app.core.agent.llm_call._prepare_messages", side_effect=lambda m, _: m):
            await _call_llm_with_tools([], [], timeout_seconds=10, model="acme/agent-choice")

        assert seen["model"] == "acme/agent-choice", (
            f"the provider was asked for {seen.get('model')!r}; the agent's own "
            f"model never left the database"
        )

    @pytest.mark.asyncio
    async def test_no_agent_model_falls_through_to_the_deployments(self):
        from unittest.mock import patch as _patch

        from app.core.agent.llm_call import _call_llm_with_tools

        seen: dict = {}

        class _Client:
            class chat:  # noqa: N801
                class completions:
                    @staticmethod
                    def create(**kwargs):
                        seen.update(kwargs)
                        message = SimpleNamespace(content="hi", tool_calls=[])
                        return SimpleNamespace(
                            choices=[SimpleNamespace(message=message, finish_reason="stop")],
                            usage=None,
                        )

        breaker = MagicMock()
        breaker.call = lambda fn: fn()

        with _patch("app.core.agent.llm_call.get_breaker", return_value=breaker), \
             _patch("app.core.agent.llm_call.get_async_llm_client",
                    return_value=(_Client(), "env/deployment-default")), \
             _patch("app.core.agent.llm_call._prepare_messages", side_effect=lambda m, _: m):
            await _call_llm_with_tools([], [], timeout_seconds=10)

        assert seen["model"] == "env/deployment-default"

    @pytest.mark.asyncio
    async def test_a_refused_api_key_is_not_retried_either(self):
        from unittest.mock import patch as _patch

        from app.core.agent.llm_call import _call_llm_with_tools

        broke = Exception("403 Key limit exceeded")
        broke.status_code = 403  # type: ignore[attr-defined]
        breaker = MagicMock()
        breaker.call = AsyncMock(side_effect=broke)

        with _patch("app.core.agent.llm_call.get_breaker", return_value=breaker), \
             _patch("app.core.agent.llm_call.get_async_llm_client", return_value=(MagicMock(), "m")), \
             _patch("app.core.agent.llm_call._prepare_messages", return_value=[]), \
             _patch("app.core.agent.llm_call.asyncio.sleep", new=AsyncMock()):
            result = await _call_llm_with_tools([], [], timeout_seconds=10)

        assert breaker.call.await_count == 1
        assert result["failure"] == "credentials"

    def test_refused_credentials_are_not_reported_as_the_merchants_problem(self):
        from app.core.agent.budget import BudgetEnforcer
        from app.core.agent.loop import _result_from_state
        from app.core.agent.react_state import FINISH_PROVIDER_UNAVAILABLE

        result = _result_from_state(
            {
                "finish": {"kind": FINISH_PROVIDER_UNAVAILABLE,
                           "failure": "credentials", "model": "google/gemini-2.5-flash"},
                "tool_calls": [], "observations": [],
                "tokens_used": 0, "prompt_tokens": 0, "completion_tokens": 0,
            },
            BudgetEnforcer(max_calls=3, max_seconds=30),
        )

        reason = result.terminal_result.error
        assert "spending limit" not in reason and "key" not in reason.lower()
        assert "platform-side" in reason, "nothing says whose fault this is"
        assert "not a setting on this agent" in reason
        assert "grounded" not in reason.lower()

    @pytest.mark.asyncio
    async def test_retries_are_bounded(self):
        from unittest.mock import patch as _patch

        from app.core.agent.llm_call import LLM_RETRY_ATTEMPTS, _call_llm_with_tools

        breaker = MagicMock()
        breaker.call = AsyncMock(side_effect=ConnectionError("reset"))

        with _patch("app.core.agent.llm_call.get_breaker", return_value=breaker), \
             _patch("app.core.agent.llm_call.get_async_llm_client", return_value=(MagicMock(), "m")), \
             _patch("app.core.agent.llm_call._prepare_messages", return_value=[]), \
             _patch("app.core.agent.llm_call.asyncio.sleep", new=AsyncMock()):
            result = await _call_llm_with_tools([], [], timeout_seconds=10)

        assert result["finish_reason"] == "error"
        assert breaker.call.await_count == LLM_RETRY_ATTEMPTS == 2


class TestLongTerminalToolReasonsAreTrimmedNotRefused:
    def test_escalation_reason_and_query_are_trimmed(self):
        from app.tools.escalation import MAX_QUERY_CHARS, MAX_REASON_CHARS, EscalateInput

        inp = EscalateInput(reason="x" * 900, customer_query="q" * 3000)
        assert len(inp.reason) == MAX_REASON_CHARS
        assert len(inp.customer_query) == MAX_QUERY_CHARS

    def test_clarification_reason_is_trimmed_but_the_question_is_not(self):
        import pytest as _pytest
        from pydantic import ValidationError

        from app.tools.clarification import MAX_REASON_CHARS, ClarificationInput

        inp = ClarificationInput(question="Which order do you mean?", reason="r" * 800)
        assert len(inp.reason) == MAX_REASON_CHARS
        with _pytest.raises(ValidationError):
            ClarificationInput(question="q" * 600, reason="fine reason")
