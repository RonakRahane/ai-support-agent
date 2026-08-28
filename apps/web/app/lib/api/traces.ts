import { request, type TokenGetter } from './http';
import type { AnswerReview } from './inboxTicket';

export interface TraceSummary {
    trace_id: string;
    conversation_id: string;
    last_step_at: string | null;
    step_count: number;
    tool_call_count: number;
    outcome: string;
    source?: string | null;
    question: string | null;
}

export interface TracePhase {
    id: string;
    action: string;
    reasoning: string | null;
    input_data: Record<string, unknown> | null;
    output_data: Record<string, unknown> | null;
    confidence_score: number | null;
    confidence_factors: Record<string, unknown> | null;
    policy_applied: string | null;
    tokens_used: number | null;
    duration_ms: number | null;
    created_at: string | null;
}

export interface TraceToolCall {
    id: string;
    tool_name: string;
    iteration: number;
    arguments: Record<string, unknown> | null;
    result_summary: Record<string, unknown> | null;
    success: boolean;
    error: string | null;
    is_terminal: boolean;
    duration_ms: number;
    created_at: string | null;
}

// A stage that never ran reads fired: false, not missing; other keys render generically.
export interface RagStage {
    fired: boolean;
    [key: string]: unknown;
}

export const RAG_STAGE_LABELS: Record<string, string> = {
    s1_hybrid_search: 'Hybrid search',
    s2_relevance_gate: 'Relevance gate',
    s3_rerank: 'Rerank',
    s4_compression: 'Compression',
    s5_citations: 'Citations',
    s6_faithfulness: 'Groundedness',
    s7_conflict: 'Conflict check',
};

export interface TraceDetail {
    trace_id: string;
    conversation_id: string;
    phases: TracePhase[];
    tool_calls: TraceToolCall[];
    outcome: string;
    rag_stages: Record<string, RagStage> | null;
    verification_passed: boolean | null;
    totals: {
        phase_count: number;
        tool_call_count: number;
        total_duration_ms: number;
        tokens_used: number;
    };
}

// Null confidence_score or faithfulness_verdict means the check did not run, not that it passed.
export interface ConversationTrace {
    conversation_id: string;
    status: string;
    summary: string | null;
    messages: {
        id: string;
        role: string;
        content: string;
        sources: AnswerSource[];
        confidence_score: number | null;
        faithfulness_verdict: string | null;
        created_at: string | null;
    }[];
    traces: ConversationTraceBlock[];
}

export interface ConversationTraceBlock {
    trace_id: string;
    agent_run_id: string | null;
    feedback: AnswerReview | null;
    phases: TracePhase[];
    tool_calls: TraceToolCall[];
}

export interface AnswerSource {
    title?: string;
    content_preview?: string;
    relevance_score?: number;
    [key: string]: unknown;
}

export function createTracesApi(getToken: TokenGetter) {
    return {
        listTraces: (limit = 25, agentId?: string | null, options: { fresh?: boolean } = {}) => {
            const agentParam = agentId ? `&agent_id=${encodeURIComponent(agentId)}` : '';
            return request<{ traces: TraceSummary[] }>(
                getToken, `/api/v1/traces?limit=${limit}${agentParam}`, { fresh: options.fresh },
            );
        },

        getTrace: (traceId: string) =>
            request<TraceDetail>(getToken, `/api/v1/traces/${encodeURIComponent(traceId)}`),

        // Workspace admins only; the chat's messages stay.
        deleteTrace: (traceId: string) =>
            request<void>(getToken, `/api/v1/traces/${encodeURIComponent(traceId)}`, { method: 'DELETE' }),

        getConversationTrace: (conversationId: string, options: { fresh?: boolean } = {}) =>
            request<ConversationTrace>(
                getToken, `/api/v1/traces/conversation/${encodeURIComponent(conversationId)}`,
                { fresh: options.fresh },
            ),
    };
}
