"""Best-effort: failures are logged and never break the request that set them off."""

from __future__ import annotations

import logging

from sqlalchemy import Text, select
from sqlalchemy.dialects.postgresql import array
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utc_now
from app.db.models import Conversation, KnowledgeGap, Message

logger = logging.getLogger(__name__)

TRANSCRIPT_TURNS = 20

DETECTION_WINDOW_HOURS = 14 * 24


async def learn_from_resolved_ticket(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    conversation_id: str,
    ticket_id: str,
    resolution_notes: str = "",
) -> int:
    try:
        from app.core.memory.extraction import extract_and_propose

        transcript = await _transcript(db, conversation_id)
        if not transcript:
            logger.info(
                "Ticket %s resolved with no transcript to learn from.", ticket_id
            )
            return 0

        result = await extract_and_propose(
            db,
            user_id=user_id,
            agent_id=agent_id,
            source_thread_id=str(conversation_id),
            source_run_id=ticket_id,
            transcript=transcript,
            human_correction=resolution_notes or None,
        )

        proposed = len(getattr(result, "proposed", []) or [])
        from app.core.improvement.suggestions import record_rules_from_ticket

        await record_rules_from_ticket(
            db, user_id=user_id, agent_id=agent_id, conversation_id=conversation_id,
            ticket_id=ticket_id, memories=list(getattr(result, "proposed", []) or []),
        )
        facts = list(getattr(result, "knowledge_gap_candidates", []) or [])
        routed = await route_facts_to_gaps(
            db,
            user_id=user_id,
            agent_id=agent_id,
            conversation_id=conversation_id,
            ticket_id=ticket_id,
            resolution_notes=resolution_notes,
            facts=facts,
        )
        logger.info(
            "Ticket %s: %d memory entry(s) proposed, %d fact(s) routed to %d knowledge gap(s).",
            ticket_id, proposed, len(facts), routed,
        )
        return proposed
    except Exception:
        logger.exception(
            "Learning from resolved ticket %s failed; the resolution stands.", ticket_id
        )
        return 0


def _personal_data_in(text: str) -> str | None:
    from app.core.memory.admission import _find_pii
    from app.core.memory.extraction_types import Candidate

    return _find_pii(Candidate(
        section="playbook", title="", summary=text, details_md="",
        why_not_a_document="", confidence=0.0,
    ))


async def route_facts_to_gaps(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    conversation_id: str,
    ticket_id: str,
    resolution_notes: str = "",
    facts: list | None = None,
) -> int:
    from app.db.models import AgentRun

    note = (resolution_notes or "").strip()
    fact_lines = [
        f"- {getattr(f.candidate, 'title', '').strip()}: {getattr(f.candidate, 'summary', '').strip()}".rstrip(": ")
        for f in (facts or [])
        if getattr(f, "candidate", None) is not None
    ]
    # Drafts feed every customer's answers, so a line naming this customer is dropped, not redacted.
    if note and _personal_data_in(note):
        logger.info("Ticket %s: resolution note names the customer; not drafted.", ticket_id)
        note = ""
    fact_lines = [line for line in fact_lines if not _personal_data_in(line)]
    if not note and not fact_lines:
        return 0

    run_ids = [
        str(run_id) for run_id in (
            await db.execute(
                select(AgentRun.id).where(
                    AgentRun.agent_id == agent_id,
                    AgentRun.user_id == user_id,
                    AgentRun.conversation_id == conversation_id,
                )
            )
        ).scalars().all()
    ]
    if not run_ids:
        return 0

    async def open_gaps_for_runs() -> list[KnowledgeGap]:
        return list((
            await db.execute(
                select(KnowledgeGap).where(
                    KnowledgeGap.user_id == user_id,
                    KnowledgeGap.agent_id == agent_id,
                    KnowledgeGap.status == "open",
                    KnowledgeGap.sample_run_ids.has_any(array(run_ids, type_=Text)),
                )
            )
        ).scalars().all())

    gaps = await open_gaps_for_runs()
    if not gaps:
        await refresh_gaps(db, user_id=user_id, agent_id=agent_id)
        gaps = await open_gaps_for_runs()

    parts: list[str] = []
    if note:
        parts.append(note)
    if fact_lines:
        parts.append("What the conversation established:\n" + "\n".join(fact_lines))
    parts.append(
        f"_Drafted from the resolution of ticket {ticket_id}, written by a person. "
        "Review it, then add it to the knowledge base._"
    )
    draft = "\n\n".join(parts)

    routed = 0
    for gap in gaps:
        existing = (gap.suggested_content or "").strip()
        if ticket_id in existing:
            continue
        gap.suggested_content = f"{existing}\n\n---\n\n{draft}" if existing else draft
        routed += 1
    return routed


