import logging
import uuid

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.account import known_users
from app.core.billing import model_access, pricing
from app.core.billing.limits import plan_slug_for, require_room_for_agent
from app.db.models import Agent
from app.db.models import User as UserModel

logger = logging.getLogger(__name__)


async def _default_model(db: AsyncSession, plan_slug: str | None = None) -> str:
    """The default model when the plan may use it, else the first enabled model it may; None is any plan."""
    try:
        chosen = model_access.first_model_for_plan(await pricing.registered_models(db), plan_slug)
    except Exception:
        logger.exception("Could not read the model registry for a new agent's model.")
        chosen = None
    return chosen or "gpt-4o"


async def _ensure_user_exists(db: AsyncSession, user_id: str) -> None:
    """Bare ON CONFLICT DO NOTHING (users has two unique keys); rowcount says whether this call created it."""
    if known_users.is_known(user_id):
        return

    inserted = await db.execute(
        pg_insert(UserModel)
        .values(id=user_id, email=f"{user_id}@user.internal")
        .on_conflict_do_nothing()
    )
    await db.commit()
    known_users.mark_known(user_id)

    if inserted.rowcount:
        try:
            from app.core.billing.events import reconcile_pending

            settled = await reconcile_pending(db, user_id=user_id)
            if settled:
                logger.info(
                    "Settled %d parked billing event(s) for %s on first agent access.",
                    len(settled), user_id,
                )
        except Exception:  # noqa: BLE001
            logger.exception(
                "Could not settle parked billing events for %s; they remain parked "
                "and will settle on the next trigger.", user_id,
            )


async def ensure_default_agent(db: AsyncSession, user_id: str) -> Agent:
    """Commits itself: a caller's later rollback would leave a conversation pointing at a missing agent."""
    await _ensure_user_exists(db, user_id)
    await require_room_for_agent(db, user_id)

    agent = Agent(
        id=f"agent_{uuid.uuid4().hex[:12]}",
        user_id=user_id,
        name="Support Agent",
        description="Answers customer questions from your knowledge base.",
        model=await _default_model(db, await plan_slug_for(db, user_id)),
        avatar="🤖",
        is_active=True,
        config={},
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)

    logger.info("Created the first agent %s for user %s.", agent.id, user_id)
    return agent
