import logging
import time
from typing import NamedTuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.rag.embeddings import embed_queries_batch
from app.rag.query_expander import cached_expand_query
from app.core.observability.rag_stages import (
    STAGE_HYBRID_SEARCH,
    STAGE_RELEVANCE_GATE,
    STAGE_RERANK,
    record as record_stage,
)
from app.rag.reranker import RerankUnavailable, rerank_documents
from app.rag.search_arms import _validated_source_type, hybrid_arms
from app.rag.fusion import _fuse_candidates

logger = logging.getLogger(__name__)


async def _search_variants(
    db: AsyncSession,
    variants: list[str],
    user_id: str,
    agent_id: str,
    source_type: str | None,
    settings,
    dense_lists: list[list[str]],
    sparse_lists: list[list[str]],
    docs: dict[str, dict],
) -> None:
    """Embeds and searches each variant in turn: an AsyncSession cannot serve overlapping operations."""
    if not variants:
        return

    t_embed = time.time()
    embeddings = await embed_queries_batch(variants)
    logger.debug(
        "Embeddings: %.2fs (batch of %d)", time.time() - t_embed, len(variants)
    )

    for i, variant in enumerate(variants):
        try:
            dense_rows, sparse_rows = await hybrid_arms(
                db, variant, embeddings[i], user_id, agent_id,
                dense_top_k=settings.RAG_DENSE_TOP_K,
                sparse_top_k=settings.RAG_SPARSE_TOP_K,
                source_type=source_type,
            )
        except Exception:
            logger.warning(
                "Retrieval sub-query failed for variant %d.", i, exc_info=True
            )
            dense_rows, sparse_rows = [], []
        for kind, results in (("dense", dense_rows), ("sparse", sparse_rows)):
            ids = [r["id"] for r in results]
            (dense_lists if kind == "dense" else sparse_lists).append(ids)
            for doc in results:
                docs.setdefault(doc["id"], doc)


def _record_rerank_outage(
    telemetry, *, searched: int, docs: int, candidates: int, t_search: float,
    calls: int, source_type: str | None,
) -> None:
    record_stage(
        telemetry, STAGE_HYBRID_SEARCH,
        variants=searched, unique_docs=docs, candidates=candidates,
        latency_ms=int((time.time() - t_search) * 1000),
        expansion="rerank_unavailable", source_type=source_type,
    )
    record_stage(
        telemetry, STAGE_RERANK,
        candidates_in=candidates, returned=0, graded=0,
        degraded=True, outage=True, calls=calls,
    )


class _GateResult(NamedTuple):
    passed: list[dict]
    graded: list[dict]
    returned: int
    degraded: bool
    latency_ms: int
    supporting: list[dict] = []


async def _rerank_and_gate(
    query: str,
    candidates: list[dict],
    top_k: int,
    agent_id: str,
    settings,
) -> _GateResult:
    t_rerank = time.time()
    reranked = await rerank_documents(
        query=query,
        documents=candidates,
        top_n=max(top_k, settings.RAG_RERANK_TOP_N),
        agent_id=agent_id,
    )
    elapsed_ms = int((time.time() - t_rerank) * 1000)
    logger.debug(
        "Rerank: %.2fs (%d candidates -> %d results)",
        elapsed_ms / 1000, len(candidates), len(reranked),
    )

    # Gate on the reranker score only, never similarity (different scales); no rerank_score means ungraded, so excluded.
    graded = [doc for doc in reranked if "rerank_score" in doc]
    if len(graded) != len(reranked):
        logger.warning(
            "Relevance gate: %d of %d candidates had no rerank score and were "
            "excluded (reranker degraded).",
            len(reranked) - len(graded), len(reranked),
        )

    passed = [
        doc for doc in graded if doc["rerank_score"] >= settings.RAG_RERANK_THRESHOLD
    ]
    supporting = sorted(
        (doc for doc in graded
         if settings.RAG_RERANK_SUPPORT_FLOOR <= doc["rerank_score"] < settings.RAG_RERANK_THRESHOLD),
        key=lambda doc: doc["rerank_score"], reverse=True,
    )
    return _GateResult(
        passed=passed,
        graded=graded,
        returned=len(reranked),
        degraded=len(graded) != len(reranked),
        latency_ms=elapsed_ms,
        supporting=supporting,
    )


