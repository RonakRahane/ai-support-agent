// Each circuit breaker and retrieval stage sends several signals, merged here into one row.

import type { OpsSignal } from '../../lib/api';
import { usd } from '../../lib/money';

export type SignalStatus = 'ok' | 'warning' | 'critical' | 'unknown' | 'informational';

export interface SignalItem {
    key: string;
    title: string;
    qualifier: string | null;
    value: string;
    status: SignalStatus;
    scope: string;
    detail: string;
    series: string;
}

export interface SignalGroup {
    id: GroupId;
    title: string;
    items: SignalItem[];
    attention: number;
}

type GroupId =
    | 'runtime' | 'dependencies' | 'worker' | 'breakers' | 'traffic' | 'quality' | 'tools' | 'stages' | 'limits'
    | 'other';

const GROUPS: { id: GroupId; title: string }[] = [
    { id: 'runtime', title: 'Runtime' },
    { id: 'dependencies', title: 'Dependencies' },
    { id: 'worker', title: 'Background worker' },
    { id: 'breakers', title: 'Circuit breakers' },
    { id: 'traffic', title: 'Traffic and speed' },
    { id: 'quality', title: 'Answer quality' },
    { id: 'tools', title: 'Tools' },
    { id: 'stages', title: 'Retrieval stages' },
    { id: 'limits', title: 'Caching and rate limits' },
    { id: 'other', title: 'Other' },
];

const TITLES: Record<string, { title: string; group: GroupId }> = {
    event_loop_lag_seconds: { title: 'Event-loop lag', group: 'runtime' },
    load_shed_share: { title: 'Turns being refused now', group: 'runtime' },
    load_shed_total: { title: 'Turns refused since this process started', group: 'runtime' },
    database_up: { title: 'Database', group: 'dependencies' },
    database_probe_ms: { title: 'Database round trip', group: 'dependencies' },
    redis_up: { title: 'Redis', group: 'dependencies' },
    redis_probe_ms: { title: 'Redis round trip', group: 'dependencies' },
    db_pool_saturation: { title: 'Connection pool in use', group: 'dependencies' },
    db_pool_in_use: { title: 'Connections in use', group: 'dependencies' },
    retrieval_provider_degraded: { title: 'Retrieval provider', group: 'dependencies' },
    worker_check_in_age_seconds: { title: 'Worker check-in', group: 'worker' },
    jobs_waiting: { title: 'Jobs waiting', group: 'worker' },
    oldest_waiting_job_seconds: { title: 'Oldest waiting job', group: 'worker' },
    jobs_failed_for_good: { title: 'Jobs in the failure list', group: 'worker' },
    runs_per_minute: { title: 'Runs per minute', group: 'traffic' },
    latency_p50_ms: { title: 'Latency, median', group: 'traffic' },
    latency_p95_ms: { title: 'Latency, p95', group: 'traffic' },
    latency_p99_ms: { title: 'Latency, p99', group: 'traffic' },
    max_wall_time_ms: { title: 'Slowest run', group: 'traffic' },
    seconds_since_last_run: { title: 'Last customer run', group: 'traffic' },
    verification_pass_rate: { title: 'Passed verification', group: 'quality' },
    escalation_rate: { title: 'Handed to a person', group: 'quality' },
    refusal_rate: { title: 'Refused', group: 'quality' },
    unmapped_outcome_runs: { title: 'Runs with no known outcome', group: 'quality' },
    cost_per_conversation_usd: { title: 'Cost per conversation', group: 'quality' },
    tool_success_rate: { title: 'Tool calls that worked', group: 'tools' },
    cache_hit_rate: { title: 'Cache hit rate', group: 'limits' },
    cache_errors_total: { title: 'Failed cache calls since this process started', group: 'limits' },
    rate_limiter_failing_open: { title: 'Rate limiter', group: 'limits' },
    rate_limit_rejections_total: { title: 'Requests rate-limited since this process started', group: 'limits' },
    rate_limit_unmetered_total: { title: 'Requests let through unmetered since this process started', group: 'limits' },
};

const CIRCUITS: Record<string, string> = {
    llm: 'Language model',
    polar: 'Billing (Polar)',
    rate_limit_redis: 'Rate limiter (Redis)',
    shopify: 'Shopify stores',
};

const STATE_UNIT = '0=closed 1=half_open 2=open';
const DEGRADED_UNIT = '0=ok 1=degraded';

