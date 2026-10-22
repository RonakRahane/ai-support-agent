"""Synthetic tenant for latency runs on a scratch database: a user on a paid plan, one agent and a small help centre.

Chunks carry the fake providers' embeddings, so search and rerank agree with them. Refuses any non-local database.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

import fake_llm  # noqa: E402

USER_ID = "latency-bench-user"
AGENT_ID = "agent_latencybench"
ORIGIN = "https://bench.example"
PUBLIC_KEY = "wk_latency_bench_scratch_database_only"
PLAN = "growth"
BENCH_CREDITS = 1_000_000

HELP_CENTRE: list[tuple[str, str, list[str]]] = [
    ("Returns and refunds", "text", [
        "Our return window is 30 days: returns are accepted within 30 days of delivery. Items must be unused "
        "and in their original packaging. Refunds go back to the original payment method within 5 business days.",
    ]),
    ("Shipping", "text", [
        "Standard shipping costs $5.99 and takes 3 to 5 business days. Express shipping costs $14.99 and "
        "arrives in 1 to 2 business days. Orders over $75 ship free.",
        "We ship internationally to Canada, the United Kingdom and Australia. International orders arrive in "
        "7 to 12 business days.",
    ]),
    ("Payment methods", "text", [
        "We accept these payment methods: Visa, Mastercard, American Express, PayPal and Apple Pay. "
        "Payment is taken when your order ships.",
    ]),
    ("Warranty", "text", [
        "Every product comes with a 2-year warranty against manufacturing defects. Warranty claims need "
        "your order number and a photo of the defect.",
    ]),
    ("Changing an order", "text", [
        "You can change or cancel your order within 1 hour of placing it. After 1 hour the order is packed "
        "and can no longer be changed.",
    ]),
    ("Alpine Down Jacket", "url", [
        "The Alpine Down Jacket costs $249. It is filled with 800-fill goose down and has a waterproof "
        "outer shell. Sizes run from XS to XXL.",
    ]),
    ("Trail Runner Shoe", "url", [
        "The Trail Runner shoe costs $139 and comes in sizes 6 to 13, including half sizes. It has a "
        "Vibram outsole for grip on wet rock.",
    ]),
    ("Summit Backpack", "url", [
        "The Summit Backpack is made of recycled 420D nylon and holds 30 litres. It costs $129.",
    ]),
    ("Contact us", "text", [
        "Our support team is available Monday to Friday, 9am to 6pm Eastern Time, by email at "
        "help@summitgear.example.",
    ]),
    ("Care instructions", "text", [
        "Wash down jackets on a cold gentle cycle and tumble dry low with two clean tennis balls. "
        "Never dry clean down.",
    ]),
]


def _refuse_non_local(database_url: str) -> None:
    host = urlparse(database_url.replace("+asyncpg", "")).hostname
    if host not in ("127.0.0.1", "localhost"):
        raise SystemExit(f"latency_seed only writes to a local scratch database, not {host!r}.")


async def seed() -> dict:
    from sqlalchemy import delete

    from app.config import get_settings
    from app.core.billing.credits import CreditLedger
    from app.core.billing.plans import get_plan
    from app.core.time import utc_now
    from app.db.base import dispose_engine, get_session_factory
    from app.db.models import Agent, AgentMemory, BillingSubscription, Document, KnowledgeSource, User

    _refuse_non_local(get_settings().DATABASE_URL)
    dimension = get_settings().EMBEDDING_DIMENSION
    async with get_session_factory()() as db:
        await db.execute(delete(User).where(User.id == USER_ID))
        db.add(User(id=USER_ID, email=f"{USER_ID}@example.test", email_verified=True, role="admin"))
        await db.flush()
        agent = Agent(
            id=AGENT_ID, user_id=USER_ID, name="Latency Bench", model=get_settings().LLM_MODEL,
            config={"allowed_origins": [ORIGIN]}, public_key=PUBLIC_KEY,
        )
        db.add(agent)
        now = utc_now()
        db.add(BillingSubscription(
            user_id=USER_ID, plan_slug=PLAN, status="active",
            current_period_start=now - timedelta(days=1), current_period_end=now + timedelta(days=29),
        ))
        db.add(AgentMemory(
            user_id=USER_ID, agent_id=AGENT_ID, section="preference", title="Tone",
            summary="Keep answers short and friendly.", details_md="", status="active",
            confidence=0.9, source_thread_id="seed", source_run_id="seed", token_estimate=12,
            activated_at=now, activated_by=USER_ID,
        ))
        await db.flush()
        chunks = 0
        for title, source_type, texts in HELP_CENTRE:
            url = f"{ORIGIN}/products/{title.lower().replace(' ', '-')}" if source_type == "url" else None
            source = KnowledgeSource(
                user_id=USER_ID, agent_id=AGENT_ID, title=title, source_type=source_type,
                original_uri=url, status="READY", chunk_count=len(texts), indexed_at=now,
            )
            db.add(source)
            await db.flush()
            for index, text in enumerate(texts):
                db.add(Document(
                    user_id=USER_ID, agent_id=AGENT_ID, title=title, content=text, source_type=source_type,
                    source_url=url, chunk_index=index, parent_doc_id=source.id,
                    embedding=fake_llm.embed(text, dimension), metadata_={"url": url} if url else {},
                ))
                chunks += 1
        await db.flush()
        ledger = CreditLedger(db)
        await ledger.ensure_period_allocation(USER_ID, await get_plan(db, PLAN))
        # Enough for long bench sessions: an account that runs dry answers every turn with a refusal.
        await ledger.post(
            USER_ID, entry_type="adjustment", amount=BENCH_CREDITS, reason="Latency bench credits",
            idempotency_key=f"latency-bench:{now.isoformat()}",
        )
        await db.commit()
    await dispose_engine()
    return {"user_id": USER_ID, "agent_id": AGENT_ID, "public_key": PUBLIC_KEY, "origin": ORIGIN, "chunks": chunks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(asyncio.run(seed()))
