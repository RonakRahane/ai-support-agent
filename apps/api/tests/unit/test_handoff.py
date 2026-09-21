from __future__ import annotations

import re
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.agent import handoff_ticket
from app.core.agent.handoff import (
    AGENT_REQUESTED, ALL_CODES, BUDGET_EXCEEDED, CUSTOMER_REQUESTED, GUARDRAIL_SELF_HARM,
    KNOWLEDGE_GAP, LOW_CONFIDENCE, PROVIDER_UNAVAILABLE, SOURCES_CONFLICT, VERIFICATION_FAILED,
    code_for_agent_escalation, code_for_rejected_draft, customer_message,
)
from app.core.agent.handoff_ticket import finalise_handoff

EMPTY = {"tool_name": "search_kb", "success": True, "result": {"chunks": [], "below_threshold": True}}
HIT = {"tool_name": "search_kb", "success": True, "result": {"chunks": [{"chunk_id": "c", "title": "Refunds"}]}}

_TECHNICAL = re.compile(
    r"search_kb|submit_answer|escalate_to_human|tool|threshold|verification|provider|model|"
    r"citation|groundedness|budget|iteration|LLM|API",
    re.I,
)


class TestTheCodeSaysWhatHappened:
    def test_every_code_fits_the_column(self):
        assert all(len(code) <= 40 for code in ALL_CODES)

    def test_a_customer_who_asked_for_a_person_is_recognised(self):
        assert code_for_agent_escalation("Customer explicitly requested to speak with a human agent.", [HIT]) == CUSTOMER_REQUESTED
        assert code_for_agent_escalation("The customer asked for a real person.", []) == CUSTOMER_REQUESTED
        assert code_for_agent_escalation("Customer wants to talk to someone.", []) == CUSTOMER_REQUESTED

    def test_the_product_calling_the_model_an_agent_is_not_a_request_for_one(self):
        assert code_for_agent_escalation("The customer wants a refund the agent cannot issue.", [HIT]) == AGENT_REQUESTED
        assert code_for_agent_escalation("Customer wants a replacement and someone already emailed them.", [HIT]) == AGENT_REQUESTED
        assert code_for_agent_escalation("The customer requested a refund which requires a person to approve.", [HIT]) == AGENT_REQUESTED

    def test_empty_searches_are_a_knowledge_gap(self):
        assert code_for_agent_escalation("No information about Canada shipping was found.", [EMPTY, EMPTY]) == KNOWLEDGE_GAP
        assert code_for_agent_escalation("Sources found but the request needs a refund I cannot issue.", [HIT]) == AGENT_REQUESTED
        assert code_for_agent_escalation("Needs a human.", []) == AGENT_REQUESTED, "no search at all is not a gap"

    def test_the_buffers_checks_map_to_the_two_codes_a_customer_can_act_on(self):
        assert code_for_rejected_draft(["conflict"]) == SOURCES_CONFLICT
        assert code_for_rejected_draft(["confidence_floor"]) == LOW_CONFIDENCE
        assert code_for_rejected_draft(["citation_resolution", "groundedness"]) == VERIFICATION_FAILED
        assert code_for_rejected_draft([]) == VERIFICATION_FAILED


class TestTheCustomersSentence:
    @pytest.mark.parametrize("code", ALL_CODES)
    def test_every_sentence_is_plain_and_carries_the_reference(self, code):
        text = customer_message(code, ticket_id="ESC-1234AB")
        assert "ESC-1234AB" in text
        assert not _TECHNICAL.search(text), f"{code}: {text}"
        assert text[0].isupper() and text.rstrip().endswith(".")

    def test_the_sentences_differ_by_reason(self):
        assert len({customer_message(c, ticket_id="ESC-1") for c in ALL_CODES}) >= 8

    def test_no_ticket_means_no_reference_and_no_false_promise_of_one(self):
        text = customer_message(KNOWLEDGE_GAP, ticket_id=None)
        assert "reference" not in text.lower()
        assert "support team" in text

    def test_the_knowledge_gap_sentence_says_the_help_content_had_nothing(self):
        assert "couldn't find anything" in customer_message(KNOWLEDGE_GAP, ticket_id="ESC-1")

    def test_a_provider_outage_invites_a_retry_rather_than_blaming_the_agent(self):
        text = customer_message(PROVIDER_UNAVAILABLE, ticket_id="ESC-1")
        assert "try again" in text and "my side" in text

    def test_the_models_own_words_are_used_when_they_name_nothing_internal(self):
        text = customer_message(
            AGENT_REQUESTED, ticket_id="ESC-9",
            written_by_model="I can't issue refunds myself, so I've asked a colleague to process this for you",
        )
        assert text.startswith("I can't issue refunds myself")
        assert text.endswith("Your reference is ESC-9.")

    def test_the_models_words_are_dropped_when_they_leak(self):
        text = customer_message(
            AGENT_REQUESTED, ticket_id="ESC-9",
            written_by_model="My search_kb tool returned nothing above the confidence threshold.",
        )
        assert "search_kb" not in text and "threshold" not in text
        assert "ESC-9" in text


