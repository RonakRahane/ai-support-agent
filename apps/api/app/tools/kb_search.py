from __future__ import annotations

import logging

from pydantic import BaseModel, Field, field_validator

from app.config import get_settings
from app.db.tables.knowledge import SOURCE_TYPES
from app.llm.completion import async_chat_completion
from app.rag.compression import compress_chunks
from app.core.observability.rag_stages import (
    STAGE_COMPRESSION,
    STAGE_CONFLICT,
    new_record,
    record as record_stage,
    record_skip,
)
from app.rag.conflict import detect_conflict
from app.core.resilience.circuit_breaker import ProviderUnavailableError
from app.rag.retriever import hybrid_search
from app.tools.base import BaseTool, ToolContext, ToolResult, chunk_sources, evidence_text, page_url

logger = logging.getLogger(__name__)


class KBSearchInput(BaseModel):
    """Input schema for search_kb. The LLM fills this in."""
    query: str = Field(
        ...,
        min_length=2,
        max_length=500,
        description="The search query to find relevant knowledge base documents.",
    )
    top_k: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Number of top results to return. Default 3 is usually sufficient.",
    )
    source_type: str | None = Field(
        default=None,
        description=(
            "Optional. Restrict the search to one kind of source: "
            + ", ".join(SOURCE_TYPES)
            + ". Use it only when you know which kind holds the answer (for "
            "example a written policy rather than a crawled product page). "
            "Omit it when unsure — a wrong filter hides the answer entirely."
        ),
    )

    @field_validator("source_type")
    @classmethod
    def _known_source_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalised = value.strip().lower()
        if normalised not in SOURCE_TYPES:
            raise ValueError(
                "must be one of " + ", ".join(SOURCE_TYPES) + f" (got '{value}')"
            )
        return normalised


class RetrievedChunk(BaseModel):
    chunk_id: str
    title: str
    text: str
    score: float
    source_type: str
    url: str | None = None


LOW_RELEVANCE_NOTE = (
    "None of these passages cleared the usual relevance bar. Use one only if it plainly answers the "
    "question; otherwise search again with the key words, or say the documentation does not cover it."
)

RETRIEVAL_UNAVAILABLE = (
    "Knowledge search is unavailable right now: the search provider refused the "
    "request. search_kb_keyword still works — search the knowledge base by "
    "keywords with it, and escalate if it finds nothing."
)


class KBSearchOutput(BaseModel):
    chunks: list[RetrievedChunk] = Field(default_factory=list)
    # True only when severity clears RAG_CONFLICT_THRESHOLD (escalate); the verification gate reads this exact key.
    has_conflict: bool = False
    conflict_explanation: str | None = None
    conflicting_sources: list[dict] = Field(default_factory=list)
    conflict_severity: float = 0.0
    below_threshold: bool = False
    # Every chunk graded below the relevance gate but above its floor: a weak match the model is warned about.
    low_relevance: bool = False
    relevance_note: str | None = None
    retrieval_unavailable: bool = False
    query_used: str = ""
    rag_stages: dict = Field(default_factory=dict)
    chunk_sources: dict[str, str | None] = Field(default_factory=dict)


