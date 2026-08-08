// No reading means 'Not scored', never 'Neutral'.

import type { InboxSentiment, SentimentLabel } from '../../lib/api';
import type { Tone } from '@repo/ui/tone';

export interface SentimentDescription {
    label: string;
    tone: Tone;
    // False when unscored; never treat it as neutral, which would skew which tickets rank as worsening.
    scored: boolean;
    overridden: boolean;
    note: string;
}

const LABELS: Record<SentimentLabel, { label: string; tone: Tone }> = {
    positive: { label: 'Positive', tone: 'success' },
    neutral: { label: 'Neutral', tone: 'neutral' },
    negative: { label: 'Negative', tone: 'warning' },
    frustrated: { label: 'Frustrated', tone: 'danger' },
    unknown: { label: 'Could not be scored', tone: 'neutral' },
};

export const NOT_SCORED: SentimentDescription = {
    label: 'Not scored',
    tone: 'neutral',
    scored: false,
    overridden: false,
    note: 'No customer message on this thread has been scored yet.',
};

function percent(value: number | null): string {
    return value === null ? '' : `${Math.round(value * 100)}%`;
}

export function describeSentiment(sentiment: InboxSentiment | null | undefined): SentimentDescription {
    const effective = sentiment?.effective ?? null;
    if (!sentiment || !effective) return NOT_SCORED;

    const known = LABELS[effective] ?? { label: effective, tone: 'neutral' as Tone };
    const overridden = Boolean(sentiment.override);

    if (overridden) {
        const under = sentiment.current
            ? ` The model read it as ${(LABELS[sentiment.current]?.label ?? sentiment.current).toLowerCase()}.`
            : ' The model had not scored it.';
        return {
            ...known,
            scored: true,
            overridden: true,
            note: `Set by ${sentiment.override_by ?? 'a person'}.${under}`,
        };
    }

    const confidence = percent(sentiment.confidence);
    return {
        ...known,
        scored: true,
        overridden: false,
        note: confidence
            ? `Inferred by the model, ${confidence} confidence. Correct it if it is wrong.`
            : 'Inferred by the model. Correct it if it is wrong.',
    };
}

export interface TrendDescription {
    label: string;
    tone: Tone;
    note: string;
}

const TRENDS: Record<string, TrendDescription> = {
    declining: {
        label: 'Getting worse',
        tone: 'danger',
        note: 'The customer\u2019s tone has dropped across the thread. It is ranked above calmer threads of the same age.',
    },
    improving: {
        label: 'Improving',
        tone: 'success',
        note: 'The readings are moving up across the thread.',
    },
    stable: {
        label: 'Steady',
        tone: 'neutral',
        note: 'Enough readings to judge, and the tone is not moving.',
    },
    insufficient_data: {
        label: 'Not enough readings',
        tone: 'neutral',
        note: 'A trend needs at least three scored customer messages.',
    },
};

export function describeTrend(trend: string | null | undefined): TrendDescription {
    return TRENDS[trend ?? 'insufficient_data'] ?? {
        label: trend ?? 'Unknown',
        tone: 'neutral',
        note: 'The trend could not be read.',
    };
}

export function describeTurnSentiment(
    turn: { sentiment: { label: SentimentLabel; confidence: number | null } | null },
): { label: string; tone: Tone; title: string } | null {
    if (!turn.sentiment) return null;

    const known = LABELS[turn.sentiment.label] ?? { label: turn.sentiment.label, tone: 'neutral' as Tone };
    const confidence = percent(turn.sentiment.confidence);
    return {
        ...known,
        title: confidence
            ? `${known.label} — inferred, ${confidence} confidence`
            : `${known.label} — inferred`,
    };
}

export const SENTIMENT_FILTERS: { key: SentimentLabel | 'unscored'; label: string }[] = [
    { key: 'frustrated', label: 'Frustrated' },
    { key: 'negative', label: 'Negative' },
    { key: 'neutral', label: 'Neutral' },
    { key: 'positive', label: 'Positive' },
    { key: 'unknown', label: 'Scoring failed' },
    { key: 'unscored', label: 'Not scored' },
];
