from __future__ import annotations

# Only search_kb scores are reranker grades; keyword scores use another scale, so they get no match figure.
RERANKED_SEARCH_TOOL = "search_kb"

# Cleared first so these fields come only from this run's tool results, never from what the model wrote.
_RUN_OWNED_CITATION_FIELDS = ("source_type", "source_title", "url", "rerank_score", "score")


def enrich_citations(citations: list[dict], tool_calls: list[dict]) -> None:
    by_id: dict[str, dict] = {}
    rerank: dict[str, float] = {}
    for record in tool_calls:
        if not isinstance(record, dict):
            continue
        result = record.get("result")
        chunks = result.get("chunks") if isinstance(result, dict) else None
        reranked = record.get("tool_name") == RERANKED_SEARCH_TOOL
        for chunk in chunks or []:
            if not (isinstance(chunk, dict) and chunk.get("chunk_id")):
                continue
            chunk_id = str(chunk["chunk_id"])
            by_id.setdefault(chunk_id, chunk)
            score = chunk.get("score")
            if reranked and isinstance(score, (int, float)):
                best = rerank.get(chunk_id)
                rerank[chunk_id] = float(score) if best is None else max(best, float(score))
    for citation in citations:
        if not isinstance(citation, dict):
            continue
        for key in _RUN_OWNED_CITATION_FIELDS:
            citation.pop(key, None)
        chunk_id = str(citation.get("chunk_id") or "")
        chunk = by_id.get(chunk_id)
        if chunk is None:
            continue
        citation["source_type"] = chunk.get("source_type")
        citation["source_title"] = chunk.get("title")
        if chunk.get("url"):
            citation["url"] = chunk["url"]
        if chunk_id in rerank:
            citation["rerank_score"] = rerank[chunk_id]


def _transcript(state: dict) -> list[dict]:
    if state.get("messages"):
        return list(state["messages"])
    memory = state.get("memory") or {}
    if isinstance(memory, dict) and memory.get("active_messages"):
        return list(memory["active_messages"])
    return []


def customer_text(state: dict) -> str:
    """Everything the customer wrote here: their own details are theirs to see again."""
    said = [str(m.get("content") or "") for m in _transcript(state) if isinstance(m, dict) and m.get("role") == "user"]
    return "\n".join([*said, str(state.get("query") or "")])


def _cited_transcript_sources(state: dict, citations: list[dict]) -> list[dict]:
    from app.core.verification.citations import KIND_CONVERSATION, classify_citation

    transcript = _transcript(state)
    sources: list[dict] = []
    for citation in citations or []:
        if not isinstance(citation, dict):
            continue
        claim = classify_citation(citation)
        if claim.kind != KIND_CONVERSATION:
            continue
        for ref in claim.message_refs:
            if ref.isdigit() and 0 <= int(ref) < len(transcript):
                message = transcript[int(ref)]
                content = message.get("content") if isinstance(message, dict) else None
                if content:
                    sources.append({
                        "content": str(content),
                        "title": "Earlier in this conversation",
                        "kind": "conversation",
                    })
    return sources


def _extract_sources_from_tool_calls(state: dict) -> list[dict]:
    sources = []
    for tc in state.get("tool_calls", []):
        tool_name = tc.get("tool_name", "")
        result = tc.get("result", {})
        if not isinstance(result, dict):
            continue

        if tool_name in ("search_kb", "search_kb_keyword"):
            chunks = result.get("chunks", [])
            for chunk in chunks:
                if isinstance(chunk, dict) and chunk.get("text"):
                    sources.append({
                        "content": chunk["text"],
                        "title": chunk.get("title", "Knowledge Base"),
                        "chunk_id": chunk.get("chunk_id"),
                        "kind": "kb",
                    })

        elif tool_name.startswith("shopify_"):
            from app.core.verification.observations import render_observation

            sources.append({
                "content": render_observation(tool_name, result),
                "title": f"Shopify Data ({tool_name})",
                "kind": "tool",
                "tool": tool_name,
            })

    return sources


def ordered_sources(sources: list[dict], citations: list[dict] | None) -> list[dict]:
    """Each source once, cited first, so the judge's length cap falls on what the answer did not use."""
    cited = {str(c.get("chunk_id")) for c in citations or [] if isinstance(c, dict) and c.get("chunk_id")}
    unique: dict[str, dict] = {}
    for source in sources:
        key = str(source.get("chunk_id") or "") or str(source.get("content") or "")
        unique.setdefault(key, source)
    kept = list(unique.values())
    return [s for s in kept if str(s.get("chunk_id")) in cited] + [s for s in kept if str(s.get("chunk_id")) not in cited]


async def today_source(db, user_id: str | None) -> dict:
    """Today's date as the prompt gave it, so dated claims in the answer are checked against it too."""
    from app.core.account.timezone import account_timezone
    from app.core.agent.prompts import today_line

    return {"title": "Today's date", "content": today_line(await account_timezone(db, user_id))}
