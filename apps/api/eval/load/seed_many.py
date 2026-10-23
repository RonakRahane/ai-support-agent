from __future__ import annotations

import asyncio
import json
import random
import sys
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "fakes"))
sys.path.insert(0, str(HERE / "api"))

import fake_llm  # noqa: E402
from latency_seed import HELP_CENTRE, _refuse_non_local  # noqa: E402

TENANTS = 200
FILLER = 50
ORIGIN = "https://shop.example"
CREDITS = 5_000_000
ADJECTIVES = ["Merino", "Canvas", "Linen", "Waxed", "Ripstop", "Fleece", "Cedar", "Harbor", "Granite", "Juniper"]
NOUNS = ["Tote", "Overshirt", "Beanie", "Duffel", "Parka", "Mug", "Blanket", "Lantern", "Bottle", "Wallet"]


def filler(rng: random.Random) -> tuple[str, str]:
    name = f"{rng.choice(ADJECTIVES)} {rng.choice(NOUNS)} {rng.randint(1, 99)}"
    text = (f"The {name} costs ${rng.randint(19, 399)}. It is made from {rng.choice(['organic cotton', 'recycled nylon', 'wool', 'leather', 'steel'])} "
            f"and ships in {rng.randint(1, 5)} business days. Colours: {rng.choice(['black', 'olive', 'sand', 'navy'])} and "
            f"{rng.choice(['grey', 'rust', 'cream', 'forest'])}.")
    return name, text


async def seed() -> None:
    from sqlalchemy import text as sql

    from app.config import get_settings
    from app.core.billing.credits import CreditLedger
    from app.core.billing.plans import get_plan
    from app.core.time import utc_now
    from app.db.base import dispose_engine, get_session_factory
    from app.db.models import Agent, BillingSubscription, Document, KnowledgeSource, User

    _refuse_non_local(get_settings().DATABASE_URL)
    dimension = get_settings().EMBEDDING_DIMENSION
    rng = random.Random(7)
    keys = []
    now = utc_now()
    factory = get_session_factory()
    async with factory() as db:
        await db.execute(sql("TRUNCATE users CASCADE"))
        await db.commit()
    pro = None
    for i in range(TENANTS):
        user_id, agent_id, key = f"lt-user-{i:04d}", f"agent_lt{i:04d}", f"wk_lt_{i:04d}_load_test_only"
        async with factory() as db:
            pro = pro or await get_plan(db, "pro")
            db.add(User(id=user_id, email=f"{user_id}@example.test", email_verified=True, role="admin"))
            await db.flush()
            db.add(Agent(id=agent_id, user_id=user_id, name=f"Shop {i}", model=get_settings().LLM_MODEL,
                         config={"allowed_origins": [ORIGIN]}, public_key=key))
            db.add(BillingSubscription(user_id=user_id, plan_slug="pro", status="active",
                                       current_period_start=now - timedelta(days=1),
                                       current_period_end=now + timedelta(days=29)))
            await db.flush()
            pages = [(t, st, texts) for t, st, texts in HELP_CENTRE]
            pages += [(name, "url", [body]) for name, body in (filler(rng) for _ in range(FILLER))]
            for title, source_type, texts in pages:
                source = KnowledgeSource(user_id=user_id, agent_id=agent_id, title=title, source_type=source_type,
                                         status="READY", chunk_count=len(texts), indexed_at=now)
                db.add(source)
                await db.flush()
                for index, body in enumerate(texts):
                    db.add(Document(user_id=user_id, agent_id=agent_id, title=title, content=body,
                                    source_type=source_type, chunk_index=index, parent_doc_id=source.id,
                                    embedding=fake_llm.embed(body, dimension), metadata_={}))
            ledger = CreditLedger(db)
            await ledger.ensure_period_allocation(user_id, pro)
            await ledger.post(user_id, entry_type="adjustment", amount=CREDITS, reason="Load test credits",
                              idempotency_key=f"lt:{user_id}")
            await db.commit()
        keys.append({"key": key, "agent_id": agent_id})
    await dispose_engine()
    (HERE / "keys.json").write_text(json.dumps({"origin": ORIGIN, "agents": keys}))
    print(f"seeded {TENANTS} shops, {len(HELP_CENTRE) + FILLER} sources each")


if __name__ == "__main__":
    asyncio.run(seed())
