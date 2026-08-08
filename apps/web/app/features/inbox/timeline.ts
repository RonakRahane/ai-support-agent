// Runs match turns by time; no match means no annotation rather than a neighbour's.

import type {
    AnswerSource, ConversationTrace, TraceToolCall, TranscriptTurn,
} from '../../lib/api';
import type { Tone } from '@repo/ui/tone';

export interface AnswerInsight {
    confidence: number | null;
    verdict: string | null;
    sources: AnswerSource[];
    agentRunId: string | null;
}

export type TimelineEntry =
    | { kind: 'message'; key: string; turn: TranscriptTurn; insight: AnswerInsight | null }
    | { kind: 'tool'; key: string; call: TraceToolCall };

function epoch(value: string | null | undefined): number | null {
    if (!value) return null;
    const ms = Date.parse(value);
    return Number.isNaN(ms) ? null : ms;
}

// Return null rather than guess: a wrong run id would file feedback against another turn.
export function runIdForAnswer(
    trace: ConversationTrace | null,
    at: number,
): string | null {
    let best: { end: number; runId: string | null } | null = null;

    for (const block of trace?.traces ?? []) {
        const stamps = (block.phases ?? [])
            .map((phase) => epoch(phase.created_at))
            .filter((value): value is number => value !== null);
        if (stamps.length === 0) continue;

        const end = Math.max(...stamps);
        if (end > at) continue;
        if (best === null || end > best.end) {
            best = { end, runId: block.agent_run_id };
        }
    }

    return best?.runId ?? null;
}

function insightsByTime(trace: ConversationTrace | null): Map<number, AnswerInsight> {
    const index = new Map<number, AnswerInsight>();
    for (const message of trace?.messages ?? []) {
        const at = epoch(message.created_at);
        if (at === null) continue;
        if (message.role !== 'assistant') continue;
        index.set(at, {
            confidence: message.confidence_score,
            verdict: message.faithfulness_verdict,
            sources: message.sources ?? [],
            agentRunId: runIdForAnswer(trace, at),
        });
    }
    return index;
}

export function toolCalls(trace: ConversationTrace | null): TraceToolCall[] {
    const calls = (trace?.traces ?? []).flatMap((entry) => entry.tool_calls ?? []);
    return calls
        .map((call, index) => ({ call, index }))
        .sort((a, b) => {
            const at = epoch(a.call.created_at);
            const bt = epoch(b.call.created_at);
            if (at !== null && bt !== null && at !== bt) return at - bt;
            if (a.call.iteration !== b.call.iteration) return a.call.iteration - b.call.iteration;
            return a.index - b.index;
        })
        .map((entry) => entry.call);
}

function withCarriedTimes<T>(items: T[], at: (item: T) => number | null): { item: T; at: number }[] {
    let carried = 0;
    return items.map((item) => {
        const value = at(item);
        if (value !== null) carried = value;
        return { item, at: carried };
    });
}

export function buildTimeline(
    transcript: TranscriptTurn[],
    trace: ConversationTrace | null,
): TimelineEntry[] {
    const insights = insightsByTime(trace);

    const messages = withCarriedTimes(transcript, (turn) => epoch(turn.created_at))
        .map(({ item, at }, index): { at: number; seq: number; entry: TimelineEntry } => {
            const exact = epoch(item.created_at);
            return {
                at,
                seq: index,
                entry: {
                    kind: 'message',
                    key: `m-${item.created_at ?? index}-${index}`,
                    turn: item,
                    insight: exact === null ? null : insights.get(exact) ?? null,
                },
            };
        });

    const tools = withCarriedTimes(toolCalls(trace), (call) => epoch(call.created_at))
        .map(({ item, at }, index): { at: number; seq: number; entry: TimelineEntry } => ({
            // On a time tie a tool call sorts before the message it produced.
            at,
            seq: index - transcript.length - 1,
            entry: { kind: 'tool', key: `t-${item.id}`, call: item },
        }));

    return [...messages, ...tools]
        .sort((a, b) => (a.at === b.at ? a.seq - b.seq : a.at - b.at))
        .map((entry) => entry.entry);
}

export interface VerdictDescription {
    label: string;
    tone: Tone;
    note: string;
}

export function describeVerdict(verdict: string | null): VerdictDescription {
    switch (verdict) {
        case 'FAITHFUL':
            return {
                label: 'Grounded',
                tone: 'success',
                note: 'Every claim in this answer was traced back to a retrieved document.',
            };
        case 'PARTIALLY_FAITHFUL':
            return {
                label: 'Partly grounded',
                tone: 'warning',
                note: 'Some of this answer was not supported by the documents it retrieved. Read it before you repeat it to the customer.',
            };
        case 'UNFAITHFUL':
            return {
                label: 'Not grounded',
                tone: 'danger',
                note: 'The retrieved documents do not support this answer. Treat anything specific in it as unverified.',
            };
        default:
            return {
                label: 'Not verified',
                tone: 'neutral',
                note: 'No groundedness check is recorded against this answer. That is not a pass — nothing ran.',
            };
    }
}

export function shopifyCalls(calls: TraceToolCall[]): TraceToolCall[] {
    return calls.filter((call) => call.tool_name.startsWith('shopify'));
}

export type ConversationEntry =
    | Extract<TimelineEntry, { kind: 'message' }>
    | { kind: 'tools'; key: string; calls: TraceToolCall[] };

export function conversationEntries(entries: TimelineEntry[]): ConversationEntry[] {
    const out: ConversationEntry[] = [];
    for (const entry of entries) {
        if (entry.kind === 'message') {
            out.push(entry);
            continue;
        }
        const last = out[out.length - 1];
        if (last && last.kind === 'tools') last.calls.push(entry.call);
        else out.push({ kind: 'tools', key: `tools-${entry.key}`, calls: [entry.call] });
    }
    return out;
}

export function describeToolRun(calls: TraceToolCall[]): string {
    const names = new Map<string, number>();
    for (const call of calls) names.set(call.tool_name, (names.get(call.tool_name) ?? 0) + 1);
    const parts = [...names.entries()].map(([name, count]) => {
        const verb = TOOL_VERBS[name] ?? `Called ${name}`;
        return count === 1 ? verb : `${verb} ×${count}`;
    });
    const failed = calls.filter((call) => !call.success).length;
    if (failed > 0) parts.push(`${failed} ${failed === 1 ? 'call' : 'calls'} failed`);
    const ms = calls.reduce((sum, call) => sum + (call.duration_ms ?? 0), 0);
    if (ms > 0) parts.push(ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${ms} ms`);
    return parts.join(' · ');
}

const TOOL_VERBS: Record<string, string> = {
    search_kb: 'Searched the knowledge base',
    search_kb_keyword: 'Searched the knowledge base by keyword',
    ask_clarification: 'Asked the customer to clarify',
    escalate_to_human: 'Handed to a person',
    submit_answer: 'Wrote the answer',
    get_past_conversations: 'Read past conversations',
    get_customer_profile: 'Read the customer profile',
    shopify_get_order: 'Looked up an order',
    shopify_get_customer: 'Looked up the customer',
    shopify_search_products: 'Searched the store',
};
