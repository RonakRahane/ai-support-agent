from __future__ import annotations

import pytest

from app.core.agent.verification import check_conflict
from app.rag.conflict import (
    SEVERITY_LLM,
    SEVERITY_NEGATION,
    SEVERITY_NUMERIC,
    detect_conflict,
)


def _chunk(chunk_id: str, content: str) -> dict:
    return {"id": chunk_id, "content": content, "title": "Policy"}


@pytest.mark.asyncio
async def test_explicit_negation_is_detected_at_high_severity():
    result = await detect_conflict([
        _chunk("a", "All sale items are not refundable under any circumstances."),
        _chunk("b", "Sale items are refundable within the standard window."),
    ])

    assert result.has_conflict
    assert result.severity == SEVERITY_NEGATION
    assert set(result.conflicting_chunk_ids) == {"a", "b"}


@pytest.mark.asyncio
async def test_numeric_contradiction_on_one_policy_is_detected():
    result = await detect_conflict([
        _chunk("a", "Returns are accepted within 30 days of delivery."),
        _chunk("b", "Returns are accepted within 14 days of delivery."),
    ])

    assert result.has_conflict
    assert result.severity == SEVERITY_NUMERIC
    assert "30" in result.explanation or "14" in result.explanation


@pytest.mark.asyncio
async def test_agreeing_sources_produce_no_conflict():
    result = await detect_conflict([
        _chunk("a", "Returns are accepted within 30 days of delivery."),
        _chunk("b", "You may return an item up to 30 days after it arrives."),
    ])

    assert not result.has_conflict
    assert result.severity == 0.0


@pytest.mark.asyncio
async def test_a_single_chunk_cannot_conflict():
    result = await detect_conflict([_chunk("a", "Returns within 30 days.")])
    assert not result.has_conflict


@pytest.mark.asyncio
async def test_the_llm_fallback_is_not_called_by_default():
    called = False

    async def _llm(*args, **kwargs):
        nonlocal called
        called = True
        return "NO_CONFLICT"

    await detect_conflict([
        _chunk("a", "Shipping takes 3-5 business days."),
        _chunk("b", "Orders arrive quickly."),
    ])
    assert not called, "the heuristic path called the LLM"

    await detect_conflict(
        [_chunk("a", "Ships in 3-5 days."), _chunk("b", "Delivery within 24 hours.")],
        llm_fn=_llm,
    )
    assert called, "an explicitly supplied LLM was not used"


def test_the_gate_now_reads_the_key_the_tool_emits():
    state = {
        "tool_calls": [{
            "tool_name": "search_kb",
            "result": {
                "has_conflict": True,
                "conflict_explanation": "30 days vs 14 days",
                "conflict_severity": SEVERITY_NUMERIC,
            },
        }]
    }

    verdict = check_conflict(state)

    assert not verdict.passed, "stage 7 did not fire on a flagged conflict"
    assert "escalate" in verdict.reason.lower()
    assert "30 days vs 14 days" in verdict.reason, "the reason lost the explanation"


def test_the_gate_ignores_the_old_dead_key():
    state = {"tool_calls": [{"tool_name": "search_kb", "result": {"conflict_detected": True}}]}

    assert check_conflict(state).passed


def test_the_gate_passes_when_no_conflict_was_flagged():
    state = {
        "tool_calls": [{
            "tool_name": "search_kb",
            "result": {"has_conflict": False, "conflict_severity": 0.0},
        }]
    }

    assert check_conflict(state).passed


def test_the_gate_tolerates_a_tool_result_that_is_not_a_dict():
    state = {"tool_calls": [{"tool_name": "escalate_to_human", "result": "ticket created"}]}

    assert check_conflict(state).passed


def test_severity_ranks_by_evidence_strength():
    assert SEVERITY_NEGATION > SEVERITY_NUMERIC > SEVERITY_LLM


def test_the_default_threshold_admits_all_three_methods():
    """Raising the 0.70 default toward 0.85 silences LLM-detected conflicts first, so a threshold change must update this."""
    from app.config import Settings

    threshold = Settings(_env_file=None, LLM_PROVIDER="ollama", LLM_MODEL="t").RAG_CONFLICT_THRESHOLD

    assert threshold == 0.70
    assert all(s >= threshold for s in (SEVERITY_NEGATION, SEVERITY_NUMERIC, SEVERITY_LLM))


class TestADisabledStageSaysSoRatherThanLookingBroken:
    def test_a_skip_is_recorded_with_its_reason_and_is_not_a_run(self):
        from app.core.observability.rag_stages import (
            STAGE_COMPRESSION, new_record, record_skip,
        )

        stages = new_record()
        record_skip(stages, STAGE_COMPRESSION, "disabled")

        assert stages[STAGE_COMPRESSION] == {"fired": False, "skipped": "disabled"}, (
            "a skipped stage must stay unfired — a skip is not a run — while "
            "saying why"
        )

    def test_a_stage_nobody_touched_is_still_bare(self):
        from app.core.observability.rag_stages import STAGE_COMPRESSION, new_record

        assert new_record()[STAGE_COMPRESSION] == {"fired": False}

    def test_a_recorded_skip_survives_the_merge_into_the_run(self):
        from app.core.observability.rag_stages import (
            STAGE_COMPRESSION, merge_from_tool_calls,
        )

        merged = merge_from_tool_calls([{
            "result": {"rag_stages": {STAGE_COMPRESSION: {"fired": False, "skipped": "disabled"}}},
        }])

        assert merged[STAGE_COMPRESSION] == {"fired": False, "skipped": "disabled"}

    def test_a_later_skip_does_not_erase_an_earlier_run_of_the_same_stage(self):
        from app.core.observability.rag_stages import (
            STAGE_COMPRESSION, merge_from_tool_calls,
        )

        merged = merge_from_tool_calls([
            {"result": {"rag_stages": {STAGE_COMPRESSION: {"fired": True, "chunks_in": 4, "chunks_out": 2}}}},
            {"result": {"rag_stages": {STAGE_COMPRESSION: {"fired": False, "skipped": "disabled"}}}},
        ])

        assert merged[STAGE_COMPRESSION]["fired"] is True
        assert merged[STAGE_COMPRESSION]["chunks_out"] == 2