class TestEveryHandoffGetsATicket:
    def _state(self, **escalation):
        return {
            "response_type": "escalate", "conversation_id": "conv-1", "query": "Do you ship to Canada?",
            "answer": "I want to make sure you get accurate information. Let me connect you with our support team.",
            "escalation": escalation, "confidence": {"score": 0.0},
            "tool_calls": [EMPTY, EMPTY],
        }

    @pytest.mark.asyncio
    async def test_a_runtime_escalation_without_a_ticket_gets_one(self):
        handler = MagicMock()
        handler.create = AsyncMock(return_value={"ticket_id": "ESC-AB12CD", "priority": "medium", "reason": "r", "status": "pending"})
        state = self._state(reason="Reached maximum tool call limit (5).", reason_code=BUDGET_EXCEEDED)
        with patch("app.tools.escalation.EscalationHandler", return_value=handler):
            await finalise_handoff(MagicMock(), state)

        handler.create.assert_awaited_once()
        assert handler.create.await_args.kwargs["reason_code"] == BUDGET_EXCEEDED
        assert handler.create.await_args.kwargs["conversation_id"] == "conv-1"
        assert state["escalation"]["ticket_id"] == "ESC-AB12CD"
        assert "ESC-AB12CD" in state["answer"]
        assert "more digging" in state["answer"]

    @pytest.mark.asyncio
    async def test_the_models_own_ticket_is_not_duplicated(self):
        handler = MagicMock(); handler.create = AsyncMock()
        state = self._state(ticket_id="ESC-EXIST", reason="Customer asked for a human.", reason_code=CUSTOMER_REQUESTED)
        with patch("app.tools.escalation.EscalationHandler", return_value=handler):
            await finalise_handoff(MagicMock(), state)
        handler.create.assert_not_awaited()
        assert state["answer"].startswith("You asked for a person")
        assert "ESC-EXIST" in state["answer"]

    @pytest.mark.asyncio
    async def test_a_ticket_that_fails_to_write_makes_no_promise_of_a_reference(self):
        handler = MagicMock(); handler.create = AsyncMock(side_effect=RuntimeError("db down"))
        state = self._state(reason="x", reason_code=KNOWLEDGE_GAP)
        with patch("app.tools.escalation.EscalationHandler", return_value=handler):
            await finalise_handoff(MagicMock(), state)
        assert "reference" not in state["answer"].lower()
        assert "support team" in state["answer"]

    @pytest.mark.asyncio
    async def test_an_answer_is_left_alone(self):
        state = {"response_type": "answer", "answer": "Refunds take 14 days."}
        await finalise_handoff(MagicMock(), state)
        assert state["answer"] == "Refunds take 14 days."

    @pytest.mark.asyncio
    async def test_the_self_harm_refusal_gets_a_ticket_and_keeps_its_words(self):
        handler = MagicMock()
        handler.create = AsyncMock(return_value={"ticket_id": "ESC-SAFE01", "priority": "high", "reason": "r", "status": "pending"})
        refusal = "I am not the right help for this, and I do not want to leave you with a bot. I am passing this to a person now."
        state = {"halt": "blocked", "policy_result": {"policy_name": "guardrail:self_harm"},
                 "conversation_id": "conv-2", "query": "…", "answer": refusal, "tool_calls": [], "confidence": {}}
        with patch("app.tools.escalation.EscalationHandler", return_value=handler):
            await handoff_ticket.ticket_for_guardrail_block(MagicMock(), state)
        assert handler.create.await_args.kwargs["reason_code"] == GUARDRAIL_SELF_HARM
        assert state["answer"].startswith(refusal)
        assert "ESC-SAFE01" in state["answer"]

    @pytest.mark.asyncio
    async def test_other_blocks_get_no_ticket(self):
        handler = MagicMock(); handler.create = AsyncMock()
        state = {"halt": "blocked", "policy_result": {"policy_name": "guardrail:abuse"}, "answer": "No.", "conversation_id": "c"}
        with patch("app.tools.escalation.EscalationHandler", return_value=handler):
            await handoff_ticket.ticket_for_guardrail_block(MagicMock(), state)
        handler.create.assert_not_awaited()


