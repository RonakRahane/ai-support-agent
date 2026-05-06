from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.analytics import dashboard_bundle, resolve_scope
from app.core.analytics.scope import TEST_CHATS
from app.db.base import get_db
from app.db.models import Conversation
from app.api.dependencies.auth import verify_token, User
from app.api.merchant_costs import without_costs
from app.core.security import rate_limit_http

router = APIRouter(
    prefix="/api/v1/analytics",
    tags=["analytics"],
    dependencies=[Depends(rate_limit_http.limit_by_user("admin"))],
)


@router.get("/summary")
async def get_analytics(
    days: int = Query(default=7, ge=0, le=3650),
    agent_id: str | None = Query(default=None),
    traffic: str = Query(default="customer", pattern="^(customer|all)$"),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    scope = await resolve_scope(
        db, user_id=user.id, agent_id=agent_id, days=days,
        include_tests=traffic == TRAFFIC_ALL,
    )

    bundle = await dashboard_bundle(db, scope)
    totals = bundle["summary"]
    series = bundle["daily"]

    return without_costs({
        "traffic": traffic,
        "total_conversations": totals["conversations"],
        "total_runs": totals["runs"],
        "total_messages": totals["runs"],
        "answer_rate": totals["answer_rate"],
        "escalation_rate": totals["escalation_rate"],
        "escalated_runs": totals["escalated"],
        "verification_rate": totals["verification_rate"],
        "avg_confidence": totals["avg_confidence"],
        "avg_response_time_sec": totals["avg_response_time_sec"],
        "avg_resolution_ms": totals["avg_resolution_ms"],
        "total_tokens": totals["total_tokens"],
        "tool_calls": totals["tool_calls"],
        "daily_usage": [
            {"day": p["date"], "date": p["date"], "messages": p["runs"], **p}
            for p in series
        ],
        "top_queries": bundle["top_queries"],
        "outcome_breakdown": bundle["outcomes"],
        "escalation_reasons": bundle["reasons"],
        "verification": bundle["verification"],
        "per_agent": bundle["per_agent"],
        "period_days": days,
        "agent_id": agent_id,
        "timezone": scope.timezone,
    })


# 'customer' keeps NULL-source rows: over-reporting is safe, hiding is not.
TRAFFIC_CUSTOMER = "customer"
TRAFFIC_INTERNAL = "internal"
TRAFFIC_ALL = "all"
DASHBOARD_SOURCE = "dashboard"


@router.get("/conversations")
async def list_conversations(
    status: str = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=200),
    agent_id: str | None = Query(default=None),
    traffic: str = Query(default=TRAFFIC_ALL, pattern="^(customer|internal|all)$"),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(Conversation)
        .where(Conversation.user_id == user.id)
    )

    if agent_id:
        query = query.where(Conversation.agent_id == agent_id)

    if status != "all":
        query = query.where(Conversation.status == status)

    if traffic == TRAFFIC_CUSTOMER:
        query = query.where(
            or_(Conversation.source.is_(None), Conversation.source != DASHBOARD_SOURCE)
        )
    elif traffic == TRAFFIC_INTERNAL:
        query = query.where(text(TEST_CHATS).bindparams(user_id=user.id))

    query = query.order_by(Conversation.last_activity.desc()).limit(limit)

    result = await db.execute(query)
    conversations = result.scalars().all()
    ids = [conv.id for conv in conversations]

    previews: dict = {}
    counts: dict = {}
    confidences: dict = {}
    if ids:
        rows = (
            await db.execute(
                text(
                    """
                    -- Scoped by `c.user_id` in every subquery, not only by the
                    -- ids passed in. The ids do come from a user-scoped select
                    -- a few lines above, and that is exactly the reasoning that
                    -- stops being true the day someone passes ids from
                    -- somewhere else: a tenant predicate that lives in the
                    -- caller is a tenant predicate one refactor from being
                    -- gone. `test_query_scoping.py` refuses raw SQL over
                    -- tenant-owned tables that does not name the tenant, and it
                    -- refused this.
                    WITH page AS (
                        SELECT c.id
                          FROM conversations c
                         WHERE c.id = ANY(CAST(:ids AS uuid[]))
                           AND c.user_id = :user_id
                    )
                    SELECT
                        page.id,
                        (
                            SELECT m.content FROM messages m
                             JOIN conversations c ON c.id = m.conversation_id
                             WHERE m.conversation_id = page.id
                               AND c.user_id = :user_id
                               AND m.role = 'user'
                             ORDER BY m.created_at LIMIT 1
                        ) AS preview,
                        (
                            SELECT count(*) FROM messages m
                             JOIN conversations c ON c.id = m.conversation_id
                             WHERE m.conversation_id = page.id
                               AND c.user_id = :user_id
                        ) AS message_count,
                        (
                            SELECT m.confidence_score FROM messages m
                             JOIN conversations c ON c.id = m.conversation_id
                             WHERE m.conversation_id = page.id
                               AND c.user_id = :user_id
                               AND m.role = 'assistant'
                             ORDER BY m.created_at DESC LIMIT 1
                        ) AS confidence
                      FROM page
                    """
                ),
                {"ids": [str(i) for i in ids], "user_id": user.id},
            )
        ).all()
        for row in rows:
            previews[row.id] = row.preview
            counts[row.id] = row.message_count or 0
            confidences[row.id] = row.confidence

    response = []
    for conv in conversations:
        first_msg = previews.get(conv.id)
        message_count = counts.get(conv.id, 0)
        confidence = confidences.get(conv.id)

        response.append({
            "id": str(conv.id),
            "status": conv.status or "active",
            "source": conv.source,
            "preview": first_msg[:120] if first_msg else "",
            "summary": conv.summary,
            "message_count": message_count,
            "confidence": confidence,
            "created_at": conv.created_at.isoformat() if conv.created_at else None,
            "last_activity": conv.last_activity.isoformat() if conv.last_activity else None,
        })

    return response
