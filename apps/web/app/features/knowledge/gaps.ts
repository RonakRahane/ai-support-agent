import type { Tone } from '@repo/ui/tone';
import type { KnowledgeGap } from '../../lib/api';

export type FailureMode = KnowledgeGap['failure_mode'];
export type ModeFilter = FailureMode | 'all';

export interface ModeConfig {
    label: string;
    instruction: string;
    tone: Tone;
}

export const UNKNOWN_MODE: ModeConfig = {
    label: 'Unclassified',
    instruction: 'The agent could not answer and the reason was not classified. Read the question and judge it yourself.',
    tone: 'neutral',
};

export const MODE_CONFIG: Record<FailureMode, ModeConfig> = {
    no_results: {
        label: 'Nothing indexed',
        instruction: 'No document covers this topic at all. Write one.',
        tone: 'danger',
    },
    below_threshold: {
        label: 'Indexed, but does not answer',
        instruction: 'The topic is indexed, but the document does not answer the question the way it was asked. Edit what already exists — a second document on the same topic splits the answer between them and makes retrieval worse.',
        tone: 'warning',
    },
    escalated: {
        label: 'Policy or capability limit',
        instruction: 'The agent stopped on a policy or on something it cannot do — not on missing content. Adding a document will not help. Change the policy, or keep routing these to a human.',
        tone: 'info',
    },
    conflict: {
        label: 'Two documents disagree',
        instruction: 'More than one document answers this and they contradict each other, so the agent would not pick one. Reconcile them into a single answer — a third document makes it worse.',
        tone: 'warning',
    },
};

export const MODE_FILTERS: { key: ModeFilter; label: string }[] = [
    { key: 'all', label: 'All reasons' },
    { key: 'no_results', label: 'Nothing indexed' },
    { key: 'below_threshold', label: 'Does not answer' },
    { key: 'escalated', label: 'Policy limit' },
    { key: 'conflict', label: 'Conflict' },
];

export const STATUS_FILTERS = ['open', 'resolved', 'dismissed', 'all'];

export function modeConfig(mode: FailureMode): ModeConfig {
    return MODE_CONFIG[mode] ?? UNKNOWN_MODE;
}

export { timeAgo } from '../../lib/time';

export interface GapTotals {
    shown: number;
    asks: number;
    // Only false counts: null means the re-ask has not come back yet.
    stillFailing: number;
}

export function asksInWindow(gap: Pick<KnowledgeGap, 'occurrence_count' | 'asked_in_window'>): number {
    return gap.asked_in_window ?? gap.occurrence_count;
}

export function gapTotals(gaps: readonly KnowledgeGap[]): GapTotals {
    return {
        shown: gaps.length,
        asks: gaps.reduce((sum, gap) => sum + asksInWindow(gap), 0),
        stillFailing: gaps.filter((gap) => gap.verification_passed === false).length,
    };
}
