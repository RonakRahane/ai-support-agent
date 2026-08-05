import { request, type TokenGetter } from './http';

export type QAStatus = 'draft' | 'approved' | 'rejected' | 'stale';

export interface QACitation {
    kind: string;
    chunk_id?: string;
    title?: string;
    page?: number | null;
    page_end?: number | null;
    heading_path?: string;
    source_id?: string | null;
    message_id?: string | null;
    ticket_id?: string | null;
    conversation_id?: string | null;
    author_id?: string | null;
    at?: string | null;
    by?: string | null;
}

export type QAOrigin = 'document' | 'team';

export interface QAPair {
    id: string;
    agent_id: string;
    origin?: QAOrigin;
    source_id: string | null;
    question: string;
    answer: string;
    citations: QACitation[];
    page: number | null;
    heading_path: string | null;
    confidence: number;
    status: QAStatus;
    indexed: boolean;
    review_note: string | null;
    stale_reason: string | null;
    stale_from: QAStatus | null;
    created_at: string | null;
    updated_at: string | null;
    approved_at: string | null;
    approved_by: string | null;
}

export interface QAPairList {
    pairs: QAPair[];
    counts: Record<QAStatus, number>;
    cap_per_source: number;
}

export interface QAGenerationAccepted {
    source_id: string;
    queued: boolean;
    pending: number;
    cap: number;
    message: string;
}

export interface QAPairDeleted {
    deleted: boolean;
    id: string;
    question: string;
}

export const QA_LIMITS = {
    question: 2000,
    answer: 20000,
    note: 500,
} as const;

export function createQAApi(getToken: TokenGetter) {
    return {
        listQAPairs: (
            agentId: string,
            filters: { status?: QAStatus; sourceId?: string } = {},
            options: { fresh?: boolean } = {},
        ) => {
            const query = new URLSearchParams({ agent_id: agentId });
            if (filters.status) query.set('status', filters.status);
            if (filters.sourceId) query.set('source_id', filters.sourceId);
            return request<QAPairList>(getToken, `/api/v1/qa/pairs?${query.toString()}`, { fresh: options.fresh });
        },

        generateQAPairs: (sourceId: string) =>
            request<QAGenerationAccepted>(getToken, '/api/v1/qa/generate', {
                method: 'POST',
                body: { source_id: sourceId },
            }),
    };
}

export function createQAReviewApi(getToken: TokenGetter) {
    return {
        // No approver parameter: the server takes it from the session; 409 means the citations broke.
        approveQAPair: (pairId: string) =>
            request<QAPair>(getToken, `/api/v1/qa/pairs/${encodeURIComponent(pairId)}/approve`, {
                method: 'POST',
            }),

        // An edit takes the pair out of the index even if approved; read the returned status.
        updateQAPair: (pairId: string, changes: { question?: string; answer?: string; note?: string }) =>
            request<QAPair>(getToken, `/api/v1/qa/pairs/${encodeURIComponent(pairId)}`, {
                method: 'PATCH',
                body: changes,
            }),

        rejectQAPair: (pairId: string, note = '') =>
            request<QAPair>(getToken, `/api/v1/qa/pairs/${encodeURIComponent(pairId)}/reject`, {
                method: 'POST',
                body: { note },
            }),

        deleteQAPair: (pairId: string) =>
            request<QAPairDeleted>(getToken, `/api/v1/qa/pairs/${encodeURIComponent(pairId)}`, {
                method: 'DELETE',
            }),
    };
}
