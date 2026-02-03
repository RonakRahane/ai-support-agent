def reciprocal_rank_fusion(
    ranked_lists: list[list[str]], k: int = 60
) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}

    for ranked_list in ranked_lists:
        for rank, doc_id in enumerate(ranked_list, start=1):
            if doc_id not in scores:
                scores[doc_id] = 0.0
            scores[doc_id] += 1.0 / (k + rank)

    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


def _fuse_candidates(
    dense_lists: list[list[str]],
    sparse_lists: list[list[str]],
    docs: dict[str, dict],
    settings,
) -> list[dict]:
    fused = reciprocal_rank_fusion(dense_lists + sparse_lists, k=settings.RAG_RRF_K)

    candidates = []
    for doc_id, rrf_score in fused[: settings.RAG_CANDIDATE_POOL]:
        if doc_id in docs:
            doc = docs[doc_id]
            doc["rrf_score"] = rrf_score
            candidates.append(doc)
    return candidates
