from __future__ import annotations

from unittest.mock import AsyncMock, patch

from app.core.agent import groundedness
from app.core.faithfulness import answer_claims, lightweight_faithfulness_check

UPGRADE_SOURCE = (
    "## What happens when I upgrade?\nUpgrades take effect immediately. The unused value of your old plan is "
    "credited, and the new plan is charged right away (prorated to the end of the current cycle for monthly "
    "plans). Your usage counters are not reset when you upgrade."
)
# Was refused at deterministic confidence 0.292, though every claim is in the source above.
UPGRADE_DRAFT = (
    "Upgrades take effect immediately, so you're charged right away rather than waiting for the next cycle.\n\n"
    "1. The unused value of your Starter plan is credited back to you (prorated).\n"
    "2. The Growth plan is charged immediately, prorated to the end of your current monthly cycle.\n"
    "3. Your usage counters are not reset — whatever you've already used this cycle carries over."
)
UPGRADE_QUESTION = "If I upgrade from Starter to Growth in the middle of the month, how am I charged?"

SHEETS_SOURCE = (
    "## Google Sheets\n- AcmeFlow can add rows, update rows found by a lookup column, and read a range.\n"
    "- A sheet must have a header row. Columns are matched by header name, so renaming a header breaks steps "
    "that use it."
)
# Refused at 0.375: the list markers and the imperative verbs opening each step counted as unsupported.
SHEETS_DRAFT = (
    "That's expected behaviour, and it's an easy fix. AcmeFlow matches Google Sheets columns by header name, so "
    "when you rename a header, any step that refers to the old name breaks.\n\nTo get it working again:\n"
    "1. Open the Google Sheets step in your workflow.\n2. Re-select the column using its new header name.\n"
    "3. Save and re-run the workflow."
)


def test_a_refused_faithful_upgrade_answer_now_passes_the_overlap_tier():
    result = lightweight_faithfulness_check(UPGRADE_DRAFT, [{"content": UPGRADE_SOURCE}], context=UPGRADE_QUESTION)

    assert result["verdict"] != "UNFAITHFUL", result


def test_a_refused_faithful_troubleshooting_answer_now_passes_the_overlap_tier():
    result = lightweight_faithfulness_check(SHEETS_DRAFT, [{"content": SHEETS_SOURCE}])

    assert result["verdict"] != "UNFAITHFUL", result


def test_list_markers_and_sentence_openers_are_not_claims():
    numbers, terms = answer_claims("1. Open the step.\n2. Save it.\nShort answer: Upgrades work.")

    assert numbers == set() and terms == set()


def test_a_name_or_identifier_the_customer_used_is_an_echo_not_a_claim():
    numbers, terms = answer_claims(
        "I'll look into INV-BL-2026-10 for Brightlane.", "Invoice INV-BL-2026-10 for Brightlane was doubled",
    )

    assert numbers == set() and terms == set()


def test_a_price_the_customer_suggested_is_still_checked():
    result = lightweight_faithfulness_check(
        "Yes, the Growth plan is USD 49 per month.",
        [{"content": "Growth: USD 99 per month or USD 990 per year."}],
        context="Is the Growth plan $49?",
    )

    assert "49" in result["unsupported_numbers"] and result["verdict"] != "FAITHFUL", result


def test_thousands_separators_and_trailing_zeros_compare_as_numbers():
    result = lightweight_faithfulness_check(
        "Business costs USD 2990 a year, or 299.00 a month.", [{"content": "Business: USD 2,990 per year, 299 monthly."}],
    )

    assert result["unsupported_numbers"] == [] and result["verdict"] == "FAITHFUL", result


class TestTheJudgesVerdictIsItsFirstLine:
    def test_supported_with_a_note_is_supported(self):
        assert groundedness._parse_verdict("SUPPORTED\nNo unsupported claims.") is True

    def test_unsupported_names_the_claim_on_the_next_line(self):
        assert groundedness._parse_verdict("UNSUPPORTED\nThe old URL stops working immediately.") is False


async def test_the_judge_reads_the_question_as_context():
    asked: list[str] = []

    async def judge(prompt):
        asked.append(prompt)
        return "SUPPORTED"

    with patch.dict(groundedness._JUDGE_CACHE, clear=True), \
         patch("app.core.cache.layer.get_json", AsyncMock(return_value=None)), \
         patch("app.core.cache.layer.set_json", AsyncMock()), \
         patch.object(groundedness, "_judge_completion", judge):
        assert await groundedness._llm_judge("Yes.", [{"title": "T", "content": "x"}], question="Is it on?") is True

    assert "CUSTOMER QUESTION:\nIs it on?" in asked[0]


async def test_with_no_judge_an_unstated_number_is_refused_and_recorded():
    result = await groundedness.verify_groundedness(
        "The Growth plan costs USD 49.", [{"title": "Plans", "content": "Growth costs USD 99."}],
        judge=AsyncMock(return_value=None),
    )

    assert not result.passed and result.details["unsupported_numbers"] == ["49"]
    assert result.details["judge"] == "unavailable"


async def test_with_no_judge_an_uncertain_answer_without_numbers_keeps_the_overlap_verdict():
    result = await groundedness.verify_groundedness(
        "Yes, Snowflake is supported.", [{"title": "Integrations", "content": "Advanced integrations: Snowflake."}],
        judge=AsyncMock(return_value=None),
    )

    assert result.passed
