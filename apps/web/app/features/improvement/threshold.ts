import type { ThresholdSuggestion } from '../../lib/api';
import { percent } from './measure';

export const threshold = (value: number) => (Number.isFinite(value) ? value.toFixed(2) : '—');

export function thresholdLine(suggestion: ThresholdSuggestion): string {
    const from = threshold(suggestion.current);
    const to = threshold(suggestion.suggested);
    return `Answers between ${from} and ${to} confidence were handed off or disliked `
        + `${percent(suggestion.failure_rate_below)} of the time (${suggestion.affected_bad} of ${suggestion.affected}), `
        + `against ${percent(suggestion.failure_rate_above)} above ${to}.`;
}

export const raiseLabel = (suggestion: ThresholdSuggestion) => `Raise to ${threshold(suggestion.suggested)}`;
export const raiseTitle = (suggestion: ThresholdSuggestion) => `Raise the threshold to ${threshold(suggestion.suggested)}?`;

export function raiseNote(suggestion: ThresholdSuggestion): string {
    return `Answers the agent rates below ${threshold(suggestion.suggested)} go to a person instead. `
        + `It is ${threshold(suggestion.current)} now.`;
}

export const keepLabel = (suggestion: ThresholdSuggestion) => `Keep ${threshold(suggestion.current)}`;

export function raisedLine(applied: { previous: number; value: number }): string {
    return `Escalation threshold raised from ${threshold(applied.previous)} to ${threshold(applied.value)}.`;
}
