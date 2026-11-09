import type { ConversationTraceBlock } from '../../lib/api';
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

export function formatToolCallLabel(name: string, args?: Record<string, unknown> | null): string {
    if (name === 'shopify_search_products') {
        const q = typeof args?.query === 'string' ? args.query.trim() : '';
        return q ? `Checked price and stock for ${q}` : 'Checked product price and stock';
    }
    if (name === 'shopify_get_order') {
        const ord = typeof args?.order_number === 'string' ? args.order_number.trim() : '';
        return ord ? `Checked order #${ord}` : 'Checked order details';
    }
    if (name === 'shopify_get_customer') return 'Looked up customer account';
    if (name === 'search_kb' || name === 'search_kb_keyword') return 'Searched store documentation';
    if (name === 'get_customer_profile') return 'Looked up customer details';
    if (name === 'get_past_conversations') return 'Looked at earlier conversations';
    return `Ran ${name.replace(/_/g, ' ')}`;
}

export function buildActivityFromTrace(block?: ConversationTraceBlock): RunStep[] {
    if (!block) return [];
    const steps: RunStep[] = [];

    for (const call of block.tool_calls || []) {
        steps.push({
            label: formatToolCallLabel(call.tool_name, call.arguments),
            kind: call.success ? 'done' : 'error',
            count: 1,
            atMs: null,
            ms: typeof call.duration_ms === 'number' ? call.duration_ms : null,
        });
    }

    const verificationPhase = (block.phases || []).find((p) =>
        p.action === 'safety_buffer_verification' || p.action === 'verify'
    );
    if (verificationPhase) {
        steps.push({
            label: 'Checked the answer',
            kind: 'check',
            count: 1,
            atMs: null,
            ms: typeof verificationPhase.duration_ms === 'number' ? verificationPhase.duration_ms : null,
        });
    }

    return steps;
}

export interface TraceDetails {
    activity: RunStep[];
    confidenceReasoning?: string;
    confidenceFactors?: Record<string, unknown>;
    confidenceScore?: number;
    durationMs?: number;
}

export function extractTraceDetails(block?: ConversationTraceBlock): TraceDetails {
    if (!block) return { activity: [] };
    const activity = buildActivityFromTrace(block);

    let reasoning: string | undefined;
    let factors: Record<string, unknown> | undefined;
    let score: number | undefined;
    let totalMs = 0;

    for (const phase of block.phases || []) {
        if (typeof phase.duration_ms === 'number') totalMs += phase.duration_ms;
        if (!reasoning && phase.reasoning) reasoning = phase.reasoning;
        if (!factors && phase.confidence_factors && Object.keys(phase.confidence_factors).length > 0) {
            factors = phase.confidence_factors;
        }
        if (score === undefined && typeof phase.confidence_score === 'number') {
            score = phase.confidence_score;
        }
    }

    for (const call of block.tool_calls || []) {
        if (typeof call.duration_ms === 'number') totalMs += call.duration_ms;
    }

    return {
        activity,
        confidenceReasoning: reasoning,
        confidenceFactors: factors,
        confidenceScore: score,
        durationMs: totalMs > 0 ? totalMs : undefined,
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
