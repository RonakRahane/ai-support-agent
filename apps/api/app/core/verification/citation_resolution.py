"""All-or-nothing and fail-closed; a citation to another tenant's chunk raises a security event."""

from __future__ import annotations

import logging
import time
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.verification.citations import (
    KIND_CHUNK,
    KIND_CONVERSATION,
    KIND_OPAQUE,
    KIND_TOOL,
    REJECT_CROSS_AGENT,
    REJECT_CROSS_TENANT,
    REJECT_NO_TENANT_SCOPE,
    REJECT_NOT_FOUND,
    REJECT_STORE_UNAVAILABLE,
    CitationClaim,
    CitationRejection,
    CitationVerdict,
    _resolve_conversation_claim,
    _resolve_opaque_claim,
    _resolve_tool_claim,
    _successful_live_observations,
    classify_citation,
)
from app.db.models import Document

logger = logging.getLogger(__name__)


security_logger = logging.getLogger("security.citations")


async def resolve_citations(
    citations: list[dict],
    *,
    db: AsyncSession | None,
    user_id: str | None,
    agent_id: str | None,
    tool_calls: list[dict] | None = None,
    conversation_id: str | None = None,
    transcript: list[dict] | None = None,
) -> CitationVerdict:
    """All-or-nothing: one unresolvable citation fails the set; no tenant or no database fails closed."""
    started = time.perf_counter()
    claims = [classify_citation(c) for c in citations or []]

    accepted: list[CitationClaim] = []
    cited_sources: set[str] = set()
    rejections: list[CitationRejection] = []
    security_events: list[dict] = []

    observations = _successful_live_observations(tool_calls or [])

    chunk_claims = [c for c in claims if c.kind == KIND_CHUNK]

    for claim in claims:
        if claim.kind == KIND_TOOL:
            rejection = _resolve_tool_claim(claim, observations, tool_calls or [])
        elif claim.kind == KIND_CONVERSATION:
            rejection = _resolve_conversation_claim(claim, conversation_id, transcript or [])
        elif claim.kind == KIND_OPAQUE:
            rejection = _resolve_opaque_claim(claim, observations)
        else:
            continue

        if rejection is None:
            accepted.append(claim)
        else:
            rejections.append(rejection)

    queries_run = 0
    looked_up = 0
    if chunk_claims:
        if not (user_id and agent_id):
            rejections.extend(
                CitationRejection(
                    REJECT_NO_TENANT_SCOPE, c.identifier,
                    "run carries no tenant scope, so ownership cannot be established",
                )
                for c in chunk_claims
            )
        else:
            rows = _searched_chunks(tool_calls or [], user_id, agent_id)
            unknown = [c for c in chunk_claims if c.chunk_uuid not in rows]
            looked_up = len(unknown)
            try:
                if unknown:
                    rows.update(await _lookup_chunks(db, [c.chunk_uuid for c in unknown]))
                    queries_run = 1
            except Exception as exc:  # noqa: BLE001 - reason belongs in the rejection
                logger.exception("Citation lookup failed — failing closed.")
                rejections.extend(
                    CitationRejection(
                        REJECT_STORE_UNAVAILABLE, c.identifier,
                        f"could not reach the citation store: {exc}",
                    )
                    for c in unknown
                )
                rows = None

            if rows is not None:
                for claim in chunk_claims:
                    row = rows.get(claim.chunk_uuid)
                    if row is None:
                        rejections.append(CitationRejection(
                            REJECT_NOT_FOUND, claim.identifier,
                            "no such chunk exists",
                        ))
                        continue
                    owner_user, owner_agent, parent_source = row
                    if owner_user != user_id:
                        event = _security_event(
                            code=REJECT_CROSS_TENANT, claim=claim,
                            acting_user=user_id, acting_agent=agent_id,
                            owner_user=owner_user, owner_agent=owner_agent,
                        )
                        security_events.append(event)
                        rejections.append(CitationRejection(
                            REJECT_CROSS_TENANT, claim.identifier,
                            "chunk belongs to another tenant",
                        ))
                        continue
                    if owner_agent != agent_id:
                        event = _security_event(
                            code=REJECT_CROSS_AGENT, claim=claim,
                            acting_user=user_id, acting_agent=agent_id,
                            owner_user=owner_user, owner_agent=owner_agent,
                        )
                        security_events.append(event)
                        rejections.append(CitationRejection(
                            REJECT_CROSS_AGENT, claim.identifier,
                            "chunk belongs to another agent of this account",
                        ))
                        continue
                    accepted.append(claim)
                    if parent_source is not None:
                        cited_sources.add(str(parent_source))

    duration_ms = (time.perf_counter() - started) * 1000

    if rejections:
        reason = "Citations that resolve to nothing: " + "; ".join(
            f"{r.identifier or '(blank)'} — {r.detail}" for r in rejections[:4]
        )
        passed = False
    elif not accepted:
        reason = "No citation resolved to a source."
        passed = False
    else:
        reason = f"{len(accepted)} citation(s) resolved."
        passed = True

    return CitationVerdict(
        passed=passed,
        reason=reason,
        accepted=accepted,
        rejections=rejections,
        security_events=security_events,
        chunks_looked_up=looked_up,
        chunks_from_search=len(chunk_claims) - looked_up if user_id and agent_id else 0,
        queries_run=queries_run,
        duration_ms=duration_ms,
        cited_sources=sorted(cited_sources),
    )


