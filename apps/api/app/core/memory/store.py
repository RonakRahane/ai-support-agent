"""Memory is guidance only, never a citable source; activation always records a named person."""

from __future__ import annotations

import logging

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utc_now
from app.db.base import after_commit
from app.db.models import AgentMemory, AgentMemoryVersion

logger = logging.getLogger(__name__)

SECTIONS = ("vocabulary", "playbook", "correction", "preference", "escalation_cue")

SECTION_PRIORITY = ("correction", "escalation_cue", "preference", "vocabulary", "playbook")

# Memory competes with citable evidence for prompt space, so a larger budget makes answers less verifiable.
MAX_MEMORY_TOKENS = 800

CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    return max(1, len(text or "") // CHARS_PER_TOKEN)


async def _forget_guidance(db: AsyncSession, agent_id: str) -> None:
    from app.core.cache.layer import forget, guidance_key

    key = guidance_key(agent_id)

    # Dropped twice: now, as the after-commit hook never runs without a commit, and after commit,
    # since a read before the commit would re-cache stale guidance.
    await forget(key)
    after_commit(db, lambda: forget(key))


async def active_for_prompt(
    db: AsyncSession, agent_id: str, budget_tokens: int = MAX_MEMORY_TOKENS,
) -> tuple[list[AgentMemory], int]:
    rows = (
        await db.execute(
            select(AgentMemory)
            .where(AgentMemory.agent_id == agent_id, AgentMemory.status == "active")
        )
    ).scalars().all()

    def sort_key(entry: AgentMemory):
        try:
            priority = SECTION_PRIORITY.index(entry.section)
        except ValueError:
            priority = len(SECTION_PRIORITY)
        return (
            priority,
            -(entry.last_used_at.timestamp() if entry.last_used_at else 0),
            -(entry.created_at.timestamp() if entry.created_at else 0),
        )

    ordered = sorted(rows, key=sort_key)

    kept: list[AgentMemory] = []
    spent = 0
    for entry in ordered:
        cost = entry.token_estimate or estimate_tokens(
            f"{entry.title}{entry.summary}{entry.details_md}"
        )
        if spent + cost > budget_tokens:
            continue
        kept.append(entry)
        spent += cost

    dropped = len(ordered) - len(kept)
    if dropped:
        logger.info(
            "Agent %s memory: %d of %d active entries included (%d tokens of %d budget); "
            "%d dropped for budget.",
            agent_id, len(kept), len(ordered), spent, budget_tokens, dropped,
        )
    return kept, dropped


def render_for_prompt(entries: list[AgentMemory]) -> str:
    if not entries:
        return ""

    lines = [
        "## Learned Guidance",
        "",
        "How this store's customers talk and how this merchant wants things handled.",
        "**This section is not a source.** It changes how you search, phrase and "
        "escalate. It can never support a factual claim, and you must not cite it — "
        "every fact still needs a real knowledge-base chunk or live tool result.",
        "",
    ]

    by_section: dict[str, list[AgentMemory]] = {}
    for entry in entries:
        by_section.setdefault(entry.section, []).append(entry)

    for section in SECTION_PRIORITY:
        items = by_section.get(section)
        if not items:
            continue
        lines.append(f"### {section.replace('_', ' ').title()}")
        for entry in items:
            lines.append(f"- **{entry.title}** — {entry.summary}")
            if entry.details_md:
                for detail in entry.details_md.strip().splitlines():
                    if detail.strip():
                        lines.append(f"  {detail.strip()}")
        lines.append("")

    return "\n".join(lines).rstrip()


async def record_inclusion(
    db: AsyncSession, entry_ids: list[str], *, agent_id: str,
) -> None:
    """Counts prompt inclusion, not use: never read used_count as usefulness; agent_id scopes the UPDATE."""
    if not entry_ids:
        return
    if not agent_id:
        raise ValueError("Recording inclusion requires an agent. Refusing an unscoped write.")
    try:
        await db.execute(
            update(AgentMemory)
            .where(AgentMemory.id.in_(entry_ids), AgentMemory.agent_id == agent_id)
            .values(used_count=AgentMemory.used_count + 1, last_used_at=utc_now())
        )
    except Exception:
        logger.exception("Could not record memory inclusion for %d entries.", len(entry_ids))


async def propose(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    section: str,
    title: str,
    summary: str,
    details_md: str,
    source_thread_id: str,
    source_run_id: str,
    confidence: float,
) -> AgentMemory:
    if section not in SECTIONS:
        raise ValueError(f"Unknown memory section {section!r}; expected one of {SECTIONS}.")
    if not source_thread_id or not source_run_id:
        raise ValueError("Memory requires provenance: source_thread_id and source_run_id.")

    entry = AgentMemory(
        user_id=user_id,
        agent_id=agent_id,
        section=section,
        title=title[:200],
        summary=summary,
        details_md=details_md or "",
        status="proposed",
        confidence=max(0.0, min(1.0, confidence)),
        source_thread_id=source_thread_id,
        source_run_id=source_run_id,
        token_estimate=estimate_tokens(f"{title}{summary}{details_md}"),
    )
    db.add(entry)
    await db.flush()
    return entry


async def activate(
    db: AsyncSession, memory_id: str, *, agent_id: str, activated_by: str,
) -> AgentMemory | None:
    """The only path to status active; activated_by is required (a DB CHECK agrees), scoped by agent_id."""
    if not activated_by:
        raise ValueError("Activating a memory entry requires a human in activated_by.")

    entry = (
        await db.execute(
            select(AgentMemory).where(
                AgentMemory.id == memory_id, AgentMemory.agent_id == agent_id
            )
        )
    ).scalar_one_or_none()
    if entry is None:
        return None

    entry.status = "active"
    entry.activated_by = activated_by
    entry.activated_at = utc_now()
    await db.flush()
    logger.info("Memory %s activated for agent %s by %s.", memory_id, agent_id, activated_by)
    await _forget_guidance(db, agent_id)
    return entry


async def archive(
    db: AsyncSession, memory_id: str, *, agent_id: str, archived_by: str, reason: str = "",
) -> AgentMemory | None:
    entry = (
        await db.execute(
            select(AgentMemory).where(
                AgentMemory.id == memory_id, AgentMemory.agent_id == agent_id
            )
        )
    ).scalar_one_or_none()
    if entry is None:
        return None

    entry.status = "archived"
    await _record_version(db, entry, changed_by=archived_by, reason=reason or "archived")
    await db.flush()
    await _forget_guidance(db, agent_id)
    return entry


async def edit_details(
    db: AsyncSession,
    memory_id: str,
    *,
    agent_id: str,
    details_md: str,
    changed_by: str,
    reason: str = "",
) -> AgentMemory | None:
    entry = (
        await db.execute(
            select(AgentMemory).where(
                AgentMemory.id == memory_id, AgentMemory.agent_id == agent_id
            )
        )
    ).scalar_one_or_none()
    if entry is None:
        return None

    await _record_version(db, entry, changed_by=changed_by, reason=reason or "edited")
    entry.details_md = details_md
    entry.token_estimate = estimate_tokens(f"{entry.title}{entry.summary}{details_md}")
    await db.flush()
    await _forget_guidance(db, agent_id)
    return entry


async def _record_version(
    db: AsyncSession, entry: AgentMemory, *, changed_by: str, reason: str,
) -> None:
    existing = (
        await db.execute(
            select(AgentMemoryVersion.version)
            .where(AgentMemoryVersion.memory_id == entry.id)
            .order_by(AgentMemoryVersion.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    db.add(
        AgentMemoryVersion(
            memory_id=entry.id,
            version=(existing or 0) + 1,
            details_md=entry.details_md,
            changed_by=changed_by,
            change_reason=reason,
        )
    )


async def list_for_agent(
    db: AsyncSession, agent_id: str, *, status: str | None = None,
) -> list[AgentMemory]:
    query = select(AgentMemory).where(AgentMemory.agent_id == agent_id)
    if status:
        query = query.where(AgentMemory.status == status)
    rows = (
        await db.execute(query.order_by(AgentMemory.created_at.desc()))
    ).scalars().all()
    return list(rows)
