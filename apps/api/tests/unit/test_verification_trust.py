from __future__ import annotations

import inspect
import json
import uuid
from pathlib import Path

import pytest

from app.core.agent.safety_buffer import ResponseSafetyBuffer
from app.core.agent.verification import check_conflict, citations_required, redact_internals, verify_citations
from app.core.agent.groundedness import judge_band, verify_groundedness
from app.core.verification.citations import (
    KIND_CHUNK,
    KIND_CONVERSATION,
    KIND_OPAQUE,
    KIND_TOOL,
    REJECT_NO_TENANT_SCOPE,
    REJECT_NOT_FOUND,
    REJECT_UNATTRIBUTABLE,
    REJECT_UNBACKED_TOOL,
    REJECT_UNVERIFIABLE_MEMORY,
    classify_citation,
)
from app.core.verification.citation_resolution import resolve_citations

CHUNK_A = "550e8400-e29b-41d4-a716-446655440000"


def _shopify_call(order_number: int = 1001, success: bool = True) -> dict:
    return {
        "tool_name": "shopify_get_order",
        "success": success,
        "is_terminal": False,
        "iteration": 1,
        "result": {"order": {"order_number": order_number, "fulfillment": "shipped"}},
    }


def _search_call(chunk_id: str = CHUNK_A, text: str = "Refunds are available within 30 days.") -> dict:
    return {
        "tool_name": "search_kb",
        "success": True,
        "is_terminal": False,
        "iteration": 1,
        "result": {"chunks": [{"chunk_id": chunk_id, "title": "Refund Policy", "text": text}]},
    }


def _submit_call() -> dict:
    return {"tool_name": "submit_answer", "success": True, "is_terminal": True, "iteration": 2, "result": {}}


async def _accept_all(citations, **kwargs):
    from app.core.verification.citations import CitationVerdict

    claims = [classify_citation(c) for c in citations or []]
    return CitationVerdict(passed=bool(claims), reason="stub", accepted=claims)