async def refresh_gaps(
    db: AsyncSession, *, user_id: str, agent_id: str,
    window_hours: int = DETECTION_WINDOW_HOURS,
) -> int:
    try:
        from app.core.gaps.detector import detect_gaps
        from app.core.gaps.sync import sync_gaps

        detected = await detect_gaps(
            db, user_id=user_id, agent_id=agent_id, window_hours=window_hours,
        )
        if not detected:
            logger.info(
                "Gap sweep for agent %s found nothing in %dh.", agent_id, window_hours,
            )
            return 0

        rows = await sync_gaps(db, user_id=user_id, agent_id=agent_id, gaps=detected)
        logger.info(
            "Gap sweep for agent %s: %d cluster(s) detected, %d row(s) synced.",
            agent_id, len(detected), len(rows),
        )
        return len(rows)
    except Exception:
        logger.exception("Gap detection sweep failed for agent %s.", agent_id)
        return 0


async def verify_resolved_gap(
    db: AsyncSession, *, user_id: str, agent_id: str, gap_id: str,
) -> bool | None:
    gap = (
        await db.execute(
            select(KnowledgeGap).where(
                KnowledgeGap.id == gap_id,
                KnowledgeGap.user_id == user_id,
                KnowledgeGap.agent_id == agent_id,
            )
        )
    ).scalar_one_or_none()

    if gap is None:
        return None
    if gap.resolved_at is None:
        logger.info("Gap %s is not resolved; nothing to verify.", gap_id)
        return None

    try:
        import uuid as _uuid

        from app.core.agent.runtime import AgentRuntime

        conversation = Conversation(
            id=_uuid.uuid4(), user_id=user_id, agent_id=agent_id, status="active",
            source="dashboard",
        )
        db.add(conversation)
        await db.flush()

        from app.core.improvement.checks import check_billing

        runtime = AgentRuntime(db, replay=True)
        # A free check must also skip the credit preflight, or an account with no credits fails its re-check.
        with check_billing():
            # Rolled back: a failing check hands off, which would file a real ticket no customer asked for.
            savepoint = await db.begin_nested()
            try:
                state = await runtime.run(
                    query=gap.question_text,
                    conversation_id=str(conversation.id),
                    user_id=user_id,
                    messages=[],
                    agent_id=agent_id,
                    # Out of volume metrics like the Testing tab, but still billed when it answers.
                    source="dashboard",
                )
            finally:
                await savepoint.rollback()
            # Written now, not deferred: no request commits behind this run, and this write meters it.
            await runtime.persist_now(state)

        answered = (
            state.get("response_type") == "answer"
            and len(state.get("citations") or []) > 0
        )

        gap.verified_at = utc_now()
        gap.verification_passed = answered

        if not answered:
            gap.status = "open"

        gap.verification_note = (
            "The agent answered with a citation after the document was added."
            if answered
            else (
                f"Still failing: the agent responded "
                f"'{state.get('response_type')}' with "
                f"{len(state.get('citations') or [])} citation(s)."
            )
        )
        await db.flush()

        logger.info(
            "Gap %s verification: %s.", gap_id, "passed" if answered else "STILL FAILING",
        )
        return answered
    except Exception:
        logger.exception("Could not verify gap %s.", gap_id)
        return None


async def _transcript(db: AsyncSession, conversation_id: str) -> str:
    rows = (
        await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(TRANSCRIPT_TURNS)
        )
    ).scalars().all()

    return "\n".join(
        f"{m.role}: {m.content}" for m in reversed(rows) if (m.content or "").strip()
    )
