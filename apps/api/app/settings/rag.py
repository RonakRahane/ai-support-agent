from __future__ import annotations

from pydantic import BaseModel, field_validator

RAG_QUERY_EXPANSION_MODES = ("conditional", "always", "never")

RAG_HNSW_ITERATIVE_SCAN_MODES = ("off", "relaxed_order", "strict_order")


class RagSettings(BaseModel):
    COHERE_API_KEY: str = ""
    COHERE_MODEL: str = "embed-english-v3.0"
    COHERE_RERANK_MODEL: str = "rerank-v3.5"

    COHERE_TIMEOUT_SECONDS: float = 20.0
    EMBEDDING_DIMENSION: int = 1024
    FIRECRAWL_API_KEY: str = ""
    SITE_CRAWL_MAX_PAGES: int = 300

    RAG_QUERY_EXPANSION_MODE: str = "never"
    RAG_RETRY_BELOW_GATE: bool = False

    RAG_MAX_QUERY_VARIANTS: int = 4
    RAG_DENSE_TOP_K: int = 15
    RAG_SPARSE_TOP_K: int = 15
    RAG_RRF_K: int = 60
    RAG_CANDIDATE_POOL: int = 25
    RAG_RERANK_TOP_N: int = 10

    # HNSW ignores tenants; iterative scans stop a small tenant getting few rows or none (retriever.py re-sorts).
    RAG_HNSW_ITERATIVE_SCAN: str = "relaxed_order"
    RAG_HNSW_EF_SEARCH: int = 100
    RAG_HNSW_MAX_SCAN_TUPLES: int = 20_000

    RAG_RERANK_THRESHOLD: float = 0.30
    # If nothing clears the threshold, passages above this floor return marked low-relevance; off-topic text is lower.
    RAG_RERANK_SUPPORT_FLOOR: float = 0.10
    RAG_SUPPORT_TOP_K: int = 3
    RAG_COMPRESSION_ENABLED: bool = False

    RAG_COMPRESSION_TIMEOUT_SECONDS: float = 3.0

    RAG_COMPRESSION_BUDGET_SECONDS: float = 5.0

    RAG_CONFLICT_THRESHOLD: float = 0.70

    RAG_CATEGORY_PROBE_ENABLED: bool = True

    RAG_CATEGORY_PROBE_THRESHOLD: float = 0.12

    @field_validator("RAG_QUERY_EXPANSION_MODE")
    @classmethod
    def _validate_expansion_mode(cls, value: str) -> str:
        normalised = value.strip().lower()
        if normalised not in RAG_QUERY_EXPANSION_MODES:
            raise ValueError(
                f"RAG_QUERY_EXPANSION_MODE must be one of "
                f"{', '.join(RAG_QUERY_EXPANSION_MODES)}; got {value!r}"
            )
        return normalised

    @field_validator("RAG_HNSW_ITERATIVE_SCAN")
    @classmethod
    def _validate_hnsw_iterative_scan(cls, value: str) -> str:
        normalised = value.strip().lower()
        if normalised not in RAG_HNSW_ITERATIVE_SCAN_MODES:
            raise ValueError(
                f"RAG_HNSW_ITERATIVE_SCAN must be one of "
                f"{', '.join(RAG_HNSW_ITERATIVE_SCAN_MODES)}; got {value!r}"
            )
        return normalised

    @field_validator("RAG_HNSW_EF_SEARCH", "RAG_HNSW_MAX_SCAN_TUPLES")
    @classmethod
    def _validate_hnsw_bounds(cls, value: int, info) -> int:
        high = 1000 if info.field_name == "RAG_HNSW_EF_SEARCH" else 2_147_483_647
        if not 1 <= value <= high:
            raise ValueError(f"{info.field_name} must be between 1 and {high}; got {value}")
        return value
