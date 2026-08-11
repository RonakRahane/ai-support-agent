import { MODEL_REQUEST_MS, request, type TokenGetter } from './http';
import type { LearningSettings, TaughtAnswer } from './learning';

export interface KnowledgeGap {
    id: string;
    question_text: string;
    occurrence_count: number;
    // Asks within window_days only; occurrence_count keeps the all-time total.
    asked_in_window?: number;
    failure_mode: 'no_results' | 'below_threshold' | 'escalated' | 'conflict';
    conflicting_sources: { source_id: string | null; title: string }[];
    status: 'open' | 'resolved' | 'dismissed';
    suggested_content: string | null;
    first_seen_at: string | null;
    last_seen_at: string | null;
    resolved_at: string | null;
    verified_at: string | null;
    verification_passed: boolean | null;
    verification_note: string | null;
    sample_run_ids: string[];
    answer?: TaughtAnswer | null;
}

export interface StaleSource {
    source_id: string;
    title: string;
    days_since_indexed: number;
    citations: number;
}

export interface StaleSourcesResponse {
    stale_sources: StaleSource[];
    stale_after_days: number;
    citation_window_days: number;
    heavy_citations: number;
}

export function createGapsApi(getToken: TokenGetter) {
    return {
        listStaleSources: (agentId: string) =>
            request<StaleSourcesResponse>(
                getToken,
                `/api/v1/gaps/stale-sources?agent_id=${encodeURIComponent(agentId)}`,
            ),

        listKnowledgeGaps: (
            params: { status?: string; agentId?: string | null; failureMode?: string; limit?: number } = {},
            options: { fresh?: boolean } = {},
        ) => {
            const query = new URLSearchParams();
            query.set('status', params.status ?? 'open');
            if (params.agentId) query.set('agent_id', params.agentId);
            if (params.failureMode) query.set('failure_mode', params.failureMode);
            if (params.limit) query.set('limit', String(params.limit));
            // fresh, so Re-scan really runs the server's detection sweep instead of reading the cache.
            return request<{ gaps: KnowledgeGap[]; learning?: LearningSettings; window_days?: number }>(getToken, `/api/v1/gaps?${query.toString()}`, { fresh: options.fresh });
        },

        resolveKnowledgeGap: (gapId: string, documentId?: string) =>
            request<KnowledgeGap>(getToken, `/api/v1/gaps/${encodeURIComponent(gapId)}/resolve`, {
                method: 'POST',
                body: { document_id: documentId ?? null },
            }),

        dismissKnowledgeGap: (gapId: string) =>
            request<KnowledgeGap>(getToken, `/api/v1/gaps/${encodeURIComponent(gapId)}/dismiss`, {
                method: 'POST',
            }),

        // Anyone who may dismiss may delete; the gap returns only if the question fails again.
        deleteKnowledgeGap: (gapId: string) =>
            request<void>(getToken, `/api/v1/gaps/${encodeURIComponent(gapId)}`, { method: 'DELETE' }),

        draftGapSuggestion: (gapId: string) =>
            request<KnowledgeGap>(getToken, `/api/v1/gaps/${encodeURIComponent(gapId)}/draft`, {
                method: 'POST',
                timeoutMs: MODEL_REQUEST_MS,
            }),
    };
}
