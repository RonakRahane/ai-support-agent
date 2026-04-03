from __future__ import annotations

import logging
from fractions import Fraction

from sqlalchemy import text

from app.core.billing.credit_entries import (
    ENTRY_ADJUSTMENT,
    ENTRY_TOPUP,
    NothingLeftToWithdraw,
    PostResult,
)

logger = logging.getLogger(__name__)


class LedgerPurchases:
    async def grant_topup(
        self,
        user_id: str,
        credits: int,
        *,
        reference_id: str,
        reason: str = "Credit top-up",
        reference_type: str = "polar_event",
    ) -> PostResult:
        if credits <= 0:
            raise ValueError("A top-up must add credits.")
        return await self.post(
            user_id,
            entry_type=ENTRY_TOPUP,
            amount=credits,
            idempotency_key=f"topup:{reference_id}",
            reason=reason,
            reference_type=reference_type,
            reference_id=reference_id,
        )

    async def withdraw_refunded_purchase(
        self,
        user_id: str,
        *,
        order_id: str,
        reason: str,
        share: Fraction | float = 1,
    ) -> PostResult | None:
        """Takes back the refunded share of that order's grant, floored at the balance; a replay takes nothing."""
        granted = await self.find_by_key(f"topup:{order_id}", user_id=user_id)
        if granted is None:
            logger.info(
                "Refund for order %s: nothing was ever credited for it.", order_id
            )
            return None

        total = int(granted.amount)
        target = total if share >= 1 else int(total * max(Fraction(share), Fraction(0)))
        if target <= 0:
            return None

        await self._lock(user_id)
        given_back = await self._withdrawn_for_order(user_id, order_id)
        due = target - given_back
        if due <= 0:
            logger.info(
                "Refund for order %s (user %s): %d of %d already withdrawn — nothing more due.",
                order_id, user_id, given_back, target,
            )
            return None

        try:
            result = await self.post(
                user_id,
                entry_type=ENTRY_ADJUSTMENT,
                amount=-due,
                idempotency_key=f"refund:{order_id}:{target}",
                reason=reason,
                reference_type="polar_refund",
                reference_id=order_id,
                floor_at_balance=True,
            )
        except NothingLeftToWithdraw:
            logger.warning(
                "Refund for order %s (user %s): %d credits are due back but already "
                "spent, so nothing is withdrawn.",
                order_id, user_id, due,
            )
            return None
        if not result.already_applied:
            logger.info(
                "Refund applied: user=%s order=%s withdrew=%d (target %d of %d granted)",
                user_id, order_id, -result.entry.amount, target, total,
            )
        return result

    async def _withdrawn_for_order(self, user_id: str, order_id: str) -> int:
        row = await self._db.execute(
            text(
                "SELECT COALESCE(-SUM(amount), 0) FROM credit_ledger "
                "WHERE user_id = :user_id AND reference_type = 'polar_refund' "
                "  AND reference_id = :order_id"
            ),
            {"user_id": user_id, "order_id": order_id},
        )
        return int(row.scalar() or 0)