class SearchKBTool(BaseTool):
    @property
    def name(self) -> str:
        return "search_kb"

    @property
    def description(self) -> str:
        return (
            "Search the knowledge base for documents relevant to the customer's question. "
            "Returns ranked chunks with relevance scores. Use this BEFORE answering any "
            "factual question about policies, products, pricing, or procedures."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return KBSearchInput

    @property
    def timeout_seconds(self) -> int:
        return 12

    @property
    def requires_db(self) -> bool:
        return True

    async def execute(
        self,
        tool_input: BaseModel,
        context: ToolContext,
    ) -> ToolResult:
        inp: KBSearchInput = tool_input
        settings = get_settings()

        stages = new_record()
        try:
            chunks = await hybrid_search(
                db=context.db,
                query=inp.query,
                user_id=context.user_id,
                agent_id=context.agent_id,
                top_k=inp.top_k,
                telemetry=stages,
                customer_query=context.customer_query,
                source_type=inp.source_type,
            )
        except ProviderUnavailableError as exc:
            # Keyword search skips this provider, so point the model there; the stage record marks an outage, not a gap.
            logger.info("search_kb: retrieval unavailable (%s) for query '%s'", exc, inp.query)
            return ToolResult(
                success=False,
                error=RETRIEVAL_UNAVAILABLE,
                data=KBSearchOutput(
                    retrieval_unavailable=True,
                    query_used=inp.query,
                    rag_stages=stages,
                ).model_dump(),
            )

        if not chunks:
            logger.info(
                "search_kb: no chunks above threshold for query '%s' (source_type=%s)",
                inp.query, inp.source_type or "any",
            )
            return ToolResult(
                success=True,
                data=KBSearchOutput(
                    below_threshold=True,
                    query_used=inp.query,
                    rag_stages=stages,
                ).model_dump(),
            )

        if not settings.RAG_COMPRESSION_ENABLED:
            record_skip(stages, STAGE_COMPRESSION, "disabled")
        else:
            before = len(chunks)
            chunks = await compress_chunks(
                query=inp.query,
                chunks=chunks,
                llm_fn=async_chat_completion,
                max_concurrent=3,
            )
            record_stage(
                stages, STAGE_COMPRESSION,
                chunks_in=before, chunks_out=len(chunks),
            )

            if not chunks:
                logger.info("search_kb: all chunks dropped after compression for '%s'", inp.query)
                return ToolResult(
                    success=True,
                    data=KBSearchOutput(
                        below_threshold=True,
                        query_used=inp.query,
                    ).model_dump(),
                )

        # The LLM fallback runs only with compression on, which stands in for a model able to handle extra LLM calls.
        conflict_result = await detect_conflict(
            chunks=chunks,
            llm_fn=async_chat_completion if settings.RAG_COMPRESSION_ENABLED else None,
        )

        escalate_on_conflict = (
            conflict_result.has_conflict
            and conflict_result.severity >= settings.RAG_CONFLICT_THRESHOLD
        )
        if conflict_result.has_conflict and not escalate_on_conflict:
            logger.info(
                "search_kb: conflict severity %.2f below threshold %.2f — not escalating: %s",
                conflict_result.severity,
                settings.RAG_CONFLICT_THRESHOLD,
                conflict_result.explanation,
            )

        conflicting_sources = _sources_for_chunks(chunks, conflict_result.conflicting_chunk_ids)

        record_stage(
            stages, STAGE_CONFLICT,
            detected=conflict_result.has_conflict,
            severity=round(conflict_result.severity, 3),
            escalated=escalate_on_conflict,
            threshold=settings.RAG_CONFLICT_THRESHOLD,
            sources=conflicting_sources,
        )

        structured_chunks = [
            RetrievedChunk(
                chunk_id=str(c.get("id", "")),
                title=c.get("title", "Untitled"),
                text=evidence_text(c.get("content", ""), context),
                score=round(c.get("rerank_score", c.get("similarity", 0.0)), 3),
                source_type=c.get("source_type", "text"),
                url=page_url(c),
            )
            for c in chunks
        ]

        low_relevance = all(c.get("low_relevance") for c in chunks)
        output = KBSearchOutput(
            chunks=structured_chunks,
            low_relevance=low_relevance,
            relevance_note=LOW_RELEVANCE_NOTE if low_relevance else None,
            has_conflict=escalate_on_conflict,
            conflict_explanation=conflict_result.explanation,
            conflict_severity=conflict_result.severity,
            conflicting_sources=conflicting_sources,
            query_used=inp.query,
            rag_stages=stages,
            chunk_sources=chunk_sources(chunks),
        )

        logger.info(
            "search_kb: returned %d chunks for '%s' (conflict=%s severity=%.2f)",
            len(structured_chunks), inp.query, escalate_on_conflict,
            conflict_result.severity,
        )

        return ToolResult(
            success=True,
            data=output.model_dump(),
        )


def _sources_for_chunks(chunks: list[dict], chunk_ids: list[str]) -> list[dict]:
    wanted = {str(cid) for cid in chunk_ids if cid}
    if not wanted:
        return []

    seen: set[str] = set()
    sources: list[dict] = []
    for chunk in chunks:
        if str(chunk.get("id", "")) not in wanted:
            continue

        metadata = chunk.get("metadata") or {}
        source_id = metadata.get("parent_doc_id") or metadata.get("source_id")
        title = chunk.get("title") or "Untitled"
        identity = str(source_id) if source_id else f"title:{title}"
        if identity in seen:
            continue

        seen.add(identity)
        sources.append({
            "source_id": str(source_id) if source_id else None,
            "title": title,
        })

    return sources
