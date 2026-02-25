from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import false, select, update

from app.db.models import Conversation


async def save_conversation_summary(
    conversation_id: str,
    summary: str,
    db: AsyncSession,
) -> None:
    await db.execute(
        update(Conversation)
        .where(Conversation.id == conversation_id)
        .values(summary=summary)
    )
    await db.flush()


def _visitor_clause(visitor_id: str | None):
    """No visitor id matches nothing: false(), not == None, which SQLAlchemy compiles to IS NULL."""
    if not visitor_id:
        return false()
    return Conversation.visitor_id == visitor_id


async def get_user_history(
    user_id: str,
    agent_id: str,
    limit: int = 10,
    db: AsyncSession = None,
    visitor_id: str | None = None,
) -> list[dict]:
    result = await db.execute(
        select(Conversation)
        .where(
            Conversation.user_id == user_id,
            Conversation.agent_id == agent_id,
            _visitor_clause(visitor_id),
            Conversation.summary.isnot(None),
        )
        .order_by(Conversation.last_activity.desc())
        .limit(limit)
    )

    conversations = result.scalars().all()

    return [
        {
            "conversation_id": str(c.id),
            "summary": c.summary,
            "status": c.status,
            "last_activity": c.last_activity.isoformat() if c.last_activity else None,
        }
        for c in conversations
    ]


async def get_customer_profile(
    user_id: str,
    agent_id: str,
    db: AsyncSession,
    visitor_id: str | None = None,
) -> dict:
    from sqlalchemy import func
    from app.db.models import Escalation

    conv_result = await db.execute(
        select(
            func.count(Conversation.id).label("total"),
            func.min(Conversation.created_at).label("first_contact"),
            func.max(Conversation.last_activity).label("last_contact"),
        ).where(
            Conversation.user_id == user_id, Conversation.agent_id == agent_id,
            _visitor_clause(visitor_id),
        )
    )
    conv_stats = conv_result.one_or_none()

    total_conversations = conv_stats.total if conv_stats else 0

    status_result = await db.execute(
        select(
            Conversation.status,
            func.count(Conversation.id).label("count"),
        )
        .where(
            Conversation.user_id == user_id, Conversation.agent_id == agent_id,
            _visitor_clause(visitor_id),
        )
        .group_by(Conversation.status)
    )
    # NULL status becomes 'unknown': a None key fails CustomerProfile validation and drops the profile.
    status_breakdown = {
        (row.status or "unknown"): row.count for row in status_result
    }

    esc_result = await db.execute(
        select(func.count(Escalation.id)).where(
            Escalation.conversation_id.in_(
                select(Conversation.id).where(
                    Conversation.user_id == user_id,
                    Conversation.agent_id == agent_id,
                    _visitor_clause(visitor_id),
                )
            )
        )
    )
    escalation_count = esc_result.scalar() or 0

    return {
        "user_id": user_id,
        "contact_count": total_conversations,
        "is_repeat_customer": total_conversations > 1,
        "first_contact": conv_stats.first_contact.isoformat() if conv_stats and conv_stats.first_contact else None,
        "last_contact": conv_stats.last_contact.isoformat() if conv_stats and conv_stats.last_contact else None,
        "escalation_count": escalation_count,
        "status_breakdown": status_breakdown,
    }
