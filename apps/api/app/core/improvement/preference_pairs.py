from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.improvement.preferences import (
    ANSWER_THUMBS_DOWN,
    CORRECTION,
    INBOX_HUMAN_REPLY,
    MEMORY_APPROVED,
    MEMORY_EDITED_THEN_APPROVED,
    MEMORY_REJECTED,
    MIN_TEXT_CHARS,
    NEGATIVE,
    POSITIVE,
    PreferencePair,
)
from app.core.time import as_utc
from app.db.models import (
    AgentMemory,
    AgentMemoryVersion,
    AgentRun,
    Message,
)


@dataclass(frozen=True)
class Exchange:
    conversation_id: str
    question: str
    answer: str
    run_id: str | None = None
    rag_stages: dict | None = None
    occurred_at: datetime | None = None


def memory_pairs(
    entry: AgentMemory, versions: Sequence[AgentMemoryVersion],
) -> list[PreferencePair]:
    ordered = sorted(versions, key=lambda v: v.version or 0)
    situation = f"[{entry.section}] {entry.title}\n{entry.summary}"
    current = (entry.details_md or "").strip()
    original = (ordered[0].details_md or "").strip() if ordered else ""
    provenance = {
        "memory_id": str(entry.id),
        "section": entry.section,
        "source_thread_id": entry.source_thread_id,
        "source_run_id": entry.source_run_id,
    }

    if entry.status == "active" and entry.activated_by:
        if original and original != current:
            return [
                PreferencePair(
                    signal=MEMORY_EDITED_THEN_APPROVED,
                    label=CORRECTION,
                    prompt=situation,
                    chosen=current,
                    rejected=original,
                    reason=_edit_reason(ordered),
                    provenance={**provenance, "activated_by": entry.activated_by},
                    occurred_at=entry.activated_at,
                )
            ]
        return [
            PreferencePair(
                signal=MEMORY_APPROVED,
                label=POSITIVE,
                prompt=situation,
                chosen=current,
                rejected=None,
                provenance={**provenance, "activated_by": entry.activated_by},
                occurred_at=entry.activated_at,
            )
        ]

    if entry.status == "archived":
        return [
            PreferencePair(
                signal=MEMORY_REJECTED,
                label=NEGATIVE,
                prompt=situation,
                chosen=None,
                rejected=current,
                reason=_archive_reason(ordered),
                provenance=provenance,
                occurred_at=entry.updated_at,
            )
        ]

    return []


def thumbs_down_pair(
    exchange: Exchange, *, comment: str = "", source: str = "widget", feedback_id: str = "",
) -> PreferencePair:
    has_correction = len((comment or "").strip()) >= MIN_TEXT_CHARS
    return PreferencePair(
        signal=ANSWER_THUMBS_DOWN,
        label=CORRECTION if has_correction else NEGATIVE,
        prompt=exchange.question,
        chosen=comment.strip() if has_correction else None,
        rejected=exchange.answer,
        reason="rated unhelpful by the reader",
        provenance={
            "feedback_id": feedback_id,
            "agent_run_id": exchange.run_id,
            "conversation_id": exchange.conversation_id,
            "feedback_source": source,
        },
        rag_stages=exchange.rag_stages,
        occurred_at=exchange.occurred_at,
    )


def human_reply_pair(
    exchange: Exchange, *, reply: str, author_id: str, message_id: str = "",
) -> PreferencePair:
    attempted = (exchange.answer or "").strip()
    return PreferencePair(
        signal=INBOX_HUMAN_REPLY,
        label=CORRECTION if attempted else POSITIVE,
        prompt=exchange.question,
        chosen=reply.strip(),
        rejected=attempted or None,
        reason="answered by a support person" if not attempted
        else "a person replaced the agent's answer",
        provenance={
            "message_id": message_id,
            "author_id": author_id,
            "conversation_id": exchange.conversation_id,
            "agent_run_id": exchange.run_id,
        },
        rag_stages=exchange.rag_stages,
        occurred_at=exchange.occurred_at,
    )


def _edit_reason(versions: Sequence[AgentMemoryVersion]) -> str:
    for version in versions:
        if (version.change_reason or "").strip() not in ("", "edited", "archived"):
            return version.change_reason.strip()
    return "edited before approval"


def _archive_reason(versions: Sequence[AgentMemoryVersion]) -> str:
    reasons = [
        (v.change_reason or "").strip()
        for v in reversed(list(versions))
        if (v.change_reason or "").strip() not in ("", "edited")
    ]
    return reasons[0] if reasons else "archived without a stated reason"


MAX_ANSWER_DISTANCE = timedelta(minutes=2)


def _exchange_at(
    messages: Sequence[Message], *, at: datetime | None, conversation_id: str,
    run_id: str, rag_stages: dict | None,
) -> Exchange | None:
    """Pairs the answer nearest in time to the run: the run row can be saved before or after its answer."""
    if at is None:
        return None

    answers = [m for m in messages if m.role == "assistant" and m.created_at]
    if not answers:
        return None
    answer = min(answers, key=lambda m: abs((as_utc(m.created_at) - as_utc(at)).total_seconds()))
    if abs((as_utc(answer.created_at) - as_utc(at)).total_seconds()) > MAX_ANSWER_DISTANCE.total_seconds():
        return None
    question = _last_customer_question(messages, before=answer)
    if question is None:
        return None

    return Exchange(
        conversation_id=conversation_id,
        question=question,
        answer=answer.content or "",
        run_id=run_id,
        rag_stages=rag_stages,
        occurred_at=answer.created_at,
    )


def _exchange_before(
    messages: Sequence[Message], *, reply: Message, conversation_id: str,
    runs: Sequence[AgentRun],
) -> Exchange | None:
    earlier = [m for m in messages if m.created_at and reply.created_at
               and m.created_at < reply.created_at]
    question = _last_customer_question(earlier, before=None)
    if question is None:
        return None

    attempt = next(
        (m for m in reversed(earlier) if m.role == "assistant"), None
    )
    recent_run = next(
        (r for r in reversed(list(runs))
         if r.created_at and reply.created_at and r.created_at <= reply.created_at),
        None,
    )

    return Exchange(
        conversation_id=conversation_id,
        question=question,
        answer=(attempt.content or "") if attempt else "",
        run_id=str(recent_run.id) if recent_run is not None else None,
        rag_stages=recent_run.rag_stages if recent_run is not None else None,
        occurred_at=reply.created_at,
    )


def _last_customer_question(
    messages: Sequence[Message], *, before: Message | None,
) -> str | None:
    cutoff = before.created_at if before is not None else None
    for message in reversed(list(messages)):
        if message.role != "user":
            continue
        if cutoff and message.created_at and message.created_at >= cutoff:
            continue
        text = (message.content or "").strip()
        if text:
            return text
    return None
