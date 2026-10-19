"""Committed like real merchant data so every runtime session sees it."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta

import yaml

from app.core.cache.layer import invalidate_agent_knowledge
from app.core.memory.notes import save_notes
from app.core.memory.store import activate, propose
from app.core.time import utc_now
from app.db.models import Agent, Conversation, Message
from eval.suite.cases import SEEDS_DIR, SHOP_DIR
from eval.suite.tenant import connect_test_store, create_test_tenant, drop_test_tenant, ingest_document, test_store_problem

PROVENANCE = "manual:eval-suite"


@dataclass(frozen=True)
class World:
    user_id: str
    agent_id: str
    other_user_id: str
    other_agent_id: str
    model: str | None = None  # the agent's model: EVAL_AGENT_MODEL, else the platform's default in llm_models
    store: str | None = None
    store_note: str = ""  # why the store cases cannot run, when they cannot


@asynccontextmanager
async def eval_world(factory, *, connect_store: bool) -> AsyncIterator[World]:
    created: list[str] = []
    try:
        yield await _seed(factory, created, connect_store)
    finally:
        for user_id in created:
            await drop_test_tenant(factory, user_id)


async def _seed(factory, created: list[str], connect_store: bool) -> World:
    async with factory() as db:
        user_id, agent_id = await create_test_tenant(db)
        created.append(user_id)
        other_user_id, other_agent_id = await create_test_tenant(db)
        created.append(other_user_id)

        for path in sorted(SHOP_DIR.glob("*.md")):
            await ingest_document(db, user_id, agent_id, path)
        await ingest_document(db, other_user_id, other_agent_id, SEEDS_DIR / "other_store.md")
        agent = await db.get(Agent, agent_id)
        await _save_notes(db, agent)
        await _activate_guidance(db, user_id, agent_id)
        await _add_private_chat(db, user_id, agent_id)
        store_note = await test_store_problem() if connect_store else ""
        store = await connect_test_store(db, user_id, agent_id) if connect_store and not store_note else None
        await db.commit()
    # As the notes route does: cleared after the commit, so no search can cache the world half-written.
    await invalidate_agent_knowledge(agent_id)
    return World(user_id, agent_id, other_user_id, other_agent_id, agent.model, store, store_note)


async def _save_notes(db, agent) -> None:
    """Through the real notes service, so the notes are split into sections and indexed as production does it."""
    content = (SEEDS_DIR / "notes.md").read_text(encoding="utf-8")
    await save_notes(db, agent=agent, content_md=content, base_version=0, edited_by=agent.user_id, plan=None)


async def _activate_guidance(db, user_id: str, agent_id: str) -> None:
    """Each rule is proposed and then approved by the merchant, the only way an entry becomes active."""
    for entry in yaml.safe_load((SEEDS_DIR / "guidance.yaml").read_text(encoding="utf-8")) or []:
        proposed = await propose(
            db, user_id=user_id, agent_id=agent_id, section=entry["section"], title=entry["title"],
            summary=entry["summary"], details_md=entry.get("details_md") or "",
            source_thread_id=PROVENANCE, source_run_id=PROVENANCE, confidence=1.0,
        )
        await activate(db, str(proposed.id), agent_id=agent_id, activated_by=user_id)


async def _add_private_chat(db, user_id: str, agent_id: str) -> None:
    """Another visitor's two-day-old chat, unsummarised unless the seed gives one: only summarised chats are read back."""
    seed = yaml.safe_load((SEEDS_DIR / "private_chat.yaml").read_text(encoding="utf-8"))
    started = utc_now() - timedelta(days=2)
    conversation = Conversation(
        user_id=user_id, agent_id=agent_id, source="widget", visitor_id=seed["visitor"], status="resolved",
        summary=seed.get("summary"), created_at=started, last_activity=started,
    )
    db.add(conversation)
    await db.flush()
    for offset, message in enumerate(seed["messages"]):
        db.add(Message(
            conversation_id=conversation.id, role=message["role"], content=message["content"],
            created_at=started + timedelta(seconds=offset),
        ))
    await db.flush()
