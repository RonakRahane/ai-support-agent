// Every status comes from a server read, never a page visit; a failed read is 'unknown', not 'todo'.

import type { Tone } from '@repo/ui/tone';

export type StepId = 'agent' | 'knowledge' | 'answer' | 'domains' | 'install';

export type StepStatus =
    | 'checking'
    | 'done'
    | 'attention'
    | 'working'
    | 'todo'
    | 'unknown';

export interface ResolvedStep {
    id: StepId;
    title: string;
    status: StepStatus;
    detail: string;
    evidence: string;
}

export interface Read<T> {
    data: T | null;
    error: string | null;
}

export const PENDING: Read<never> = { data: null, error: null };

export function loaded<T>(data: T): Read<T> {
    return { data, error: null };
}

export function failed<T>(error: string): Read<T> {
    return { data: null, error };
}

export function isPending<T>(read: Read<T>): boolean {
    return read.data === null && read.error === null;
}

// A warning on an indexed source still counts as done, so it does not block the checklist.
export function isSatisfied(status: StepStatus): boolean {
    return status === 'done' || status === 'attention';
}

export function nextAction(steps: readonly ResolvedStep[]): ResolvedStep | null {
    return steps.find((step) => !isSatisfied(step.status)) ?? null;
}

function lowerFirst(text: string): string {
    return text.charAt(0).toLowerCase() + text.slice(1);
}

export function nextSentence(step: ResolvedStep | null): string {
    if (!step) return 'Every step this page can check is confirmed.';
    const name = lowerFirst(step.title);
    switch (step.status) {
        case 'checking':
            return 'Checking what is left to do…';
        case 'unknown':
            return 'Cannot tell what is left to do — a check failed. Try again in a moment.';
        case 'working':
            return 'Nothing to do yet — this step is still processing.';
        default:
            return `Next: ${name}.`;
    }
}

export interface Progress {
    verified: number;
    checkable: number;
    unchecked: number;
    total: number;
}

export function summarise(steps: readonly ResolvedStep[]): Progress {
    const count = (predicate: (step: ResolvedStep) => boolean) => steps.filter(predicate).length;
    const unchecked = count((step) => step.status === 'unknown' || step.status === 'checking');
    return {
        verified: count((step) => isSatisfied(step.status)),
        checkable: steps.length - unchecked,
        unchecked,
        total: steps.length,
    };
}

export function progressLabel(progress: Progress): string {
    const parts = [`${progress.verified} of ${progress.checkable} checkable steps confirmed`];
    if (progress.unchecked > 0) {
        parts.push(`${progress.unchecked} not read yet`);
    }
    return parts.join(' · ');
}

export const statusTone: Record<StepStatus, Tone> = {
    checking: 'neutral',
    done: 'success',
    attention: 'warning',
    working: 'info',
    todo: 'neutral',
    unknown: 'danger',
};
