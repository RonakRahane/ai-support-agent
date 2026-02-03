"""Every stage starts as not fired, so a stage that never ran is visible."""

from __future__ import annotations

from typing import Any

from app.core.agent.phases import emit_phase


STAGE_HYBRID_SEARCH = "s1_hybrid_search"
STAGE_RELEVANCE_GATE = "s2_relevance_gate"
STAGE_RERANK = "s3_rerank"
STAGE_COMPRESSION = "s4_compression"
STAGE_CITATIONS = "s5_citations"
STAGE_FAITHFULNESS = "s6_faithfulness"
STAGE_CONFLICT = "s7_conflict"


def new_record() -> dict[str, Any]:
    return {
        stage: {"fired": False}
        for stage in (
            STAGE_HYBRID_SEARCH,
            STAGE_RELEVANCE_GATE,
            STAGE_RERANK,
            STAGE_COMPRESSION,
            STAGE_CITATIONS,
            STAGE_FAITHFULNESS,
            STAGE_CONFLICT,
        )
    }


def record(telemetry: dict | None, stage: str, **fields: Any) -> None:
    """Announces the stage before the None check, so the customer's progress string and fired flag agree."""
    emit_phase(stage)
    if telemetry is None:
        return
    telemetry[stage] = {"fired": True, **fields}


def record_skip(telemetry: dict | None, stage: str, reason: str, **fields: Any) -> None:
    if telemetry is None:
        return
    telemetry[stage] = {"fired": False, "skipped": reason, **fields}


def merge_from_tool_calls(tool_calls: list[dict]) -> dict[str, Any] | None:
    merged: dict[str, Any] | None = None
    searches = 0

    for call in tool_calls or []:
        result = call.get("result")
        if not isinstance(result, dict):
            continue
        stages = result.get("rag_stages")
        if not isinstance(stages, dict):
            continue

        searches += 1
        if merged is None:
            merged = new_record()
        for stage, data in stages.items():
            if not isinstance(data, dict):
                continue
            if data.get("fired"):
                merged[stage] = data
            elif data.get("skipped") and not merged[stage].get("fired"):
                # A skip never replaces a stage that fired: a turn that searches twice should read as compressed.
                merged[stage] = data

    if merged is not None:
        merged["search_count"] = searches
    return merged
