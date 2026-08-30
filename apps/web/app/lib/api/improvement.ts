import { request, type TokenGetter } from './http';
import type { ImprovementMeasure } from './measure';

export type {
    ConfidenceBucket, ConfidenceCheck, FailingQuestions, HandledByAi, ImprovementMeasure, OutcomeCounts,
    QuestionGroupStat,
} from './measure';

// Must match the server's SIGNALS exactly: a mismatch silently shows every signal as zero.
export type PreferenceSignal =
    | 'memory_approved'
    | 'memory_edited_then_approved'
    | 'memory_rejected'
    | 'answer_thumbs_down'
    | 'inbox_human_reply';

export interface PreferencePair {
    signal: PreferenceSignal;
    label: string;
    prompt: string;
    chosen: string;
    rejected: string | null;
    reason: string | null;
    provenance: Record<string, unknown>;
    rag_stages: Record<string, unknown> | null;
    occurred_at: string | null;
}

export interface PreferenceDataset {
    summary: Record<string, unknown>;
    pairs: PreferencePair[];
    returned: number;
    total: number;
}

const agentPath = (agentId: string) => `/api/v1/agents/${encodeURIComponent(agentId)}`;

const measureReader = (getToken: TokenGetter) => (agentId: string, options: { fresh?: boolean } = {}) =>
    request<ImprovementMeasure>(getToken, `${agentPath(agentId)}/improvement/measure`, { fresh: options.fresh });

export function createImprovementApi(getToken: TokenGetter) {
    return {
        getPreferenceDataset: (
            agentId: string,
            params: { signal?: PreferenceSignal; limit?: number } = {},
        ) => {
            const query = new URLSearchParams();
            if (params.signal) query.set('signal', params.signal);
            if (params.limit) query.set('limit', String(params.limit));
            const suffix = query.toString() ? `?${query}` : '';
            return request<PreferenceDataset>(
                getToken,
                `${agentPath(agentId)}/preferences${suffix}`,
            );
        },

        getImprovementMeasure: measureReader(getToken),
    };
}
