import { timeAgo as sharedTimeAgo } from '../../lib/time';
import type { Tone } from '@repo/ui/tone';
import { RAG_STAGE_LABELS, type RagStage } from '../../lib/api';
import { outcomeLabel } from '../../lib/chartColors';

export interface OutcomeConfig {
    label: string;
    tone: Tone;
}

const OUTCOME_TONE: Record<string, Tone> = {
    answered: 'success',
    clarified: 'info',
    escalated: 'warning',
    blocked: 'danger',
    quota_exceeded: 'danger',
    greeted: 'neutral',
};

export function outcomeConfig(outcome: string): OutcomeConfig {
    return { label: outcomeLabel(outcome), tone: OUTCOME_TONE[outcome] ?? 'neutral' };
}

export const OUTCOME_FILTERS = ['all', 'answered', 'clarified', 'escalated', 'blocked', 'quota_exceeded'];

export function filterTraces<T extends { outcome: string; trace_id: string; question: string | null }>(
    traces: readonly T[],
    outcome: string,
    query: string,
): T[] {
    const needle = query.trim().toLowerCase();
    return traces.filter((trace) => {
        if (outcome !== 'all' && trace.outcome !== outcome) return false;
        if (!needle) return true;
        return `${trace.question ?? ''} ${trace.trace_id}`.toLowerCase().includes(needle);
    });
}

export function traceQuestion(
    phases: readonly {
        action: string;
        input_data?: Record<string, unknown> | null;
        output_data?: Record<string, unknown> | null;
    }[],
): string | null {
    const classified = phases.find((phase) => phase.action === 'classified' || phase.action === 'greeted');
    const query = classified?.input_data?.query;
    return typeof query === 'string' && query.trim() ? query : null;
}

export function outcomeCounts(traces: readonly { outcome: string }[]): Record<string, number> {
    const counts: Record<string, number> = { all: traces.length };
    for (const trace of traces) {
        counts[trace.outcome] = (counts[trace.outcome] ?? 0) + 1;
    }
    return counts;
}

export const PHASE_LABELS: Record<string, string> = {
    classified: 'Classify',
    policy_checked: 'Policy gate',
    screened: 'Message screen',
    memory_hydrated: 'Memory hydration',
    agent_loop: 'Agent loop',
    safety_buffer_verification: 'Verification gate',
    quota_checked: 'Quota check',
    greeted: 'Greeting reply',
};

export function phaseLabel(action: string): string {
    return PHASE_LABELS[action] ?? action;
}

// No duration shows a dash; a zero-millisecond step does not happen.
export function formatDuration(ms: number | null | undefined): string {
    if (!ms) return '—';
    return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`;
}

export function timeAgo(dateStr: string | null): string {
    return sharedTimeAgo(dateStr, Date.now(), '');
}

export function orderedStages(
    stages: Record<string, RagStage>,
): { key: string; label: string; stage: RagStage }[] {
    return Object.keys(RAG_STAGE_LABELS)
        .map((key) => ({ key, label: RAG_STAGE_LABELS[key] ?? key, stage: stages[key] }))
        .filter((entry): entry is { key: string; label: string; stage: RagStage } =>
            entry.stage !== undefined,
        );
}

export function stageFields(stage: RagStage): { key: string; label: string; value: string }[] {
    return Object.entries(stage)
        .filter(([key]) => key !== 'fired')
        .map(([key, value]) => ({ key, label: key.replace(/_/g, ' '), value: stageValue(value) }));
}

export function stageValue(value: unknown): string {
    if (value === null || value === undefined) return '—';
    if (typeof value === 'boolean') return value ? 'yes' : 'no';
    if (typeof value === 'number') return Number.isInteger(value) ? String(value) : value.toFixed(3);
    if (Array.isArray(value)) return value.length ? value.join(', ') : 'none';
    if (typeof value === 'object') return JSON.stringify(value);
    return String(value);
}
