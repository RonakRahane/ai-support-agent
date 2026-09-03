// Each replay is a real answer, charged credits when it answers; a 404 means replay is off.

import { request, type TokenGetter } from './http';

export interface TestCase {
    question: string;
    asked_at: string | null;
    earlier_messages: number;
    source: 'conversation' | 'evidence' | string;
}

export interface TestPlan {
    targets: TestCase[];
    guards: TestCase[];
    max_replays: number;
    // A ceiling: only answered replays are charged.
    max_credits: number;
    // False when checks are free on this deployment.
    charged?: boolean;
    allowed: boolean;
    reason: string | null;
}

export type ReplayOutcome = 'answered' | 'handed_off' | 'clarified' | 'other' | 'error';

export interface ReplayCaseResult {
    question: string;
    before: 'failed' | 'answered' | string;
    after: ReplayOutcome | string;
    run_id: string | null;
    charged: boolean;
    verified?: boolean;
    cites_candidate?: boolean;
    candidate_in_prompt?: boolean;
    candidate_found?: boolean;
    answer_excerpt?: string;
    note?: string;
    error?: string;
    without_fix?: ReplayOutcome | string;
    unrelated?: boolean;
    control_error?: boolean;
}

export interface SuggestionTestResult {
    state?: 'queued' | 'running';
    run?: string;
    started_at?: string;
    claimed_at?: string;
    max_credits?: number;
    max_replays?: number;
    requested_by?: string;
    passed?: boolean;
    reason?: string;
    targets?: ReplayCaseResult[];
    guards?: ReplayCaseResult[];
    credits_charged?: number;
    finished_at?: string;
    note?: string;
}

const testPath = (agentId: string, id: string, leaf: string) =>
    `/api/v1/agents/${encodeURIComponent(agentId)}/improvement/suggestions/${encodeURIComponent(id)}/${leaf}`;

export function createReplayApi(getToken: TokenGetter) {
    return {
        getSuggestionTestPlan: (agentId: string, id: string, options: { fresh?: boolean } = {}) =>
            request<TestPlan>(getToken, testPath(agentId, id, 'test-plan'), { fresh: options.fresh }),

        startSuggestionTest: (agentId: string, id: string) =>
            request<{ status: 'testing'; max_credits: number; max_replays: number }>(
                getToken, testPath(agentId, id, 'test'), { method: 'POST', body: {} },
            ),
    };
}
