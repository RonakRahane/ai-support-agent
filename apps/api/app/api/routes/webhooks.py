from fastapi import APIRouter, Request, HTTPException, Depends
from svix.webhooks import Webhook, WebhookVerificationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.dialects.postgresql import insert

from app.db.base import get_db
from app.db.models import User
from app.config import get_settings

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])

settings = get_settings()
CLERK_WEBHOOK_SECRET = settings.CLERK_WEBHOOK_SECRET

@router.post("/clerk")
async def clerk_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    if not CLERK_WEBHOOK_SECRET:
        raise HTTPException(status_code=500, detail="Clerk Webhook Secret is not configured")

    payload = await request.body()
    headers = request.headers

    # Extract Svix headers
    svix_id = headers.get("svix-id")
    svix_timestamp = headers.get("svix-timestamp")
    svix_signature = headers.get("svix-signature")

    if not svix_id or not svix_timestamp or not svix_signature:
        raise HTTPException(status_code=400, detail="Missing svix headers")

    wh = Webhook(CLERK_WEBHOOK_SECRET)
    
    try:
        # Verify webhook cryptographically
        event = wh.verify(payload, {
            "svix-id": svix_id,
            "svix-timestamp": svix_timestamp,
            "svix-signature": svix_signature,
        })
    except WebhookVerificationError:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    event_type = event["type"]
    data = event["data"]
    
    # Process Clerk user events
    if event_type in ["user.created", "user.updated"]:
        user_id = data.get("id")
        email_addresses = data.get("email_addresses", [])
        
        primary_email = ""
        # Find primary email if available
        if email_addresses:
            primary_id = data.get("primary_email_address_id")
            for ea in email_addresses:
                if ea.get("id") == primary_id:
                    primary_email = ea.get("email_address")
                    break
            
            # Fallback if primary id not found but emails exist
            if not primary_email:
                primary_email = email_addresses[0].get("email_address")

        if user_id:
            # Upsert user record
            stmt = insert(User).values(id=user_id, email=primary_email)
            # On conflict, update email
            stmt = stmt.on_conflict_do_update(
                index_elements=["id"],
                set_=dict(email=primary_email)
            )
            await db.execute(stmt)
            await db.flush()
            print(f"✅ Webhook applied: Upserted Clerk user {user_id}")

    elif event_type == "user.deleted":
        user_id = data.get("id")
        if user_id:
            await db.execute(delete(User).where(User.id == user_id))
            await db.flush()
            print(f"🗑️ Webhook applied: Deleted Clerk user {user_id}")
            
    return {"success": True}
