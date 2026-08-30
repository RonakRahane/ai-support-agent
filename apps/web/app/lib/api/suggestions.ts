import { MODEL_REQUEST_MS, request, type TokenGetter } from './http';
import type { MemorySection, MemoryStatus } from './memory';
import type {
    AnswerUses, LearningState, NavCounts, OutdatedMark, TeachDraft, TeachRequest, TicketTeaching,
} from './learning';
import type { SuggestionTestResult } from './replay';

export type SuggestionKind = 'answer' | 'rule';

export type SuggestionStatus =
    | 'draft'
    | 'testing'
    | 'ready'
    | 'failed_test'
    | 'applied'
    | 'rolled_back'
    | 'dismissed';

export type SuggestionFilter = 'open' | 'applied' | 'dismissed' | 'all';

export interface SuggestionReply {
    message_id: string;
    ticket_id: string | null;
    conversation_id: string | null;
    excerpt: string;
    author_id: string | null;
    at: string | null;
}

export interface SuggestionFeedback {
    comment: string;
    at: string | null;
}

export interface SuggestionConflict {
    chunk_id: string;
    source_id: string | null;
    title: string;
    excerpt: string;
    explanation: string;
}

export interface SuggestionEvidence {
    replies: SuggestionReply[];
    customer_questions: string[];
    feedback: SuggestionFeedback[];
    conflicts?: SuggestionConflict[];
    conflicts_checked_at?: string | null;
}

export interface SuggestionAuto {
    state: LearningState;
    at?: string | null;
    reason?: string | null;
    note?: string | null;
}

export interface SuggestionTaught {
    by: string;
    at: string;
    ticket_id?: string;
}

export interface SuggestionMemory {
    id: string;
    title: string;
    summary: string;
    section: MemorySection;
    status: MemoryStatus;
}

export type ImpactVerdict = 'collecting' | 'helped' | 'no_change' | 'worse';

export interface ImpactWindow {
    asked: number;
    failed: number;
    rate: number | null;
    window_days: number;
    since: string;
    until: string;
}

export interface SuggestionImpact {
    baseline?: Partial<ImpactWindow> & {
        applied_from?: string | null;
        applied_without_proof?: boolean | null;
    };
    after?: Partial<ImpactWindow>;
    window_days?: number;
    min_asks?: number;
    new_asks?: number;
    verdict?: ImpactVerdict;
    change?: number | null;
    no_baseline?: boolean;
    truncated?: boolean;
    resolved_gap?: { id: string; resolved_at: string } | null;
    rolled_back?: { by: string | null; at: string | null; reason: string | null };
}

export interface ImprovementSuggestion {
    id: string;
    kind: SuggestionKind;
    status: SuggestionStatus;
    question: string;
    proposed_answer: string | null;
    cluster_key: string | null;
    gap_id: string | null;
    memory: SuggestionMemory | null;
    evidence: SuggestionEvidence;
    provenance: string | null;
    deleted_tickets?: string[];
    edited_by: string | null;
    edited_at: string | null;
    created_at: string | null;
    updated_at: string | null;
    test_result: SuggestionTestResult | null;
    tested_at: string | null;
    test_stale?: boolean;
    applied_by: string | null;
    applied_at: string | null;
    applied_ref?: string | null;
    impact: SuggestionImpact | null;
    impact_measured_at?: string | null;
    taught?: SuggestionTaught | null;
    auto?: SuggestionAuto | null;
    uses?: AnswerUses | null;
    outdated?: OutdatedMark | null;
}

export interface SuggestionCounts {
    open: number;
    applied: number;
    dismissed: number;
}

export interface SuggestionList {
    enabled: boolean;
    counts: SuggestionCounts;
    suggestions: ImprovementSuggestion[];
}

export interface SuggestionEdit {
    question?: string;
    proposed_answer?: string;
}

