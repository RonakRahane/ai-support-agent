from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class Query:
    sql: str
    params: dict[str, Any] = field(default_factory=dict)


_BIND = re.compile(r"(?<![:\w]):([A-Za-z_]\w*)")


async def run_query(db: AsyncSession, query: Query) -> list[Mapping]:
    result = await db.execute(text(query.sql), query.params)
    return [dict(row._mapping) for row in result.all()]


def _prefixed(query: Query, prefix: str) -> tuple[str, dict[str, Any]]:
    used = set(_BIND.findall(query.sql))
    sql = _BIND.sub(lambda m: f":{prefix}_{m.group(1)}", query.sql)
    # Prefixed per member because members reuse param names (agent_id, limit) with different values.
    params = {f"{prefix}_{name}": value for name, value in query.params.items() if name in used}
    return sql, params


def bundle_statement(queries: dict[str, Query]) -> Query:
    columns: list[str] = []
    params: dict[str, Any] = {}
    for index, (key, query) in enumerate(queries.items()):
        sql, member_params = _prefixed(query, f"q{index}")
        columns.append(
            f"(SELECT COALESCE(jsonb_agg(t), '[]'::jsonb) FROM (\n{sql}\n) t) AS {key}"
        )
        params.update(member_params)
    return Query("SELECT\n" + ",\n".join(columns), params)


async def run_bundle(db: AsyncSession, queries: dict[str, Query]) -> dict[str, list[Mapping]]:
    statement = bundle_statement(queries)
    row = (await db.execute(text(statement.sql), statement.params)).one()
    out: dict[str, list[Mapping]] = {}
    for key in queries:
        value = row._mapping[key]
        if isinstance(value, str):
            value = json.loads(value)
        out[key] = list(value or [])
    return out
