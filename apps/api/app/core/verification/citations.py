from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.tools.base import LIVE_DATA_TOOL_PREFIXES
from app.tools.base import is_live_data_tool as _is_live_data_tool


KIND_CHUNK = "chunk"
KIND_TOOL = "tool"
KIND_CONVERSATION = "conversation"
KIND_OPAQUE = "opaque"

LIVE_DATA_TOOLS: tuple[str, ...] = LIVE_DATA_TOOL_PREFIXES

REJECT_NOT_FOUND = "chunk_not_found"
REJECT_CROSS_TENANT = "cross_tenant_chunk"
REJECT_CROSS_AGENT = "cross_agent_chunk"
REJECT_UNBACKED_TOOL = "tool_call_did_not_happen"
REJECT_UNATTRIBUTABLE = "no_source_of_any_kind"
REJECT_UNVERIFIABLE_MEMORY = "conversation_reference_not_in_transcript"
REJECT_NO_TENANT_SCOPE = "no_tenant_scope"
REJECT_STORE_UNAVAILABLE = "citation_store_unavailable"


@dataclass(frozen=True)
class CitationClaim:
    raw: dict
    kind: str
    identifier: str = ""
    chunk_uuid: uuid.UUID | None = None
    tool_name: str = ""
    call_id: str = ""
    conversation_id: str = ""
    message_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class CitationRejection:
    code: str
    identifier: str
    detail: str


@dataclass
class CitationVerdict:
    passed: bool
    reason: str
    accepted: list[CitationClaim] = field(default_factory=list)
    cited_sources: list[str] = field(default_factory=list)
    rejections: list[CitationRejection] = field(default_factory=list)
    security_events: list[dict] = field(default_factory=list)
    chunks_looked_up: int = 0
    chunks_from_search: int = 0
    queries_run: int = 0
    duration_ms: float = 0.0

    @property
    def cross_tenant_attempts(self) -> int:
        return sum(
            1 for r in self.rejections
            if r.code in (REJECT_CROSS_TENANT, REJECT_CROSS_AGENT)
        )

    def telemetry(self) -> dict[str, Any]:
        return {
            "resolved": len(self.accepted),
            "rejected": len(self.rejections),
            "reject_codes": sorted({r.code for r in self.rejections}),
            "chunks_looked_up": self.chunks_looked_up,
            "chunks_from_search": self.chunks_from_search,
            "queries_run": self.queries_run,
            "cross_tenant_attempts": self.cross_tenant_attempts,
            "duration_ms": round(self.duration_ms, 2),
            "cited_sources": list(self.cited_sources),
        }


_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
_TOOL_SCHEME = "tool:"
_CONVERSATION_SCHEME = "conversation:"


def classify_citation(citation: dict) -> CitationClaim:
    kind_hint = str(citation.get("kind") or citation.get("source_kind") or "").strip().lower()
    chunk_id = str(citation.get("chunk_id") or "").strip()

    # conversation:<N> counts messages from 1, so the ref is N-1; it rides in chunk_id, the only field the schema has.
    if chunk_id.lower().startswith(_CONVERSATION_SCHEME):
        number = chunk_id[len(_CONVERSATION_SCHEME):].strip()
        refs = (str(int(number) - 1),) if number.isdigit() and int(number) >= 1 else (number,)
        return CitationClaim(
            raw=citation,
            kind=KIND_CONVERSATION,
            identifier=chunk_id,
            conversation_id=str(citation.get("conversation_id") or "").strip(),
            message_refs=refs,
        )

    if kind_hint in ("memory", "conversation"):
        refs = citation.get("message_ids") or citation.get("message_refs") or []
        if isinstance(refs, (str, int)):
            refs = [refs]
        return CitationClaim(
            raw=citation,
            kind=KIND_CONVERSATION,
            identifier=chunk_id or "conversation",
            conversation_id=str(citation.get("conversation_id") or "").strip(),
            message_refs=tuple(str(r) for r in refs),
        )

    if kind_hint == "tool" or chunk_id.lower().startswith(_TOOL_SCHEME):
        tool_name = str(citation.get("tool_name") or "").strip()
        if not tool_name and chunk_id.lower().startswith(_TOOL_SCHEME):
            tool_name = chunk_id[len(_TOOL_SCHEME):].strip()
        return CitationClaim(
            raw=citation,
            kind=KIND_TOOL,
            identifier=chunk_id or f"{_TOOL_SCHEME}{tool_name}",
            tool_name=tool_name,
            call_id=str(citation.get("call_id") or "").strip(),
        )

    if _UUID_RE.match(chunk_id):
        return CitationClaim(
            raw=citation,
            kind=KIND_CHUNK,
            identifier=chunk_id,
            chunk_uuid=uuid.UUID(chunk_id),
        )

    return CitationClaim(raw=citation, kind=KIND_OPAQUE, identifier=chunk_id)