export interface ThresholdSuggestion {
    current: number;
    suggested: number;
    failure_rate_below: number | null;
    failure_rate_above: number | null;
    affected: number;
    affected_bad: number;
    sample: number;
    window_days: number;
    message: string;
}

export interface ThresholdApplied {
    previous: number;
    escalation_threshold: number;
    suggestion: ThresholdSuggestion | null;
}

const improvementPath = (agentId: string) => `/api/v1/agents/${encodeURIComponent(agentId)}/improvement`;

const suggestionsPath = (agentId: string) =>
    `/api/v1/agents/${encodeURIComponent(agentId)}/improvement/suggestions`;

const suggestionPath = (agentId: string, id: string, action = '') =>
    `${suggestionsPath(agentId)}/${encodeURIComponent(id)}${action && `/${action}`}`;

export function createSuggestionsApi(getToken: TokenGetter) {
    return {
        listImprovementSuggestions: (
            agentId: string,
            { status = 'open', fresh }: { status?: SuggestionFilter; fresh?: boolean } = {},
        ) =>
            request<SuggestionList>(
                getToken, `${suggestionsPath(agentId)}?status=${encodeURIComponent(status)}`, { fresh },
            ),

        editImprovementSuggestion: (agentId: string, id: string, body: SuggestionEdit) =>
            request<ImprovementSuggestion>(getToken, suggestionPath(agentId, id), { method: 'PATCH', body }),

        dismissImprovementSuggestion: (agentId: string, id: string) =>
            request<ImprovementSuggestion>(
                getToken, suggestionPath(agentId, id, 'dismiss'), { method: 'POST', body: {} },
            ),

        // The approver comes from the verified token, so there is no body field for it.
        applyImprovementSuggestion: (agentId: string, id: string) =>
            request<ImprovementSuggestion>(
                getToken, suggestionPath(agentId, id, 'apply'), { method: 'POST', body: {} },
            ),

        // The server checks this exact answer and puts it live itself when it passes.
        teachAnswer: (agentId: string, body: TeachRequest) =>
            request<ImprovementSuggestion>(getToken, `${improvementPath(agentId)}/teach`, { method: 'POST', body }),

        getTicketTeaching: (agentId: string, ticketId: string, options: { fresh?: boolean } = {}) =>
            request<TicketTeaching>(
                getToken, `${improvementPath(agentId)}/teach?ticket_id=${encodeURIComponent(ticketId)}`, { fresh: options.fresh },
            ),

        draftTeaching: (agentId: string, body: { ticket_id: string; answer: string }) =>
            request<TeachDraft>(
                getToken, `${improvementPath(agentId)}/teach/draft`, { method: 'POST', body, timeoutMs: MODEL_REQUEST_MS },
            ),

        learnImprovementSuggestion: (agentId: string, id: string) =>
            request<ImprovementSuggestion>(
                getToken, suggestionPath(agentId, id, 'learn'), { method: 'POST', body: {} },
            ),

        // Never plan-gated: a merchant can always take an applied fix back out.
        rollBackImprovementSuggestion: (agentId: string, id: string, reason = '') =>
            request<ImprovementSuggestion>(
                getToken, suggestionPath(agentId, id, 'rollback'),
                { method: 'POST', body: reason.trim() ? { reason: reason.trim() } : {} },
            ),

        getReadySuggestionCount: (agentId: string, options: { fresh?: boolean } = {}) =>
            request<NavCounts>(getToken, `${suggestionsPath(agentId)}/ready-count`, { fresh: options.fresh }),

        getThresholdSuggestion: (agentId: string, options: { fresh?: boolean } = {}) =>
            request<ThresholdSuggestion | null>(
                getToken, `${improvementPath(agentId)}/threshold-suggestion`, { fresh: options.fresh },
            ),

        applyThresholdSuggestion: (agentId: string, value: number) =>
            request<ThresholdApplied>(
                getToken, `${improvementPath(agentId)}/threshold-suggestion/apply`, { method: 'POST', body: { value } },
            ),
    };
}