// Worst first; signals that cannot be judged yet go last.
const RANK: Record<SignalStatus, number> = { critical: 0, warning: 1, ok: 2, informational: 3, unknown: 4 };

export function normalStatus(status: string): SignalStatus {
    return status in RANK ? (status as SignalStatus) : 'unknown';
}

function worst(a: SignalStatus, b: SignalStatus): SignalStatus {
    return RANK[a] <= RANK[b] ? a : b;
}

export function statusLabel(status: SignalStatus): string {
    return {
        ok: 'OK', warning: 'Warning', critical: 'Critical', informational: 'Info', unknown: 'Not enough data',
    }[status];
}

function round(value: number, digits: number): string {
    const fixed = value.toFixed(digits);
    return digits > 0 ? fixed.replace(/\.?0+$/, '') : fixed;
}

// One decimal always: 94.6% must not read as 95% beside a "below 95%" alert.
function percent(value: number): string {
    return `${round(value, 1)}%`;
}

function count(value: number, unit: string): string {
    const singular = unit.endsWith('s') ? unit.slice(0, -1) : unit;
    return `${value.toLocaleString('en-US')} ${value === 1 ? singular : unit}`;
}

const EMPTY: Record<string, string> = {
    seconds_since_last_run: 'No customer runs yet',
    worker_check_in_age_seconds: 'No check-in',
    oldest_waiting_job_seconds: 'None waiting',
};

export function formatSignalValue(name: string, value: number | null | undefined, unit: string): string {
    if (value === null || value === undefined || Number.isNaN(value)) return EMPTY[name] ?? '—';
    if (name === 'seconds_since_last_run' || name === 'worker_check_in_age_seconds') return `${duration(value)} ago`;
    if (name === 'rate_limiter_failing_open') return value ? 'Failing open' : 'Enforcing';
    switch (unit) {
        case 'seconds': return duration(value);
        case 'milliseconds': return value >= 1000 ? `${round(value / 1000, 1)} s` : `${Math.round(value)} ms`;
        case 'ratio': return percent(value * 100);
        case 'percent': return percent(value);
        case 'boolean': return value ? 'Up' : 'Down';
        case STATE_UNIT: return ['Closed', 'Half-open', 'Open'][value] ?? String(value);
        case DEGRADED_UNIT: return value ? 'Degraded' : 'Normal';
        case 'usd': return usd(value);
        case 'runs/minute': return `${round(value, 2)} a minute`;
        default: return unit ? count(value, unit) : value.toLocaleString('en-US');
    }
}

function duration(seconds: number): string {
    if (seconds < 1) return `${round(seconds * 1000, seconds * 1000 < 10 ? 1 : 0)} ms`;
    if (seconds < 120) return `${round(seconds, 1)} s`;
    if (seconds < 7200) return `${Math.round(seconds / 60)} min`;
    if (seconds < 172800) return `${round(seconds / 3600, 1)} h`;
    return `${Math.round(seconds / 86400)} days`;
}

function labelsOf(signal: OpsSignal): Record<string, string> {
    return (signal as { labels?: Record<string, string> }).labels ?? {};
}

function seriesName(signal: OpsSignal): string {
    const labels = Object.entries(labelsOf(signal)).map(([k, v]) => `${k}="${v}"`).join(',');
    return labels ? `${signal.name}{${labels}}` : signal.name;
}

export function humanize(raw: string): string {
    const text = raw.replace(/^s\d+[a-z]?_/, '').replace(/_/g, ' ').trim();
    return text ? text.charAt(0).toUpperCase() + text.slice(1) : raw;
}

function single(signal: OpsSignal): { group: GroupId; item: SignalItem } {
    const known = TITLES[signal.name];
    const labels = labelsOf(signal);
    const qualifier = Object.values(labels).join(' · ') || null;
    return {
        group: known?.group ?? 'other',
        item: {
            key: seriesName(signal),
            title: known?.title ?? humanize(signal.name),
            qualifier,
            value: formatSignalValue(signal.name, signal.value, signal.unit),
            status: normalStatus(signal.status),
            scope: signal.scope ?? 'window',
            detail: signal.meaning,
            series: seriesName(signal),
        },
    };
}