class TestTheVisitorIsToldHowAPersonWillReply:
    def test_online_means_here_in_this_chat_and_no_email(self):
        text = customer_message(KNOWLEDGE_GAP, ticket_id="ESC-1", human_available=True)
        assert "reply right here in this chat" in text and "email" not in text and "ESC-1" in text

    def test_offline_asks_for_the_email_they_will_reply_to(self):
        text = customer_message(KNOWLEDGE_GAP, ticket_id="ESC-1", human_available=False)
        assert "Nobody is online right now" in text and "leave your email below" in text and "ESC-1" in text

    def test_the_dashboard_keeps_the_plain_sentence(self):
        assert "pick it up from here" in customer_message(KNOWLEDGE_GAP, ticket_id="ESC-1")

    @pytest.mark.asyncio
    async def test_a_widget_ticket_carries_whether_anyone_is_online(self):
        handler = MagicMock()
        handler.create = AsyncMock(return_value={"ticket_id": "ESC-2", "priority": "high", "reason": "r", "status": "pending"})
        state = {
            "response_type": "escalate", "conversation_id": "conv-1", "query": "q", "source": "widget",
            "answer": "", "escalation": {"ticket_id": None, "reason_code": KNOWLEDGE_GAP, "reason": "r"},
            "confidence": {"score": 0.0}, "tool_calls": [EMPTY], "agent_snapshot": {"support_available": False},
        }
        with patch("app.tools.escalation.EscalationHandler", return_value=handler), \
                patch("app.core.agent.handoff_ticket.should_offer", return_value=False):
            await finalise_handoff(MagicMock(), state)
        assert state["escalation"]["human_available"] is False
        assert "leave your email below" in state["answer"]
        from app.api.routes.chat import _public_escalation
        assert _public_escalation(state["escalation"])["human_available"] is False


class TestOneOpenTicketPerConversation:
    @pytest.mark.asyncio
    async def test_a_later_handoff_joins_the_open_ticket_and_a_crisis_raises_it(self):
        from app.tools.escalation import EscalationHandler
        open_ticket = MagicMock(ticket_id="ESC-OPEN", priority="medium", reason="knowledge gap", status="pending",
                                reason_code="knowledge_gap")
        result = MagicMock(); result.scalars.return_value.first.return_value = open_ticket
        db = MagicMock(); db.execute = AsyncMock(return_value=result); db.flush = AsyncMock(); db.add = MagicMock()
        ticket = await EscalationHandler(db).create(
            conversation_id="00000000-0000-0000-0000-000000000001", query="q",
            reason="Inbound message matched the self-harm guardrail.", confidence_score=0.0,
            reason_code="guardrail_self_harm",
        )
        db.add.assert_not_called()
        assert ticket["ticket_id"] == "ESC-OPEN" and ticket["already_open"] is True
        assert open_ticket.priority == "critical" and open_ticket.reason_code == "guardrail_self_harm"


class TestAnAnswerThatPromisesAPersonFilesTheTicket:
    """"I'm handing this to our Security team now" must file a ticket, not just say so."""

    @pytest.mark.parametrize("text", [
        "Rotate the key now. I'm handing this to a person on our Security team now so they can follow up.",
        "I've passed your request to Billing for a case-by-case review.",
        "We'll connect you with a specialist today.",
    ])
    def test_a_first_person_promise_is_recognised(self, text):
        from app.core.agent.handoff_ticket import promises_a_person

        assert promises_a_person(text)

    @pytest.mark.parametrize("text", [
        "That has to be done by a person on our team, so I've flagged it for them.",
        "A support agent will pick this up and confirm the cancellation and refund with you directly.",
        "Someone from our support team will get back to you shortly.",
        "Our team will confirm the replacement with you by email.",
    ])
    def test_a_person_who_will_follow_up_on_this_case_is_a_promise(self, text):
        from app.core.agent.handoff_ticket import promises_a_person

        assert promises_a_person(text)

    @pytest.mark.parametrize("text", [
        "I can pass this to the team if you'd like.",
        "Would you like me to connect you with a person?",
        "Then contact support so our Security team can review the logs.",
        "Upgrades take effect immediately.",
        "Our support team replies to emails within one business day.",
        "Our team will never ask for your password.",
        "A specialist will be able to help with on-site installs in most cities.",
    ])
    def test_an_offer_or_an_instruction_is_not_a_promise(self, text):
        from app.core.agent.handoff_ticket import promises_a_person

        assert not promises_a_person(text)

    async def test_the_promise_files_a_ticket_and_names_its_reference(self):
        from app.core.agent.handoff_ticket import honour_promised_handoff

        state = {
            "response_type": "answer", "conversation_id": "c1", "query": "someone got hold of our API key",
            "answer": "Rotate it now. I'm handing this to our Security team now.", "tool_calls": [],
        }
        handler = MagicMock()
        handler.create = AsyncMock(return_value={"ticket_id": "ESC-PROM1", "priority": "high", "reason": "r",
                                                 "status": "pending"})
        with patch("app.tools.escalation.EscalationHandler", return_value=handler):
            await honour_promised_handoff(MagicMock(), state)

        assert state["answer"].endswith("Your reference is ESC-PROM1.")
        assert state["response_type"] == "answer", "the verified answer must still reach the customer"
        assert handler.create.await_args.kwargs["reason_code"] == "agent_requested"
