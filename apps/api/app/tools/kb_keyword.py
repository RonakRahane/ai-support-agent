from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from app.rag.search_arms import sparse_search
from app.tools.base import BaseTool, ToolContext, ToolResult, chunk_sources, evidence_text, page_url

logger = logging.getLogger(__name__)


class KeywordSearchInput(BaseModel):
    """Input for keyword-only KB search."""
    query: str = Field(
        ...,
        min_length=2,
        max_length=500,
        description=(
            "Exact keyword or identifier to search for. "
            "Use this for order numbers, SKUs, error codes, or product names."
        ),
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Maximum number of results to return.",
    )


class SearchKBKeywordTool(BaseTool):
    @property
    def name(self) -> str:
        return "search_kb_keyword"

    @property
    def description(self) -> str:
        return (
            "Search the knowledge base using exact keyword matching. "
            "Use this when searching for specific order numbers, SKUs, error codes, "
            "or product names that vector search might miss."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return KeywordSearchInput

    @property
    def timeout_seconds(self) -> int:
        return 5

    @property
    def requires_db(self) -> bool:
        return True

    async def execute(
        self,
        tool_input: BaseModel,
        context: ToolContext,
    ) -> ToolResult:
        inp: KeywordSearchInput = tool_input

        results = await sparse_search(
            db=context.db,
            query=inp.query,
            user_id=context.user_id,
            agent_id=context.agent_id,
            top_k=inp.top_k,
        )

        if not results:
            return ToolResult(
                success=True,
                data={
                    "chunks": [],
                    "message": f"No keyword matches found for '{inp.query}'.",
                },
            )

        chunks = [
            {
                "chunk_id": str(r.get("id", "")),
                "title": r.get("title", "Untitled"),
                "text": evidence_text(r.get("content", ""), context),
                "score": round(float(r.get("rank", 0.0)), 3),
                "source_type": r.get("source_type", "text"),
                "url": page_url(r),
            }
            for r in results
        ]

        logger.info(
            "search_kb_keyword: %d results for '%s'",
            len(chunks), inp.query,
        )

        return ToolResult(
            success=True,
            data={"chunks": chunks, "chunk_sources": chunk_sources(results)},
        )