function breaker(circuit: string, parts: OpsSignal[]): SignalItem {
    const state = parts.find((p) => p.name === 'circuit_state');
    const failures = parts.find((p) => p.name === 'circuit_consecutive_failures');
    const failed = typeof failures?.value === 'number' ? failures.value : null;
    const opensAt = /opens at (\d+)/.exec(failures?.meaning ?? '')?.[1];
    const scope = state?.meaning && / of \d+ /.test(state.meaning) ? `${state.meaning} ` : '';
    const tally = failed === null
        ? ''
        : `${count(failed, 'consecutive failures')}${opensAt ? `; opens at ${opensAt}` : ''}.`;
    return {
        key: `circuit:${circuit}`,
        title: CIRCUITS[circuit] ?? humanize(circuit),
        qualifier: null,
        // An alert can carry the failure count without the state; the count is then the figure.
        value: state
            ? formatSignalValue(state.name, state.value, state.unit)
            : failed === null ? '—' : count(failed, 'failures'),
        status: parts.map((p) => normalStatus(p.status)).reduce(worst, 'unknown'),
        scope: 'process',
        detail: `${scope}${tally}`.trim() || (state?.meaning ?? ''),
        series: parts.map(seriesName).join('  '),
    };
}

const STAGE_PART: Record<string, string> = {
    rag_stage_fire_rate: 'runs',
    rag_stage_productive_rate: 'found something',
    rag_stage_degraded_rate: 'degraded',
};

function stage(name: string, parts: OpsSignal[]): SignalItem {
    const ordered = Object.keys(STAGE_PART)
        .map((series) => parts.find((p) => p.name === series))
        .filter((p): p is OpsSignal => Boolean(p));
    const fire = ordered[0];
    const off = fire !== undefined && fire.value === null && normalStatus(fire.status) === 'informational';
    return {
        key: `stage:${name}`,
        title: humanize(name),
        qualifier: null,
        value: off ? 'Off' : fire ? formatSignalValue(fire.name, fire.value, fire.unit) : '—',
        status: ordered.map((p) => normalStatus(p.status)).reduce(worst, 'unknown'),
        scope: 'window',
        detail: off && fire
            ? fire.meaning
            : ordered.map((p) => `${STAGE_PART[p.name]} ${formatSignalValue(p.name, p.value, p.unit)}`).join(' · '),
        series: ordered.map(seriesName).join('  '),
    };
}

export function groupSignals(signals: OpsSignal[]): SignalGroup[] {
    const items = new Map<GroupId, SignalItem[]>();
    const add = (group: GroupId, item: SignalItem) => items.set(group, [...(items.get(group) ?? []), item]);
    const circuits = new Map<string, OpsSignal[]>();
    const stages = new Map<string, OpsSignal[]>();

    for (const signal of signals) {
        const labels = labelsOf(signal);
        if (signal.name.startsWith('circuit_') && labels.circuit) {
            circuits.set(labels.circuit, [...(circuits.get(labels.circuit) ?? []), signal]);
        } else if (signal.name.startsWith('rag_stage_') && labels.stage) {
            stages.set(labels.stage, [...(stages.get(labels.stage) ?? []), signal]);
        } else {
            const { group, item } = single(signal);
            add(group, item);
        }
    }
    for (const [circuit, parts] of circuits) add('breakers', breaker(circuit, parts));
    for (const [name, parts] of stages) add('stages', stage(name, parts));

    return GROUPS
        .filter((group) => items.has(group.id))
        .map((group) => {
            const members = [...(items.get(group.id) ?? [])].sort((a, b) => RANK[a.status] - RANK[b.status]);
            return {
                ...group,
                items: members,
                attention: members.filter((item) => item.status === 'warning' || item.status === 'critical').length,
            };
        });
}

// Mirrors the server: the worst judged signal, unknown only when nothing could be judged.
export function overallLabel(status: SignalStatus, alerts: number, unjudged = 0): string {
    if (alerts > 0) return `${alerts} ${alerts === 1 ? 'signal needs' : 'signals need'} attention`;
    if (status === 'unknown') return 'Not enough traffic to judge yet';
    if (status === 'ok') return unjudged > 0 ? `All judged signals normal · ${unjudged} not judged yet` : 'All signals normal';
    return statusLabel(status);
}

export function unjudgedCount(signals: OpsSignal[]): number {
    return groupSignals(signals).flatMap((group) => group.items).filter((item) => item.status === 'unknown').length;
}

const SCOPE_NOTE: Record<string, string> = {
    process: 'this API process',
    platform: 'now, every process',
    window: 'chosen window',
};

export function groupScope(items: SignalItem[]): string {
    return [...new Set(items.map((item) => SCOPE_NOTE[item.scope] ?? item.scope))].join(' · ');
}
