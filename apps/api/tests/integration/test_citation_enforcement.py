from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

from app.config import get_settings
from app.core.verification.citation_resolution import resolve_citations

pytestmark = pytest.mark.asyncio


async def _seed_chunk(db, user_id: str, agent_id: str, *, title: str = "Refund Policy") -> str:
    dimension = get_settings().EMBEDDING_DIMENSION
    row = await db.execute(
        text("""
            INSERT INTO documents
                (id, user_id, agent_id, title, content, source_type, chunk_index, embedding)
            VALUES
                (gen_random_uuid(), :u, :a, :t,
                 'Customers may return any item within 30 days of delivery.',
                 'text', 0, cast(:e as vector))
            RETURNING id::text
        """),
        {"u": user_id, "a": agent_id, "t": title,
         "e": "[" + ",".join(["0.1"] * dimension) + "]"},
    )
    return row.scalar_one()


class TestACitationMustResolveToARealChunk:
    async def test_a_real_chunk_owned_by_this_tenant_resolves(self, db, tenant):
        chunk_id = await _seed_chunk(db, tenant["user_id"], tenant["agent_id"])

        verdict = await resolve_citations(
            [{"chunk_id": chunk_id, "title": "Refund Policy"}],
            db=db, user_id=tenant["user_id"], agent_id=tenant["agent_id"],
        )

        assert verdict.passed, f"a genuine citation was rejected: {verdict}"

    async def test_an_invented_chunk_id_is_refused(self, db, tenant):
        await _seed_chunk(db, tenant["user_id"], tenant["agent_id"])

        verdict = await resolve_citations(
            [{"chunk_id": str(uuid.uuid4()), "title": "Refund Policy"}],
            db=db, user_id=tenant["user_id"], agent_id=tenant["agent_id"],
        )

        assert not verdict.passed, (
            "an invented chunk id resolved — the citation requirement can be "
            "satisfied by making one up"
        )

    async def test_a_tool_name_cited_as_a_chunk_is_refused(self, db, tenant):
        verdict = await resolve_citations(
            [{"chunk_id": "search_kb", "title": "Live Data (search_kb)"}],
            db=db, user_id=tenant["user_id"], agent_id=tenant["agent_id"],
        )

        assert not verdict.passed, "a tool name passed as a source"

    async def test_one_bad_citation_fails_the_whole_answer(self, db, tenant):
        real = await _seed_chunk(db, tenant["user_id"], tenant["agent_id"])

        verdict = await resolve_citations(
            [
                {"chunk_id": real, "title": "Refund Policy"},
                {"chunk_id": str(uuid.uuid4()), "title": "Shipping Policy"},
            ],
            db=db, user_id=tenant["user_id"], agent_id=tenant["agent_id"],
        )

        assert not verdict.passed, (
            "an answer mixing a real citation with an invented one was accepted"
        )


class TestACitationMustBelongToThisTenant:
    async def test_another_tenants_chunk_does_not_resolve(self, db, tenant, other_tenant):
        foreign_chunk = await _seed_chunk(
            db, other_tenant["user_id"], other_tenant["agent_id"], title="Competitor Pricing",
        )

        verdict = await resolve_citations(
            [{"chunk_id": foreign_chunk, "title": "Competitor Pricing"}],
            db=db, user_id=tenant["user_id"], agent_id=tenant["agent_id"],
        )

        assert not verdict.passed, (
            "one merchant's answer cited another merchant's document"
        )

    async def test_another_agents_chunk_in_the_same_tenant_does_not_resolve(
        self, db, tenant
    ):
        other_agent = f"agent_sibling_{uuid.uuid4().hex[:8]}"
        await db.execute(
            text("""
                INSERT INTO agents (id, user_id, name, created_at, updated_at)
                VALUES (:i, :u, 'Sibling', now(), now())
            """),
            {"i": other_agent, "u": tenant["user_id"]},
        )
        sibling_chunk = await _seed_chunk(
            db, tenant["user_id"], other_agent, title="Pre-Sales Pricing",
        )

        verdict = await resolve_citations(
            [{"chunk_id": sibling_chunk, "title": "Pre-Sales Pricing"}],
            db=db, user_id=tenant["user_id"], agent_id=tenant["agent_id"],
        )

        assert not verdict.passed, (
            "an agent cited a sibling agent's document — the isolation the spec "
            "requires is not enforced at the citation gate"
        )


class TestTheGateFailsClosed:
    async def test_no_tenant_means_no_resolution(self, db):
        verdict = await resolve_citations(
            [{"chunk_id": str(uuid.uuid4()), "title": "Anything"}],
            db=db, user_id=None, agent_id=None,
        )

        assert not verdict.passed

    async def test_no_database_means_no_resolution(self, tenant):
        verdict = await resolve_citations(
            [{"chunk_id": str(uuid.uuid4()), "title": "Anything"}],
            db=None, user_id=tenant["user_id"], agent_id=tenant["agent_id"],
        )

        assert not verdict.passed
