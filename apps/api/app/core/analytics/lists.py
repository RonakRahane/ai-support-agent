from __future__ import annotations

from collections.abc import Mapping

from app.core.analytics.query import Query
from app.core.analytics.scope import _WHERE, MAX_LIST_ROWS, Scope

QUERY_PREVIEW_CHARS = 70


def top_queries_query(scope: Scope, limit: int = 5) -> Query:
    return Query(
        """
                SELECT m.content AS query, count(*) AS count
                FROM messages m
                JOIN conversations c ON c.id = m.conversation_id
                WHERE c.user_id = :user_id
                  AND m.role = 'user'
                  AND (CAST(:agent_id AS text) IS NULL OR c.agent_id = :agent_id)
                  -- Customers only, like every number above this list: 109 of
                  -- 143 "asks" in one window were the merchant's own testing
                  -- (audit 2026-09-13, D1).
                  AND (CAST(:include_tests AS boolean) OR (c.source IS NULL OR c.source != 'dashboard'))
                  AND (CAST(:since AS timestamptz) IS NULL OR m.created_at >= :since)
                  AND m.created_at <= :until
                GROUP BY m.content
                ORDER BY count DESC, m.content
                LIMIT :limit
        """,
        {**scope.params(), "limit": min(limit, MAX_LIST_ROWS)},
    )


def shape_top_queries(rows: list[Mapping]) -> list[dict]:
    return [{"query": r["query"][:QUERY_PREVIEW_CHARS], "count": int(r["count"])} for r in rows]


def escalation_reasons_query(scope: Scope, limit: int = 10) -> Query:
    """Counts the same runs as the escalation rate, grouped by the reason the agent recorded."""
    return Query(
        f"""
                SELECT COALESCE(r.escalation_reason, 'unspecified') AS reason, count(*) AS count
                FROM agent_runs r
                WHERE {_WHERE}
                  AND r.outcome = 'escalated'
                GROUP BY 1
                ORDER BY count DESC, reason
                LIMIT :limit
        """,
        {**scope.params(), "limit": min(limit, MAX_LIST_ROWS)},
    )


def shape_escalation_reasons(rows: list[Mapping]) -> list[dict]:
    return [{"reason": r["reason"], "count": int(r["count"])} for r in rows]
