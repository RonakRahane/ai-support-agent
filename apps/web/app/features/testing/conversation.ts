// Confidence bands use the runtime's 0.65 and 0.35 cut-offs, so colours match what the agent did.

import type { Tone } from '@repo/ui/tone';
import type { RunStep } from './runSteps';

export interface Citation {
    chunk_id?: string;
    title: string;
    excerpt?: string;
    content_preview?: string;
    score?: number;
    rerank_score?: number;
    relevance_score?: number;
    source_type?: string;
    source_title?: string;
    url?: string;
}

export type CitationKind = 'page' | 'document' | 'text' | 'qa' | 'note' | 'store' | 'conversation' | 'live';

export interface CitationItem {
    id: string;
    title: string;
    excerpt?: string;
    score?: number;
    kind: CitationKind;
    url?: string;
    domain?: string;
}

export function citationItems(citations: Citation[] | undefined): CitationItem[] {
    const seen = new Set<string>();
    const items: CitationItem[] = [];
    for (const [i, c] of (citations ?? []).entries()) {
        const id = c.chunk_id || `citation-${i}`;
        if (seen.has(id)) continue;
        seen.add(id);
        // Only server-measured scores; the model-written score field is never shown.
        const score = typeof c.rerank_score === 'number' ? c.rerank_score
            : typeof c.relevance_score === 'number' ? c.relevance_score
            : undefined;
        const kind = citationKind(c);
        items.push({
            id,
            title: c.title || c.source_title || 'Untitled source',
            excerpt: c.excerpt || c.content_preview || undefined,
            score: score !== undefined && score >= 0 && score <= 1 ? score : undefined,
            kind,
            url: c.url && /^https?:\/\//.test(c.url) ? c.url : undefined,
            domain: kind === 'page' && c.url ? hostOf(c.url) : (c.source_title && c.source_title !== c.title ? c.source_title : undefined),
        });
    }
    return items;
}

export function citationKind(c: Citation): CitationKind {
    const id = c.chunk_id || '';
    if (id.startsWith('conversation:')) return 'conversation';
    if (id.startsWith('tool:shopify')) return 'store';
    if (id.startsWith('tool:')) return 'live';
    if (c.source_type === 'url' || c.source_type === 'website' || c.url) return 'page';
    if (c.source_type === 'qa') return 'qa';
    if (c.source_type === 'note') return 'note';
    if (c.source_type === 'text') return 'text';
    if (c.source_type === 'shopify_store') return 'store';
    return 'document';
}

function hostOf(url: string): string | undefined {
    try { return new URL(url).hostname.replace(/^www\./, ''); } catch { return undefined; }
}

export interface Message {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    confidence?: number;
    confidenceAction?: string;
    confidenceFactors?: Record<string, unknown>;
    confidenceReasoning?: string;
    handoff?: Handoff;
    citations?: Citation[];
    followUp?: string | null;
    isStreaming?: boolean;
    isDraft?: boolean;
    statusText?: string;
    steps?: ReplyStep[];
    // Server milestones for the finished reply; statusText and steps are its live progress.
    activity?: RunStep[];
    runMs?: number | null;
    failure?: MessageFailure;
    stopped?: boolean;
    elapsedMs?: number;
}

export interface ReplyStep {
    phase: string;
    label: string;
    atMs: number | null;
}

export function appendStep(steps: ReplyStep[] | undefined, label: string, phase: string | null, atMs: number | null): ReplyStep[] {
    const list = steps ?? [];
    if (!label) return list;
    const key = phase ?? `text:${label}`;
    const last = list[list.length - 1];
    if (last && last.phase === key) return list;
    return [...list, { phase: key, label, atMs }];
}

export function stepIcon(
    phase: string,
): 'dot' | 'brain' | 'check' | 'file' | 'globe' | 'history' | 'message' | 'search' | 'shield' | 'sparkles' | 'store' | 'user' | 'tool' {
    if (phase === 'received' || phase === 'preflight') return 'message';
    if (phase === 'agent_loop') return 'brain';
    if (phase === 'verify') return 'shield';
    if (phase.startsWith('tool:shopify')) return 'store';
    if (phase.startsWith('tool:get_customer')) return 'user';
    if (phase.startsWith('tool:search_kb')) return 'search';
    if (phase.startsWith('tool:get_past_conversations')) return 'history';
    if (phase.startsWith('tool:')) return 'tool';
    if (/^s\d_/.test(phase)) return 'file';
    return 'dot';
}

