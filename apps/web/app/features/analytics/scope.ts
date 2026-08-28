// Account totals come from the server, never summed per agent in the browser.

import type { AnalyticsSnapshot } from '../../lib/api';

export const RANGES = [7, 30, 90, 0];

// Kept out of 'use client' files: a server component would get a client-reference proxy, not the number.
export const DEFAULT_DAYS = 7;

export const rangeLabel = (d: number) => (d === 0 ? 'All time' : `${d} days`);

// null (no runs in range) shows a dash, never a made-up 0.
export const n = (v: number) => (v ?? 0).toLocaleString();
export const pct = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${v.toFixed(1)}%`);
const fixed = (v: number | null | undefined, digits: number, unit = '') =>
    v === null || v === undefined ? '—' : `${v.toFixed(digits)}${unit}`;

export interface MetricTile {
    label: string;
    value: string;
    note: string;
}

export function metricTiles(d: AnalyticsSnapshot): MetricTile[] {
    return [
        { label: 'Questions', value: n(d.total_runs), note: 'Every question customers asked. The rates beside it are shares of this.' },
        { label: 'Conversations', value: n(d.total_conversations), note: 'Chats with a customer. One chat can hold several questions.' },
        { label: 'Answered', value: pct(d.answer_rate), note: 'Questions that ended with an answer.' },
        { label: 'Handed to your team', value: pct(d.escalation_rate), note: 'Questions passed to a person, or where a person was offered.' },
        { label: 'Reply time', value: fixed(d.avg_response_time_sec, 1, 's'), note: 'Average time from a question to its final answer.' },
    ];
}

export function technicalTiles(d: AnalyticsSnapshot): MetricTile[] {
    return [
        { label: 'Passed checks', value: pct(d.verification_rate), note: 'Drafted answers that matched their sources before they were sent.' },
        { label: 'Confidence', value: fixed(d.avg_confidence, 3), note: 'Average over answered questions. Hand-offs and follow-up questions have none.' },
        { label: 'Lookups', value: n(d.tool_calls), note: 'Searches and store lookups, each one counted.' },
        { label: 'Tokens', value: n(d.total_tokens), note: 'Text the models read and wrote, counted in tokens.' },
    ];
}
