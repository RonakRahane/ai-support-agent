import logging
from fastapi import APIRouter, Request, HTTPException, Depends
from svix.webhooks import Webhook, WebhookVerificationError
from sqlalchemy import case
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.core.account.identity_close import close_deleted_identity
from app.core.account.roles import ADMIN, SUPER_ADMIN, role_for_identity
from app.core.billing.events import reconcile_pending
from app.db.base import get_db
from app.db.models import User
from app.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])

settings = get_settings()
CLERK_WEBHOOK_SECRET = settings.CLERK_WEBHOOK_SECRET

@router.post("/clerk")
async def clerk_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    if not CLERK_WEBHOOK_SECRET:
        raise HTTPException(status_code=500, detail="Clerk Webhook Secret is not configured")

    payload = await request.body()
    headers = request.headers

    svix_id = headers.get("svix-id")
    svix_timestamp = headers.get("svix-timestamp")
    svix_signature = headers.get("svix-signature")

    if not svix_id or not svix_timestamp or not svix_signature:
        raise HTTPException(status_code=400, detail="Missing svix headers")

    wh = Webhook(CLERK_WEBHOOK_SECRET)

    try:
        event = wh.verify(payload, {
            "svix-id": svix_id,
            "svix-timestamp": svix_timestamp,
            "svix-signature": svix_signature,
        })
    except WebhookVerificationError:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    event_type = event["type"]
    data = event["data"]

    if event_type in ["user.created", "user.updated"]:
        user_id = data.get("id")
        primary_email, email_verified = _primary_email(data)

        if user_id:
            allowlist = get_settings().platform_admin_allowlist
            role = role_for_identity(
                primary_email,
                verified=email_verified,
                allowlist=allowlist,
            )

            stmt = insert(User).values(
                id=user_id,
                email=primary_email,
                role=role,
                email_verified=bool(email_verified),
            )
            # On conflict only the platform grant changes: granted sets super_admin, else super_admin drops to admin.
            # With no allowlist the role is left alone, so a bad env never demotes anyone.
            update_values: dict = dict(
                email=primary_email,
                email_verified=bool(email_verified),
            )
            if allowlist:
                update_values["role"] = (
                    SUPER_ADMIN if role == SUPER_ADMIN
                    else case((User.role == SUPER_ADMIN, ADMIN), else_=User.role)
                )
            stmt = stmt.on_conflict_do_update(
                index_elements=["id"],
                set_=update_values,
            )
            await db.execute(stmt)
            await db.commit()
            logger.info(
                "Clerk webhook: upserted user %s (platform admin granted: %s, allowlist configured: %s)",
                user_id, role == SUPER_ADMIN, bool(allowlist),
            )

            await _settle_parked_billing(db, user_id)

    elif event_type == "user.deleted":
        user_id = data.get("id")
        if user_id:
            # End the subscription first, while its row still exists, or Polar keeps charging for a deleted workspace.
            await _end_subscription_of_deleted_account(db, user_id)
            outcome = await close_deleted_identity(db, user_id=user_id)
            logger.info("Clerk webhook: closed account %s (%s)", user_id, outcome)

    return {"success": True}


async def _end_subscription_of_deleted_account(db: AsyncSession, user_id: str) -> None:
    """Revokes a deleted account's Polar subscription; never raises, so deletion finishes if Polar is down."""
    from sqlalchemy import select

    from app.core.billing.polar import PolarClient, PolarError
    from app.core.billing.account_plan import ENTITLED_STATUSES
    from app.db.models import BillingSubscription

    rows = (
        await db.execute(
            select(BillingSubscription).where(
                BillingSubscription.user_id == user_id,
                BillingSubscription.polar_subscription_id.isnot(None),
                BillingSubscription.status.in_(ENTITLED_STATUSES),
            )
        )
    ).scalars().all()
    if not rows:
        return
    client = PolarClient()
    for row in rows:
        if not client.configured:
            logger.error(
                "Clerk webhook: account %s was deleted with Polar subscription %s still %s, and "
                "POLAR_API_KEY is unset — end it in the Polar dashboard.",
                user_id, row.polar_subscription_id, row.status,
            )
            continue
        try:
            await client.revoke_subscription(row.polar_subscription_id)
        except PolarError as exc:
            if "404" in str(exc):
                logger.info("Clerk webhook: subscription %s was already gone in Polar.", row.polar_subscription_id)
            else:
                logger.error(
                    "Clerk webhook: could not revoke Polar subscription %s of deleted account %s (%s) — "
                    "end it in the Polar dashboard.", row.polar_subscription_id, user_id, exc,
                )
                continue
        except Exception:  # noqa: BLE001 - transport errors and anything else
            logger.exception(
                "Clerk webhook: could not revoke Polar subscription %s of deleted account %s — "
                "end it in the Polar dashboard.", row.polar_subscription_id, user_id,
            )
            continue
        row.status = "canceled"
        logger.info("Clerk webhook: revoked Polar subscription %s of deleted account %s.",
                    row.polar_subscription_id, user_id)
    await db.flush()


async def _settle_parked_billing(db: AsyncSession, user_id: str) -> None:
    try:
        settled = await reconcile_pending(db, user_id=user_id)
        if settled:
            await db.commit()
            logger.info(
                "Clerk webhook: settled %d parked billing event(s) for %s.",
                len(settled), user_id,
            )
    except Exception:
        await db.rollback()
        logger.exception(
            "Could not settle parked billing events for %s; they stay parked.", user_id
        )


def _primary_email(data: dict) -> tuple[str, bool]:
    addresses = data.get("email_addresses") or []
    if not addresses:
        return "", False

    primary_id = data.get("primary_email_address_id")
    chosen = next((a for a in addresses if a.get("id") == primary_id), None) or addresses[0]

    address = chosen.get("email_address") or ""
    verified = ((chosen.get("verification") or {}).get("status")) == "verified"
    return address, verified