async def hybrid_search(
    db: AsyncSession,
    query: str,
    user_id: str,
    agent_id: str,
    top_k: int = 8,
    telemetry: dict | None = None,
    customer_query: str = "",
    source_type: str | None = None,
) -> list[dict]:
    """Hybrid retrieval scoped to exactly one agent; two agents in an account must share nothing."""
    t_start = time.time()
    settings = get_settings()

    source_type = _validated_source_type(source_type)

    mode = settings.RAG_QUERY_EXPANSION_MODE
    max_variants = settings.RAG_MAX_QUERY_VARIANTS

    dense_lists: list[list[str]] = []
    sparse_lists: list[list[str]] = []
    docs: dict[str, dict] = {}
    searched: list[str] = []

    t_search = time.time()
    expansion_cached = False

    if mode == "always":
        try:
            first_variants, expansion_cached = await _expand(query, max_variants)
            expansion = "unconditional"
        except Exception:
            logger.warning("Query expansion failed; searching unexpanded.", exc_info=True)
            first_variants, expansion = [query], "degraded"
    else:
        first_variants = [query]
        expansion = "disabled" if mode == "never" else "none"

    searched.extend(first_variants)
    await _search_variants(
        db, first_variants, user_id, agent_id, source_type, settings,
        dense_lists, sparse_lists, docs,
    )
    candidates = _fuse_candidates(dense_lists, sparse_lists, docs, settings)

    passes = 1
    rerank_calls = 0
    rerank_ms = 0
    returned = 0
    degraded = False
    graded: list[dict] = []
    filtered: list[dict] = []
    supporting: list[dict] = []

    if candidates:
        try:
            gate = await _rerank_and_gate(query, candidates, top_k, agent_id, settings)
        except RerankUnavailable:
            _record_rerank_outage(
                telemetry, searched=len(searched), docs=len(docs), candidates=len(candidates),
                t_search=t_search, calls=rerank_calls + 1, source_type=source_type,
            )
            raise
        filtered, graded, returned = gate.passed, gate.graded, gate.returned
        supporting = gate.supporting
        degraded = degraded or gate.degraded
        rerank_calls += 1
        rerank_ms += gate.latency_ms

    retry = (
        mode == "conditional"
        and not filtered
        and (not candidates or settings.RAG_RETRY_BELOW_GATE)
    )
    if mode == "conditional" and not filtered and not retry:
        expansion = "below_gate_no_retry"
    if retry:
        retry_reason = "empty_first_pass" if not candidates else "below_gate"
        try:
            variants, expansion_cached = await _expand(query, max_variants)
        except Exception:
            logger.warning("Query expansion failed; keeping the first pass.", exc_info=True)
            variants = []

        new_variants = [v for v in variants if v not in searched]

        if new_variants:
            expansion = retry_reason
            passes = 2
            searched.extend(new_variants)
            await _search_variants(
                db, new_variants, user_id, agent_id, source_type, settings,
                dense_lists, sparse_lists, docs,
            )
            candidates = _fuse_candidates(dense_lists, sparse_lists, docs, settings)

            if candidates:
                try:
                    gate = await _rerank_and_gate(
                        query, candidates, top_k, agent_id, settings
                    )
                except RerankUnavailable:
                    _record_rerank_outage(
                        telemetry, searched=len(searched), docs=len(docs),
                        candidates=len(candidates), t_search=t_search,
                        calls=rerank_calls + 1, source_type=source_type,
                    )
                    raise
                filtered, graded, returned = gate.passed, gate.graded, gate.returned
                supporting = gate.supporting
                degraded = degraded or gate.degraded
                rerank_calls += 1
                rerank_ms += gate.latency_ms
        else:
            expansion = "no_new_variants"

    record_stage(
        telemetry, STAGE_HYBRID_SEARCH,
        variants=len(searched),
        unique_docs=len(docs),
        candidates=len(candidates),
        latency_ms=int((time.time() - t_search) * 1000),
        passes=passes,
        expansion=expansion,
        expansion_cached=expansion_cached,
        source_type=source_type,
    )

    if not candidates:
        return []

    record_stage(
        telemetry, STAGE_RERANK,
        candidates_in=len(candidates),
        returned=returned,
        graded=len(graded),
        degraded=degraded,
        calls=rerank_calls,
        latency_ms=rerank_ms,
    )
    record_stage(
        telemetry, STAGE_RELEVANCE_GATE,
        threshold=settings.RAG_RERANK_THRESHOLD,
        candidates_in=len(graded),
        passed=len(filtered),
        top_score=round(max((d["rerank_score"] for d in graded), default=0.0), 3),
    )

    if not filtered and settings.RAG_CATEGORY_PROBE_ENABLED:
        from app.rag.negative_queries import probe_for_absent_category

        filtered = await probe_for_absent_category(
            # Detection reads the customer's own words: a paraphrase loses the "do you have" framing it matches.
            query=customer_query or query,
            candidates=candidates,
            top_k=top_k,
            agent_id=agent_id,
            telemetry=telemetry,
        )

    if not filtered and supporting:
        # Marked, not mixed in: the model is told these are a weaker match, and the gap detector still sees no hit.
        filtered = [{**doc, "low_relevance": True} for doc in supporting[:min(top_k, settings.RAG_SUPPORT_TOP_K)]]
        gate_record = (telemetry or {}).get(STAGE_RELEVANCE_GATE)
        if isinstance(gate_record, dict):
            gate_record["supporting"] = len(filtered)

    total_time = time.time() - t_start
    weak = sum(1 for doc in filtered if doc.get("low_relevance"))
    logger.info(
        "Retrieval pipeline: %.2fs total (%d pass(es), expansion=%s, %d unique "
        "docs, %d passed rerank threshold %.2f, %d supporting below it, source_type=%s)",
        total_time, passes, expansion, len(docs), len(filtered) - weak,
        settings.RAG_RERANK_THRESHOLD, weak, source_type or "any",
    )
    return filtered[:top_k]


async def _expand(query: str, max_variants: int) -> tuple[list[str], bool]:
    variants, from_cache = await cached_expand_query(query)
    return variants[:max_variants], from_cache