def _successful_live_observations(tool_calls: list[dict]) -> dict[str, str]:
    observations: dict[str, str] = {}
    for call in tool_calls or []:
        name = str(call.get("tool_name") or "")
        if not name or not _is_live_data_tool(name):
            continue
        if not call.get("success", True):
            continue
        result = call.get("result")
        if result is None:
            continue
        try:
            text = json.dumps(result, default=str)
        except (TypeError, ValueError):
            text = str(result)
        observations[name] = observations.get(name, "") + " " + text
    return observations


_DIGIT_RUN = re.compile(r"\d{3,}")
_ALNUM = re.compile(r"[^a-z0-9]+")


def _identifier_appears_in(identifier: str, haystack: str) -> bool:
    if not identifier:
        return False

    digits = _DIGIT_RUN.findall(identifier)
    if digits:
        return all(d in haystack for d in digits)

    core = _ALNUM.sub("", identifier.lower())
    if len(core) < 4:
        return False
    return core in _ALNUM.sub("", haystack.lower())


def _resolve_tool_claim(
    claim: CitationClaim,
    observations: dict[str, str],
    recorded_calls: list[dict],
) -> CitationRejection | None:
    name = claim.tool_name
    if not name:
        return CitationRejection(
            REJECT_UNBACKED_TOOL, claim.identifier,
            "citation claims live data but names no tool",
        )
    if not _is_live_data_tool(name):
        return CitationRejection(
            REJECT_UNBACKED_TOOL, claim.identifier,
            f"'{name}' is not a live-data tool; its results have chunk ids to cite",
        )
    if name not in observations:
        return CitationRejection(
            REJECT_UNBACKED_TOOL, claim.identifier,
            f"'{name}' did not run successfully in this turn",
        )
    if claim.call_id and not _call_id_matches(claim.call_id, name, recorded_calls):
        return CitationRejection(
            REJECT_UNBACKED_TOOL, claim.identifier,
            f"call_id '{claim.call_id}' matches no recorded call to '{name}'",
        )
    return None


def _call_id_matches(call_id: str, tool_name: str, recorded_calls: list[dict]) -> bool:
    """Tool records carry no provider call id, so only tool_name#iteration can match; others fail closed."""
    for call in recorded_calls or []:
        if str(call.get("tool_name") or "") != tool_name:
            continue
        if not call.get("success", True):
            continue
        candidates = {
            str(call.get("call_id") or ""),
            f"{tool_name}#{call.get('iteration')}",
            str(call.get("iteration") or ""),
        }
        if call_id in candidates:
            return True
    return False


def _resolve_conversation_claim(
    claim: CitationClaim,
    conversation_id: str | None,
    transcript: list[dict],
) -> CitationRejection | None:
    if conversation_id and claim.conversation_id and claim.conversation_id != conversation_id:
        return CitationRejection(
            REJECT_UNVERIFIABLE_MEMORY, claim.identifier,
            "citation names a different conversation than the one being handled",
        )
    if not transcript:
        return CitationRejection(
            REJECT_UNVERIFIABLE_MEMORY, claim.identifier,
            "no conversation history was loaded for this run",
        )
    if not claim.message_refs:
        return CitationRejection(
            REJECT_UNVERIFIABLE_MEMORY, claim.identifier,
            "citation names no specific message",
        )

    known_ids = {
        str(m.get("id")) for m in transcript
        if isinstance(m, dict) and m.get("id") is not None
    }
    for ref in claim.message_refs:
        if ref in known_ids:
            continue
        index = _as_index(ref)
        if index is not None and 0 <= index < len(transcript):
            continue
        return CitationRejection(
            REJECT_UNVERIFIABLE_MEMORY, claim.identifier,
            f"message '{ref}' is not in the loaded transcript",
        )
    return None


def _as_index(ref: str) -> int | None:
    digits = re.findall(r"\d+", ref)
    if len(digits) != 1:
        return None
    try:
        return int(digits[0])
    except ValueError:
        return None


def _resolve_opaque_claim(
    claim: CitationClaim,
    observations: dict[str, str],
) -> CitationRejection | None:
    """Ids like order_1001 pass only if a successful live-data result from this turn contains them."""
    if not claim.identifier:
        return CitationRejection(
            REJECT_UNATTRIBUTABLE, "", "citation carries no source identifier",
        )
    for tool_name, text in observations.items():
        if _identifier_appears_in(claim.identifier, text):
            return None
    if observations:
        return CitationRejection(
            REJECT_UNATTRIBUTABLE, claim.identifier,
            "not a chunk id, and it appears in no live observation from this turn",
        )
    return CitationRejection(
        REJECT_UNATTRIBUTABLE, claim.identifier,
        "not a chunk id, and no live-data tool ran in this turn",
    )
