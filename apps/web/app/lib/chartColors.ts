// Colours follow what a series is, not where it sits, so each outcome keeps one colour on every page.

export const SERIES = [
    'var(--chart-1)', 'var(--chart-2)', 'var(--chart-3)', 'var(--chart-4)',
    'var(--chart-5)', 'var(--chart-6)', 'var(--chart-7)', 'var(--chart-8)',
] as const;

export const OTHER = 'color-mix(in oklab, var(--color-foreground) 35%, transparent)';

export function seriesColor(index: number): string {
    return SERIES[index] ?? OTHER;
}

const OUTCOME: Record<string, string> = {
    answered: SERIES[2],
    escalated: SERIES[1],
    clarified: SERIES[0],
    blocked: SERIES[7],
    quota_exceeded: SERIES[3],
};

export function outcomeColor(outcome: string | null | undefined): string {
    return OUTCOME[(outcome || '').toLowerCase()] ?? SERIES[6];
}

export const RANK_BLUE = SERIES[0];
export const RANK_ORANGE = SERIES[1];
export const MONEY = SERIES[6];

const OUTCOME_LABEL: Record<string, string> = {
    answered: 'Answered',
    escalated: 'Handed to your team',
    clarified: 'Asked to clarify',
    // Guardrail refusals only; a draft the checker refused counts as escalated.
    blocked: 'Refused by a guardrail',
    quota_exceeded: 'Out of credits or daily limit',
    greeted: 'Greeted',
    unknown: 'Unrecorded',
};

export function outcomeLabel(outcome: string | null | undefined): string {
    const key = (outcome || 'unknown').toLowerCase();
    return OUTCOME_LABEL[key] ?? key.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase());
}
