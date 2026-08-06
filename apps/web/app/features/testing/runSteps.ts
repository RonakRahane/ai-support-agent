import { formatElapsed } from './conversation';

export type RunStepKind = 'done' | 'check' | 'error';

export interface RunStep {
    label: string;
    kind: RunStepKind;
    count: number;
    atMs: number | null;
    ms: number | null;
}

const KINDS: readonly string[] = ['done', 'check', 'error'];

function finite(value: unknown): number | null {
    return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

export function readRunStep(data: Record<string, unknown>): RunStep | null {
    const { label, kind, count } = data;
    if (data.live === true) return null;
    if (typeof label !== 'string' || !label || typeof kind !== 'string' || !KINDS.includes(kind)) return null;
    return {
        label,
        kind: kind as RunStepKind,
        count: typeof count === 'number' && count > 1 ? Math.floor(count) : 1,
        atMs: finite(data.at_ms),
        ms: finite(data.ms),
    };
}

export function runStepsHeader(steps: RunStep[], totalMs: number | null | undefined): string {
    const things = `Checked ${steps.length} thing${steps.length === 1 ? '' : 's'}`;
    return totalMs != null ? `${things} · ${formatElapsed(totalMs)}` : things;
}

export function runStepAside(step: RunStep): string | undefined {
    const parts: string[] = [];
    if (step.count > 1) parts.push(`×${step.count}`);
    if (step.ms != null) parts.push(`${(step.ms / 1000).toFixed(1)} s`);
    return parts.length ? parts.join(' · ') : undefined;
}

export function runStepIcon(kind: RunStepKind): 'check' | 'shield' | 'alert' {
    return kind === 'check' ? 'shield' : kind === 'error' ? 'alert' : 'check';
}
