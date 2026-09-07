import type { Tone } from '@repo/ui/tone';
import type { Plan, UsageBlock } from '../../lib/api';

export const WARN_THRESHOLD = 80;

export interface StatusBadge {
    label: string;
    tone: Tone;
}

export const NO_SUBSCRIPTION: StatusBadge = { label: 'Free', tone: 'neutral' };

const STATUS_LABELS: Record<string, StatusBadge> = {
    active: { label: 'Active', tone: 'success' },
    trialing: { label: 'Trial', tone: 'info' },
    past_due: { label: 'Past due', tone: 'warning' },
    canceled: { label: 'Canceled', tone: 'danger' },
    none: NO_SUBSCRIPTION,
};

export function planStatus(status: string | undefined): StatusBadge {
    return STATUS_LABELS[status ?? 'none'] ?? NO_SUBSCRIPTION;
}

export function formatLimit(limit: number): string {
    return limit < 0 ? 'Unlimited' : limit.toLocaleString();
}

// The server's format_size: KB under a megabyte, then MB, then GB, one decimal at most.
export function formatBytes(size: number): string {
    if (size < 1024 * 1024) return `${size ? Math.max(1, Math.ceil(size / 1024)) : 0} KB`;
    const [unit, scale] = size >= 1024 ** 3 ? ['GB', 1024 ** 3] as const : ['MB', 1024 ** 2] as const;
    return `${(size / scale).toFixed(1).replace(/\.0$/, '')} ${unit}`;
}

export function formatStorageMb(mb: number): string {
    return mb < 0 ? 'Unlimited' : formatBytes(mb * 1024 * 1024);
}

export interface MeterState {
    exhausted: boolean;
    warning: boolean;
    tone: Tone;
    percent: number;
    countLabel: string;
}

export function meterState(usage: UsageBlock, format: (n: number) => string = (n) => n.toLocaleString()): MeterState {
    const exhausted = !usage.unlimited && usage.remaining === 0;
    const warning = !usage.unlimited && !exhausted && usage.percent_used >= WARN_THRESHOLD;

    return {
        exhausted,
        warning,
        tone: exhausted ? 'danger' : warning ? 'warning' : 'success',
        percent: usage.unlimited ? 100 : usage.percent_used,
        countLabel: usage.unlimited
            ? format(usage.used)
            : `${format(usage.used)} / ${usage.limit < 0 ? 'Unlimited' : format(usage.limit)}`,
    };
}

export function planFeatures(plan: Plan): string[] {
    const l = plan.limits;
    const plural = (n: number, one: string, many: string) => (n === 1 ? one : many);
    const lines = [
        `${formatLimit(l.conversations_per_month)} credits / month`,
        ...(l.agents !== undefined ? [`${formatLimit(l.agents)} ${plural(l.agents, 'agent', 'agents')}`] : []),
        `${formatLimit(l.documents)} knowledge sources`,
        ...(l.storage_mb !== undefined ? [`${formatStorageMb(l.storage_mb)} of knowledge storage`] : []),
        ...(l.crawl_pages !== undefined ? [`${formatLimit(l.crawl_pages)} pages per site crawl`] : []),
        l.stores === 0 ? 'No Shopify store' : `${formatLimit(l.stores)} Shopify ${plural(l.stores, 'store', 'stores')}`,
        ...(l.memory_entries !== undefined ? [`${formatLimit(l.memory_entries)} active memory entries`] : []),
        ...(l.note_chars !== undefined ? [l.note_chars < 0 ? 'Unlimited notes' : `${formatLimit(l.note_chars)} characters of notes`] : []),
        ...(l.domains !== undefined ? [`${formatLimit(l.domains)} widget ${plural(l.domains, 'domain', 'domains')}`] : []),
        `${formatLimit(l.trace_retention_days)} days of history`,
    ];
    if (plan.features) {
        lines.push(plan.features.self_improvement ? 'Self-improvement loop' : 'No self-improvement loop');
        if (plan.features.powered_by_badge) lines.push('"Powered by" line on the widget');
    }
    return lines;
}

export type QuotaKind = 'credits' | 'sources' | 'storage';

// Matches what the server counts for the document limit.
export const SOURCES_COUNTED =
    'Every knowledge source on the account counts, on every agent: files, text, websites, a store’s catalogue and the Approved Q&A index, including any that failed to index.';

// Matches what the server sums for the storage limit.
export const STORAGE_COUNTED =
    'Uploaded files count at their file size; pasted text, website pages, a store’s catalogue, Approved Q&A and notes count at their text size. Shared by every agent on the account.';

// Each note says what reaching that limit stops, and nothing else.
export function quotaNote(kind: QuotaKind, usage: UsageBlock): string {
    const state = meterState(usage);
    const used = `${state.percent.toFixed(1)}% used`;
    if (kind === 'credits') {
        if (usage.unlimited) return 'This plan does not cap credits.';
        return state.exhausted
            ? 'No credits left: new customer questions are declined until credits are added by a top-up, an upgrade, or the plan’s monthly credits on the 1st (UTC).'
            : `${usage.remaining.toLocaleString()} credits left · ${used}.`;
    }
    if (kind === 'storage') {
        if (usage.unlimited) return 'This plan does not cap knowledge storage.';
        return state.exhausted
            ? 'Storage full: new knowledge, and re-indexing that makes a source bigger, is refused until you delete sources or upgrade. Answering is not affected.'
            : `${formatBytes(usage.remaining)} left · ${used}.`;
    }
    if (usage.unlimited) return 'This plan does not cap knowledge sources.';
    return state.exhausted
        ? 'Limit reached: adding a knowledge source is refused until you delete one or upgrade. Answering is not affected.'
        : `Room for ${usage.remaining.toLocaleString()} more · ${used}.`;
}
