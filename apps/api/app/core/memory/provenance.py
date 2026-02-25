from __future__ import annotations

from app.db.models import AgentMemory

# The author goes behind a prefix that cannot collide with a conversation UUID, never a fake thread id.
MANUAL_PROVENANCE_PREFIX = "manual:"


def manual_provenance(author: str) -> str:
    if not author:
        raise ValueError("A manual memory entry requires the author who wrote it.")
    return f"{MANUAL_PROVENANCE_PREFIX}{author}"


def is_manual_provenance(value: str | None) -> bool:
    return bool(value) and str(value).startswith(MANUAL_PROVENANCE_PREFIX)


def learned_clause():
    """SQL for entries the system proposed from conversations, never ones a person wrote or imported by hand."""
    return ~AgentMemory.source_thread_id.startswith(MANUAL_PROVENANCE_PREFIX)


def provenance_of(entry: AgentMemory) -> dict:
    if is_manual_provenance(entry.source_thread_id):
        return {
            "kind": "manual",
            "author": str(entry.source_thread_id)[len(MANUAL_PROVENANCE_PREFIX):],
            "thread_id": None,
            "run_id": None,
        }
    return {
        "kind": "conversation",
        "author": None,
        "thread_id": entry.source_thread_id,
        "run_id": entry.source_run_id,
    }