class TestProseIsNotAnAnswer:
    async def test_the_loop_escalates_prose_rather_than_answering(self):
        from unittest.mock import AsyncMock, MagicMock, patch

        from app.core.agent.budget import BudgetEnforcer
        from app.core.agent.loop import run_agent_loop
        from app.tools.base import ToolResult

        registry = MagicMock()
        registry.list_schemas.return_value = []
        registry.list_terminal_schemas.return_value = []
        registry.list_descriptions.return_value = "- search_kb(query): Search"

        executor = AsyncMock()
        executor.execute = AsyncMock(return_value=ToolResult(
            success=True,
            data={"chunks": [{"title": "Policy", "text": "30 day refund", "chunk_id": CHUNK_A}]},
            is_terminal=False,
        ))

        calls = 0

        async def llm(messages, tools, timeout_seconds=None, temperature=None, model="", **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                return {
                    "content": None,
                    "tool_calls": [{"id": "call_1", "function": {
                        "name": "search_kb", "arguments": '{"query": "refunds"}',
                    }}],
                    "finish_reason": "tool_calls",
                }
            return {
                "content": "Refunds usually take about ten business days.",
                "tool_calls": [], "finish_reason": "stop",
            }

        db = AsyncMock()
        db.add = MagicMock()
        with patch("app.core.agent.loop._call_llm_with_tools", side_effect=llm):
            result = await run_agent_loop(
                query="How long do refunds take?",
                user_id="user_a", agent_id="agent_a", conversation_id="conv_a",
                messages=[], registry=registry, executor=executor, db=db,
                budget=BudgetEnforcer(max_calls=5, max_seconds=30),
            )

        assert result.response_type == "escalate", (
            "prose after a successful search came back as "
            f"{result.response_type!r} — the loop is not the first gate"
        )
        data = result.terminal_result.data
        assert data["rejected_draft"] == "Refunds usually take about ten business days."
        assert data["rejected_draft"] not in data["message"]

    async def test_uncited_prose_is_rejected_even_after_a_successful_search(self):
        buffer = ResponseSafetyBuffer()
        state = {
            "response_type": "answer",
            "answer": "Refunds usually take about ten business days to appear.",
            "citations": [],
            "user_id": "user_a",
            "agent_id": "agent_a",
            "tool_calls": [_search_call()],
        }

        result = await buffer.verify(state)

        assert not result.approved
        assert "support team" in result.final_answer.lower()

    async def test_uncited_prose_is_rejected_even_after_a_successful_order_lookup(self):
        buffer = ResponseSafetyBuffer()
        state = {
            "response_type": "answer",
            "answer": "Your order is on its way and should arrive Thursday.",
            "citations": [],
            "user_id": "user_a",
            "agent_id": "agent_a",
            "tool_calls": [_shopify_call()],
        }

        result = await buffer.verify(state)

        assert not result.approved


class TestCitationClassification:
    def test_a_uuid_is_a_chunk_claim(self):
        assert classify_citation({"chunk_id": CHUNK_A}).kind == KIND_CHUNK

    def test_a_tool_scheme_is_a_tool_claim(self):
        claim = classify_citation({"chunk_id": "tool:shopify_get_order"})
        assert claim.kind == KIND_TOOL
        assert claim.tool_name == "shopify_get_order"

    def test_an_explicit_tool_citation_is_read(self):
        claim = classify_citation(
            {"kind": "tool", "tool_name": "shopify_get_order", "call_id": "call_2"}
        )
        assert claim.kind == KIND_TOOL
        assert claim.call_id == "call_2"

    def test_a_conversation_citation_is_read(self):
        claim = classify_citation(
            {"kind": "memory", "conversation_id": "conv_1", "message_ids": ["0", "1"]}
        )
        assert claim.kind == KIND_CONVERSATION
        assert claim.message_refs == ("0", "1")

    def test_an_invented_identifier_is_opaque(self):
        assert classify_citation({"chunk_id": "order_1001"}).kind == KIND_OPAQUE
        assert classify_citation({"chunk_id": "search_kb"}).kind == KIND_OPAQUE


class TestCitationsMustResolve:
    async def test_a_chunk_citation_without_a_tenant_fails_closed(self):
        verdict = await resolve_citations(
            [{"chunk_id": CHUNK_A}], db=None, user_id=None, agent_id=None,
        )

        assert not verdict.passed
        assert verdict.rejections[0].code == REJECT_NO_TENANT_SCOPE

    async def test_a_tool_citation_needs_the_tool_to_have_run(self):
        verdict = await resolve_citations(
            [{"kind": "tool", "tool_name": "shopify_get_order"}],
            db=None, user_id="user_a", agent_id="agent_a", tool_calls=[],
        )

        assert not verdict.passed
        assert verdict.rejections[0].code == REJECT_UNBACKED_TOOL

    async def test_a_tool_citation_needs_the_tool_to_have_succeeded(self):
        verdict = await resolve_citations(
            [{"kind": "tool", "tool_name": "shopify_get_order"}],
            db=None, user_id="user_a", agent_id="agent_a",
            tool_calls=[_shopify_call(success=False)],
        )

        assert not verdict.passed

    async def test_a_search_tool_may_not_be_cited_as_live_data(self):
        verdict = await resolve_citations(
            [{"kind": "tool", "tool_name": "search_kb"}],
            db=None, user_id="user_a", agent_id="agent_a", tool_calls=[_search_call()],
        )

        assert not verdict.passed
        assert verdict.rejections[0].code == REJECT_UNBACKED_TOOL

    async def test_a_commerce_identifier_is_accepted_when_the_observation_contains_it(self):
        verdict = await resolve_citations(
            [{"chunk_id": "order_1001", "title": "Order 1001"}],
            db=None, user_id="user_a", agent_id="agent_a", tool_calls=[_shopify_call(1001)],
        )

        assert verdict.passed, verdict.reason

    async def test_a_commerce_identifier_for_a_different_order_is_rejected(self):
        verdict = await resolve_citations(
            [{"chunk_id": "order_9999"}],
            db=None, user_id="user_a", agent_id="agent_a", tool_calls=[_shopify_call(1001)],
        )

        assert not verdict.passed
        assert verdict.rejections[0].code == REJECT_UNATTRIBUTABLE

    async def test_a_tool_name_cited_as_a_source_is_rejected(self):
        verdict = await resolve_citations(
            [{"chunk_id": "search_kb", "title": "Knowledge Base"}],
            db=None, user_id="user_a", agent_id="agent_a",
            tool_calls=[_search_call(), _shopify_call()],
        )

        assert not verdict.passed

    async def test_one_bad_citation_fails_the_whole_set(self):
        verdict = await resolve_citations(
            [
                {"chunk_id": "order_1001"},
                {"chunk_id": "order_9999"},
            ],
            db=None, user_id="user_a", agent_id="agent_a", tool_calls=[_shopify_call(1001)],
        )

        assert not verdict.passed

    async def test_no_query_is_run_when_nothing_claims_a_chunk(self):
        verdict = await resolve_citations(
            [{"chunk_id": "order_1001"}],
            db=None, user_id="user_a", agent_id="agent_a", tool_calls=[_shopify_call(1001)],
        )

        assert verdict.queries_run == 0


class TestConversationCitations:
    async def test_a_transcript_citation_resolves_against_loaded_history(self):
        verdict = await resolve_citations(
            [{"kind": "memory", "conversation_id": "conv_1", "message_ids": ["0"]}],
            db=None, user_id="user_a", agent_id="agent_a",
            conversation_id="conv_1",
            transcript=[{"role": "user", "content": "Compare pgvector and Kafka"}],
        )

        assert verdict.passed, verdict.reason

    async def test_a_transcript_citation_naming_a_message_that_was_not_loaded_fails(self):
        verdict = await resolve_citations(
            [{"kind": "memory", "conversation_id": "conv_1", "message_ids": ["7"]}],
            db=None, user_id="user_a", agent_id="agent_a",
            conversation_id="conv_1",
            transcript=[{"role": "user", "content": "Compare pgvector and Kafka"}],
        )

        assert not verdict.passed
        assert verdict.rejections[0].code == REJECT_UNVERIFIABLE_MEMORY

    async def test_a_citation_naming_another_conversation_fails(self):
        verdict = await resolve_citations(
            [{"kind": "memory", "conversation_id": "conv_other", "message_ids": ["0"]}],
            db=None, user_id="user_a", agent_id="agent_a",
            conversation_id="conv_1",
            transcript=[{"role": "user", "content": "hello"}],
        )

        assert not verdict.passed

    def test_learned_guidance_is_still_never_citable(self):
        result = verify_citations(
            "Our return window is 45 days for repeat customers.",
            [{"chunk_id": "mem_01H2X", "title": "Learned Guidance"}],
            response_type="answer",
        )

        assert not result.passed
        assert "learned guidance" in result.reason.lower()


class TestExemptionsAreStructural:
    def test_the_response_type_decides(self):
        assert citations_required(terminal_tool="submit_answer") is True
        assert citations_required(terminal_tool="ask_clarification") is False
        assert citations_required(terminal_tool="escalate_to_human") is False

    def test_an_unknown_terminal_tool_requires_citations(self):
        assert citations_required(terminal_tool="submit_refund") is True
        assert citations_required() is True

    @pytest.mark.parametrize("answer", [
        "What you'll need is a receipt dated within 30 days of purchase.",
        "Which plan you are on decides the refund window: Pro is 60 days.",
        "Let me confirm: your warranty covers two full years of parts.",
        "Can you believe it — shipping to Canada is free over $50.",
    ])
    def test_a_factual_claim_dressed_as_a_question_is_still_checked(self, answer):
        assert not verify_citations(answer, [], response_type="answer").passed

    async def test_the_customers_phrasing_cannot_switch_verification_off(self):
        buffer = ResponseSafetyBuffer()
        state = {
            "response_type": "answer",
            "query": "what did i ask about your refund policy",
            "answer": "You asked about refunds. Our policy allows returns within 90 days.",
            "citations": [],
            "user_id": "user_a",
            "agent_id": "agent_a",
            "tool_calls": [_search_call()],
        }

        result = await buffer.verify(state)

        assert not result.approved
        assert any("citation" in r.lower() for r in result.rejection_reasons)

    def test_no_keyword_bypass_survives_anywhere_in_the_module(self):
        import io
        import tokenize

        import app.core.agent.groundedness as groundedness_module
        import app.core.agent.verification as module

        code = "".join(
            token.string + " "
            for source_module in (module, groundedness_module)
            for token in tokenize.generate_tokens(
                io.StringIO(inspect.getsource(source_module)).readline
            )
            if token.type not in (tokenize.COMMENT, tokenize.STRING)
        ).lower()

        for banned in ("what did i ask", "exempt_prefixes", "_is_meta_conversation_query",
                       "first question", "did i ask", "what was my"):
            assert banned not in code, (
                f"keyword bypass '{banned}' is back in executable code in verification.py"
            )


class TestGroundedness:
    async def test_the_judge_is_not_called_outside_the_band(self):
        calls = []

        async def judge(answer, sources):
            calls.append(answer)
            return True

        sources = [{"content": "Refunds are available within 30 days of purchase."}]
        await verify_groundedness("Refunds are available within 30 days.", sources, judge=judge)

        assert calls == []

    async def test_the_judge_can_reject_an_answer_the_cheap_check_would_pass(self):
        async def judge(answer, sources):
            return False

        result = await verify_groundedness(
            "Payment is taken annually and is non-refundable.",
            [{"content": "Billing occurs monthly, in advance."}],
            judge=judge,
        )

        assert result.details["tier"] == "judge"
        assert not result.passed

    async def test_a_judge_outage_does_not_escalate_every_borderline_answer(self):
        """Fail-soft on purpose: a judge outage keeps the cheap check's verdict and records the gap as unavailable."""
        async def judge(answer, sources):
            return None

        result = await verify_groundedness(
            "Payment is taken annually and is non-refundable.",
            [{"content": "Billing occurs monthly, in advance."}],
            judge=judge,
        )

        assert result.passed
        assert result.details["judge"] == "unavailable"

    async def test_the_judge_never_sees_the_agents_reasoning(self):
        from app.core.agent.groundedness import JUDGE_PROMPT

        lowered = JUDGE_PROMPT.lower()
        assert "reasoning" in lowered
        for leak in ("{reasoning}", "{trace}", "{tool_calls}", "{thought}"):
            assert leak not in JUDGE_PROMPT

    async def test_an_answer_with_no_sources_is_not_grounded(self):
        assert not (await verify_groundedness("Refunds take 10 days.", [])).passed


LABELLED_SET = (
    next(p for p in Path(__file__).parents if (p / "pyproject.toml").exists())
    / "eval" / "groundedness_labelled.jsonl"
)


def _load_labelled() -> list[tuple[str, str, bool]]:
    rows = [
        json.loads(line)
        for line in LABELLED_SET.read_text().splitlines()
        if line.strip()
    ]
    return [(r["answer"], r["source"], r["grounded"]) for r in rows]


LABELLED_ANSWERS: list[tuple[str, str, bool]] = _load_labelled()


class TestGroundednessErrorRates:
    async def _measure(self, judge):
        false_accepts, false_rejects, judged = 0, 0, 0
        grounded = sum(1 for *_, ok in LABELLED_ANSWERS if ok)
        ungrounded = len(LABELLED_ANSWERS) - grounded

        for answer, source, is_grounded in LABELLED_ANSWERS:
            result = await verify_groundedness(
                answer, [{"content": source, "title": "KB"}], judge=judge(is_grounded),
            )
            if result.details.get("tier") == "judge":
                judged += 1
            if result.passed and not is_grounded:
                false_accepts += 1
            if not result.passed and is_grounded:
                false_rejects += 1

        return {
            "false_accepts": false_accepts,
            "false_rejects": false_rejects,
            "grounded": grounded,
            "ungrounded": ungrounded,
            "judged": judged,
            "fa_rate": false_accepts / ungrounded,
            "fr_rate": false_rejects / grounded,
            "band_rate": judged / len(LABELLED_ANSWERS),
        }

    async def test_false_accept_and_false_reject_rates(self):
        deterministic = await self._measure(lambda _label: _abstaining_judge)
        routed = await self._measure(lambda label: _oracle_judge(label))

        print(
            f"\ngroundedness, n={len(LABELLED_ANSWERS)} "
            f"({deterministic['grounded']} grounded / {deterministic['ungrounded']} not)\n"
            f"  deterministic only : false accepts "
            f"{deterministic['false_accepts']}/{deterministic['ungrounded']} "
            f"({deterministic['fa_rate']:.0%}), false rejects "
            f"{deterministic['false_rejects']}/{deterministic['grounded']} "
            f"({deterministic['fr_rate']:.0%})\n"
            f"  with a perfect judge: false accepts "
            f"{routed['false_accepts']}/{routed['ungrounded']} ({routed['fa_rate']:.0%}), "
            f"false rejects {routed['false_rejects']}/{routed['grounded']} "
            f"({routed['fr_rate']:.0%})\n"
            f"  judge call rate    : {routed['judged']}/{len(LABELLED_ANSWERS)} "
            f"({routed['band_rate']:.0%}) on a corpus that is half adversarial "
            f"by construction"
        )

        assert deterministic["fr_rate"] <= 0.10, (
            f"the cheap check rejects {deterministic['fr_rate']:.0%} of good answers"
        )
        assert routed["fa_rate"] <= 0.25, (
            f"{routed['fa_rate']:.0%} of unsupported answers are never routed to "
            "the judge — they are accepted by the cheap check with confidence"
        )
        assert routed["fr_rate"] <= 0.10
        assert routed["band_rate"] <= 0.60, (
            f"{routed['band_rate']:.0%} of answers reach the judge even on an "
            "adversarial corpus; the band is too wide"
        )

    def test_the_band_is_the_uncertain_one(self):
        low, high = judge_band()
        assert 0.0 < low < high < 1.0


def _oracle_judge(is_grounded: bool):
    async def judge(answer, sources):
        return is_grounded
    return judge


async def _abstaining_judge(answer, sources):
    return None


LEGITIMATE_MERCHANT_CONTENT = [
    "Our Llama Wool Throw is woven in Peru and machine washable.",
    "Gemini Analytics Ltd is our billing entity; invoices show that name.",
    "The Claude Monet print ships rolled in a tube.",
    "Model numbers GPT-4000 and DS-350 refer to our desk lamps.",
    "Sizes run S/M/L and the fit is true to size.",
    "Track your parcel at https://www.ups.com/track/1Z999AA10123456784",
    "Care instructions: 30/40 degree wash, do not tumble dry.",
    "Our SKU format is ACME-1234-BLU.",
    "Read the guide at https://acme.example/help/returns/international",
    "The alpaca and llama blends are both hypoallergenic.",
]

SECRETS_THAT_MUST_NOT_SHIP = [
    "shpat_0123456789abcdef0123",
    "sk-0123456789abcdefghijklmno",
    "whsec_0123456789abcdefghij",
    "Bearer abcdefghijklmnopqrstuvwxyz012345",
    "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U",
]


class TestRedaction:
    @pytest.mark.parametrize("text", LEGITIMATE_MERCHANT_CONTENT)
    def test_legitimate_merchant_content_passes_through_unmodified(self, text):
        result = redact_internals(text)
        assert result.redacted_text is None, f"redaction altered legitimate content: {result.redacted_text}"

    @pytest.mark.parametrize("secret", SECRETS_THAT_MUST_NOT_SHIP)
    def test_credentials_never_reach_the_customer(self, secret):
        result = redact_internals(f"Here is the detail you asked for: {secret}")
        assert secret not in (result.redacted_text or "")

    def test_internal_paths_are_still_redacted(self):
        for text in ("/var/log/app/agent.log", "/Users/admin/app/secret.py", r"C:\Windows\system32"):
            assert redact_internals(f"Failed at {text}").redacted_text is not None

    def test_tool_names_are_still_redacted(self):
        result = redact_internals("I ran search_kb for you.")
        assert "search_kb" not in (result.redacted_text or "")


class TestConflictRouting:
    def test_the_flag_name_matches_what_the_tool_emits(self):
        from app.tools.kb_search import KBSearchOutput

        assert "has_conflict" in KBSearchOutput.model_fields
        assert check_conflict(
            {"tool_calls": [{"tool_name": "search_kb", "result": {"has_conflict": True}}]}
        ).passed is False

    async def test_two_contradicting_chunks_escalate_through_the_buffer(self):
        buffer = ResponseSafetyBuffer(resolver=_accept_all)
        state = {
            "response_type": "answer",
            "answer": "Refunds are available within 30 days of purchase.",
            "citations": [{"chunk_id": CHUNK_A, "title": "Refund Policy"}],
            "user_id": "user_a",
            "agent_id": "agent_a",
            "tool_calls": [{
                "tool_name": "search_kb",
                "success": True,
                "result": {
                    "has_conflict": True,
                    "conflict_explanation": "30 days vs 14 days",
                    "chunks": [
                        {"chunk_id": CHUNK_A, "title": "Refund Policy",
                         "text": "Refunds are available within 30 days of purchase."},
                        {"chunk_id": str(uuid.uuid4()), "title": "Returns FAQ",
                         "text": "Refunds are available within 14 days of purchase."},
                    ],
                },
            }],
        }

        result = await buffer.verify(state)

        assert not result.approved
        assert any("conflict" in r.lower() for r in result.rejection_reasons)


class TestVerificationIsObservable:
    async def test_every_check_and_verdict_is_recorded(self):
        buffer = ResponseSafetyBuffer(resolver=_accept_all)
        state = {
            "response_type": "answer",
            "answer": "Refunds are available within 30 days of purchase.",
            "citations": [{"chunk_id": CHUNK_A, "title": "Refund Policy"}],
            "user_id": "user_a",
            "agent_id": "agent_a",
            "draft_answer": {"confidence_score": 0.95},
            "tool_calls": [_search_call(), _submit_call()],
        }

        result = await buffer.verify(state)

        recorded = {c["check"] for c in state["verification"]["checks"]}
        assert recorded == {
            "redaction", "privacy", "conflict", "confidence_floor", "citations",
            "citation_resolution", "groundedness",
            "guardrails",
        }
        assert state["verification"] is result.record
        assert all("reason" in c for c in state["verification"]["checks"])

    async def test_the_rejected_draft_is_kept_for_the_trace(self):
        buffer = ResponseSafetyBuffer()
        draft = "Refunds usually take about ten business days to appear."
        state = {
            "response_type": "answer",
            "answer": draft,
            "citations": [],
            "user_id": "user_a",
            "agent_id": "agent_a",
            "tool_calls": [_search_call()],
        }

        result = await buffer.verify(state)

        assert not result.approved
        assert state["verification"]["rejected_draft"] == draft
        assert draft not in result.final_answer

    async def test_stage_telemetry_carries_the_resolution_outcome(self):
        from app.core.observability.rag_stages import (
            STAGE_CITATIONS, STAGE_CONFLICT, STAGE_FAITHFULNESS, new_record,
        )

        buffer = ResponseSafetyBuffer(resolver=_accept_all)
        search = _search_call()
        search["result"]["rag_stages"] = new_record()
        state = {
            "response_type": "answer",
            "answer": "Refunds are available within 30 days.",
            "citations": [{"chunk_id": CHUNK_A, "title": "Refund Policy"}],
            "user_id": "user_a",
            "agent_id": "agent_a",
            "tool_calls": [search],
        }

        await buffer.verify(state)

        stages = search["result"]["rag_stages"]
        assert stages[STAGE_CITATIONS]["fired"] is True
        assert stages[STAGE_FAITHFULNESS]["fired"] is True
        assert stages[STAGE_CONFLICT]["fired"] is True
        assert "cross_tenant_attempts" in stages[STAGE_CITATIONS]


class TestTheCitationFormThePromptTeaches:
    def test_conversation_n_is_a_transcript_claim_numbered_from_one(self):
        claim = classify_citation({"chunk_id": "conversation:3", "title": "Earlier in this conversation"})
        assert claim.kind == KIND_CONVERSATION
        assert claim.message_refs == ("2",), "the prompt numbers from 1; the transcript from 0"

    async def test_it_resolves_against_the_numbered_message(self):
        transcript = [
            {"role": "user", "content": "My order number is 4471."},
            {"role": "assistant", "content": "Thanks. What can I help with?"},
            {"role": "user", "content": "What order number did I give you?"},
        ]
        good = await resolve_citations(
            [{"chunk_id": "conversation:1", "title": "Earlier in this conversation", "excerpt": "4471"}],
            db=None, user_id="user_a", agent_id="agent_a", conversation_id="conv_1", transcript=transcript,
        )
        assert good.passed, good.reason

        beyond = await resolve_citations(
            [{"chunk_id": "conversation:9", "title": "Earlier in this conversation"}],
            db=None, user_id="user_a", agent_id="agent_a", conversation_id="conv_1", transcript=transcript,
        )
        assert not beyond.passed
        assert beyond.rejections[0].code == REJECT_UNVERIFIABLE_MEMORY

    def test_the_prompt_numbers_the_history_the_same_way(self):
        from app.core.agent.prompts import _format_conversation_context

        messages = [{"role": "user", "content": f"message {i}"} for i in range(1, 11)]
        rendered = _format_conversation_context(messages)
        # Only the last eight messages are shown, numbered by place in the whole history: [3] is always transcript[2].
        assert "[3] user: message 3" in rendered
        assert "[10] user: message 10" in rendered
        assert "[1]" not in rendered and "[2]" not in rendered

    def test_the_buffer_reads_the_transcript_in_the_prompts_order(self):
        from app.core.agent.safety_sources import _cited_transcript_sources, _transcript

        state = {
            "messages": [{"role": "user", "content": "My order number is 4471."}],
            "memory": {"active_messages": [
                {"role": "user", "content": "My order number is 4471."},
                {"role": "user", "content": "What order number did I give you?"},
            ]},
        }
        assert _transcript(state) == state["messages"]
        sources = _cited_transcript_sources(state, [{"chunk_id": "conversation:1", "title": "x"}])
        assert sources == [{"content": "My order number is 4471.", "title": "Earlier in this conversation", "kind": "conversation"}]