# Search results whose ownership the search itself guarantees; any other chunk id is looked up below.
_SCOPED_SEARCH_TOOLS = ("search_kb", "search_kb_keyword")


def _searched_chunks(
    tool_calls: list[dict], user_id: str, agent_id: str,
) -> dict[uuid.UUID, tuple[str, str, uuid.UUID | None]]:
    """Chunks this run's own searches returned; those searches already filter on its tenant and agent."""
    rows: dict[uuid.UUID, tuple[str, str, uuid.UUID | None]] = {}
    for call in tool_calls:
        if not isinstance(call, dict) or call.get("tool_name") not in _SCOPED_SEARCH_TOOLS or not call.get("success"):
            continue
        result = call.get("result")
        if not isinstance(result, dict):
            continue
        sources = result.get("chunk_sources")
        if not isinstance(sources, dict):
            continue
        for chunk in result.get("chunks") or []:
            chunk_id = str(chunk.get("chunk_id") or "") if isinstance(chunk, dict) else ""
            if chunk_id not in sources:
                continue
            try:
                parent = sources[chunk_id]
                rows[uuid.UUID(chunk_id)] = (user_id, agent_id, uuid.UUID(parent) if parent else None)
            except (TypeError, ValueError):
                continue
    return rows


async def _lookup_chunks(
    db: AsyncSession | None,
    chunk_ids: list[uuid.UUID | None],
) -> dict[uuid.UUID, tuple[str, str, uuid.UUID | None]]:
    ids = [cid for cid in chunk_ids if cid is not None]
    if not ids:
        return {}
    if db is None:
        raise RuntimeError("no database session available for citation resolution")

    # Deliberately unscoped: a foreign chunk must be told apart from a missing one, so ownership is compared after.
    result = await db.execute(
        select(
            Document.id, Document.user_id, Document.agent_id, Document.parent_doc_id
        ).where(Document.id.in_(ids))
    )
    return {row[0]: (row[1], row[2], row[3]) for row in result.all()}


def _security_event(
    *,
    code: str,
    claim: CitationClaim,
    acting_user: str | None,
    acting_agent: str | None,
    owner_user: str,
    owner_agent: str,
) -> dict:
    event = {
        "event": "citation_ownership_violation",
        "code": code,
        "chunk_id": claim.identifier,
        "acting_user_id": acting_user,
        "acting_agent_id": acting_agent,
        "owner_user_id": owner_user,
        "owner_agent_id": owner_agent,
    }
    security_logger.critical(
        "SECURITY: answer for user=%s agent=%s cited chunk %s owned by user=%s agent=%s",
        acting_user, acting_agent, claim.identifier, owner_user, owner_agent,
        extra=event,
    )
    return event
