// The server does the maths; no denominator shows a dash, and a partial rate never reads 0% or 100%.

import { agentPath } from '../../components/layout/agentRoute';
import type { ConfidenceCheck, FailingQuestions, HandledByAi, OutcomeCounts, TaughtAnswer } from '../../lib/api';

// Mirrors the server's MIN_CALIBRATED: fewer labelled answers than this is noise.
export const CALIBRATION_MIN_ANSWERS = 50;
export const FAILING_QUESTIONS_SHOWN = 8;
export const NO_VALUE = '—';

const count = (value: unknown): number =>
    typeof value === 'number' && Number.isFinite(value) && value > 0 ? Math.floor(value) : 0;

const rateOf = (value: unknown): number | null =>
    typeof value === 'number' && Number.isFinite(value) ? value : null;

const number = (value: number) => value.toLocaleString();

// One decimal near 0 and 100, so only an exact 0 or 100 reads as none or all.
export function percent(rate: number | null | undefined): string {
    const value = rateOf(rate);
    if (value === null) return NO_VALUE;
    if (value <= 0) return '0%';
    if (value >= 100) return '100%';
    if (value < 0.1) return '<0.1%';
    if (value > 99.9) return '>99.9%';
    if (value < 1 || value > 99) return `${value.toFixed(1)}%`;
    return `${Math.round(value)}%`;
}

export function counted(window: OutcomeCounts | null | undefined): number {
    if (!window) return 0;
    return count(window.handled) + count(window.handed_off) + count(window.complaint);
}

export interface RateFigure {
    value: string;
    note: string;
}

function anyConversation(handled: HandledByAi): boolean {
    const windows: OutcomeCounts[] = [handled.last_30_days, handled.last_7_days, ...(handled.weekly ?? [])];
    return windows.some((window) => counted(window) > 0 || count(window?.other) > 0);
}

function figure(window: OutcomeCounts | undefined, empty: string, suffix = ''): RateFigure {
    const total = counted(window);
    const rate = rateOf(window?.rate);
    if (!window || total === 0 || rate === null) return { value: NO_VALUE, note: empty };
    const unit = total === 1 ? 'conversation' : 'conversations';
    return { value: percent(rate), note: `${number(count(window.handled))} of ${number(total)} ${unit}${suffix}` };
}

export function handledFigures(handled: HandledByAi): { month: RateFigure; week: RateFigure } {
    const never = !anyConversation(handled);
    const empty = (window: OutcomeCounts | undefined, days: number, short: boolean) => {
        if (never) return short ? 'None yet' : 'No customer conversations yet';
        if (count(window?.other) > 0) return short ? 'Nothing answered or handed off' : `Nothing answered or handed off in the last ${days} days`;
        return short ? 'No customer conversations' : `No customer conversations in the last ${days} days`;
    };
    return {
        month: figure(handled.last_30_days, empty(handled.last_30_days, 30, false), ' · last 30 days'),
        week: figure(handled.last_7_days, empty(handled.last_7_days, 7, true)),
    };
}

export interface TrendPoint {
    date: string;
    rate: number | null;
    handled: number;
    handedOff: number;
    complaint: number;
    current: boolean;
}

export function trendPoints(handled: HandledByAi): TrendPoint[] {
    const weeks = Array.isArray(handled.weekly) ? handled.weekly : [];
    return weeks.map((week, index) => ({
        date: String(week.week_start),
        rate: counted(week) > 0 ? rateOf(week.rate) : null,
        handled: count(week.handled),
        handedOff: count(week.handed_off),
        complaint: count(week.complaint),
        current: index === weeks.length - 1,
    }));
}

export function dayMonth(iso: string): string {
    const date = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? new Date(`${iso}T00:00:00Z`) : null;
    if (!date || Number.isNaN(date.getTime())) return iso;
    return date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', timeZone: 'UTC' });
}

export function weekCard(point: TrendPoint) {
    return {
        title: point.current ? 'This week so far' : `Week of ${dayMonth(point.date)}`,
        headline: point.rate === null ? 'No conversations to count' : `${percent(point.rate)} handled`,
        rows: [
            { label: 'Handled', value: number(point.handled) },
            { label: 'Handed off', value: number(point.handedOff) },
            { label: 'Thumbs-down', value: number(point.complaint) },
        ],
    };
}

export interface FailingRow {
    key: string;
    question: string;
    asked: string;
    failed: string;
    success: string;
    summary: string;
    gapHref: string | null;
    groupKey: string;
    gapId: string | null;
    answer: TaughtAnswer | null;
}

export function failingRows(questions: FailingQuestions, agentId: string): FailingRow[] {
    const groups = Array.isArray(questions.groups) ? questions.groups : [];
    return groups
        .filter((group) => count(group.failed) > 0)
        .slice(0, FAILING_QUESTIONS_SHOWN)
        .map((group, index) => {
            const asked = number(count(group.asked));
            const failed = number(count(group.failed));
            const success = percent(group.success_rate);
            return {
                key: `${index}-${group.key}`,
                question: (group.question ?? '').trim() || 'Question not recorded',
                asked, failed, success,
                summary: `Asked ${asked} · Failed ${failed} · Success ${success}`,
                gapHref: group.gap_id ? agentPath(agentId, 'gaps') : null,
                groupKey: group.key,
                gapId: group.gap_id ?? null,
                answer: group.answer ?? null,
            };
        });
}

export function truncationNote(questions: FailingQuestions): string | null {
    if (!questions.truncated) return null;
    return `Based on the most recent ${number(count(questions.runs_considered))} answers.`;
}

export function bandLabel(low: number, high: number): string {
    const from = Math.round(low * 100);
    const to = Math.round(high * 100);
    return from <= 0 ? `Below ${to}%` : `${from}–${to}%`;
}

export interface CalibrationRow {
    key: string;
    band: string;
    answers: string;
    bad: string;
}

export function calibrationRows(calibration: ConfidenceCheck): CalibrationRow[] {
    const buckets = Array.isArray(calibration.buckets) ? calibration.buckets : [];
    return buckets.map((bucket) => {
        const answers = count(bucket.answers);
        return {
            key: `${bucket.low}-${bucket.high}`,
            band: bandLabel(bucket.low, bucket.high),
            answers: number(answers),
            bad: answers > 0 ? percent(bucket.bad_rate) : NO_VALUE,
        };
    });
}

export type CalibrationSummary =
    | { measured: true; figure: string; window: string }
    | { measured: false; message: string; progress: string };

export function calibrationSummary(calibration: ConfidenceCheck): CalibrationSummary {
    const labelled = count(calibration.labelled);
    const error = rateOf(calibration.error);
    if (!calibration.enough_data || error === null) {
        return {
            measured: false,
            message: `Not enough answers yet — ${number(labelled)} of ${CALIBRATION_MIN_ANSWERS} needed.`,
            progress: `${number(labelled)} of ${CALIBRATION_MIN_ANSWERS} answers`,
        };
    }
    const points = Math.round(error * 100);
    return {
        measured: true,
        figure: `Calibration gap: ${points} ${points === 1 ? 'point' : 'points'}`,
        window: `${number(labelled)} answers · last ${count(calibration.window_days)} days`,
    };
}