export function stepDuration(steps: ReplyStep[], index: number, endMs: number | null | undefined): string | undefined {
    const from = steps[index]?.atMs;
    const to = index + 1 < steps.length ? steps[index + 1]?.atMs : endMs;
    if (from == null || to == null || to < from) return undefined;
    return `${((to - from) / 1000).toFixed(1)} s`;
}

export interface Handoff {
    ticketId?: string | null;
    reasonCode?: string | null;
    reason?: string | null;
    priority?: string | null;
}

export function handoffLabel(code: string | null | undefined): string {
    const labels: Record<string, string> = {
        agent_requested: 'Agent asked for a person',
        customer_requested: 'Customer asked for a person',
        knowledge_gap: 'Nothing relevant in the knowledge base',
        sources_conflict: 'Sources disagree',
        low_confidence: 'Below the confidence floor',
        verification_failed: 'Draft failed verification',
        budget_exceeded: 'Ran out of tool calls or time',
        provider_unavailable: 'Model provider unavailable',
        ungrounded_reply: 'Model replied without a tool',
        no_result: 'No result from the agent loop',
        unspecified: 'Reason not recorded',
        guardrail_self_harm: 'Self-harm guardrail',
        legal_matter: 'Legal matter',
    };
    if (!code) return 'Handed off';
    return labels[code] ?? code.replace(/_/g, ' ');
}

// A count prints as a count (1, not 100%); only a share between 0 and 1 prints as a percent.
export function formatFactor(key: string, value: unknown): string {
    if (typeof value === 'boolean') return value ? 'yes' : 'no';
    if (typeof value === 'number') {
        if (key.endsWith('_count') || (Number.isInteger(value) && value > 1)) return value.toLocaleString('en-US');
        if (value >= 0 && value <= 1) return `${Math.round(value * 100)}%`;
        return String(value);
    }
    if (value === null || value === undefined || value === '') return '—';
    return String(value);
}

export interface MessageFailure {
    // server: what streamed is real output and stays; transport: nothing arrived to keep.
    kind: 'server' | 'transport';
    message: string;
}

export function formatElapsed(ms: number): string {
    if (ms < 1000) return `${Math.round(ms)}ms`;
    if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`;
    const minutes = Math.floor(ms / 60_000);
    const seconds = Math.round((ms % 60_000) / 1000);
    return seconds ? `${minutes}m ${seconds}s` : `${minutes}m`;
}

export interface HistoryItem {
    id: string;
    preview: string;
    created_at: string | null;
    last_activity: string | null;
    message_count: number;
    status: string;
}

export function timeAgo(dateStr: string | null): string {
    if (!dateStr) return '';
    const diff = Date.now() - new Date(dateStr).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return 'Just now';
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    return `${Math.floor(hrs / 24)}d ago`;
}

export function conversationKey(agentId: string | null | undefined): string {
    return `active_conv_${agentId || 'default'}`;
}

export interface ConfidenceBand {
    actionLabel: string | null;
    tone: Tone;
    percent: string;
}

// A counter, not Date.now() (collides) or crypto.randomUUID (missing on plain http).
let minted = 0;
export function messageId(): string {
    minted += 1;
    return `m${Date.now().toString(36)}-${minted}`;
}

const ACTION_LABELS: Record<string, string> = {
    answer: 'Answer',
    answered: 'Answer',
    clarify: 'Clarify',
    clarified: 'Clarify',
    escalate: 'Escalate',
    escalated: 'Escalate',
    greeting: 'Greeting',
    greeted: 'Greeting',
};

// Unknown stays null, never 0% or Escalate: a default would mislabel replies after a reload.
export function confidenceBand(score: number | undefined, action: string | undefined): ConfidenceBand | null {
    if (score === undefined) return null;

    return {
        actionLabel: action ? ACTION_LABELS[action.toLowerCase()] ?? null : null,
        tone: score >= 0.65 ? 'success' : score >= 0.35 ? 'warning' : 'danger',
        percent: `${(score * 100).toFixed(0)}%`,
    };
}

export function reasoningTitle(reasoning: string | undefined): string {
    if (!reasoning) return 'Thought process';
    const firstSentence = reasoning.split(/(?<=\D\.)\s+/)[0];
    return firstSentence || reasoning;
}

export function distinctQuestions(previews: (string | null | undefined)[], limit = 4): string[] {
    const seen = new Set<string>();
    const out: string[] = [];
    for (const raw of previews) {
        const q = (raw || '').trim();
        const key = q.toLowerCase().replace(/\s+/g, ' ');
        if (q.length <= 8 || seen.has(key)) continue;
        seen.add(key);
        out.push(q);
        if (out.length === limit) break;
    }
    return out;
}
