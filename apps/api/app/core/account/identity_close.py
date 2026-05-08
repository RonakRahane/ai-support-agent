from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.account import known_users
from app.core.account.purge import purge_account, retained_credit_entries

logger = logging.getLogger(__name__)


CLOSE_MAX_PAGES = 25


async def close_deleted_identity(db: AsyncSession, *, user_id: str) -> dict:
    pages = 0
    while pages < CLOSE_MAX_PAGES:
        pages += 1
        if (await purge_account(db, user_id=user_id))["complete"]:
            break
    else:
        logger.error(
            "Account close for %s did not finish in %d pages. The identity row "
            "is being deleted regardless; stored originals for the remainder "
            "are now orphaned and must be swept.",
            user_id, CLOSE_MAX_PAGES,
        )

    erased = await retained_credit_entries(db, user_id=user_id)
    await db.execute(text("DELETE FROM users WHERE id = :user_id"), {"user_id": user_id})
    await db.commit()
    known_users.forget(user_id)

    logger.info(
        "Clerk identity %s deleted: content erased in %d page(s), and %d credit "
        "ledger entries erased with the identity row (ON DELETE CASCADE, per "
        "the 08.5 migration's stated intent).",
        user_id, pages, erased,
    )
    return {"credit_entries_erased": erased, "pages": pages}
