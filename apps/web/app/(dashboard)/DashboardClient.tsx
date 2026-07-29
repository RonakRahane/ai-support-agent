'use client';

// Every figure comes from the server; nothing is computed in the browser.

import { useCallback, useEffect, useRef, useState } from 'react';
import { useAuth } from '@clerk/nextjs';
import { AlertTriangle, RefreshCw } from '../components/glyphs';
import { RANK_BLUE, RANK_ORANGE, outcomeColor, outcomeLabel, seriesColor } from '../lib/chartColors';
import { Composition } from '../components/charts/Composition';
import { RankedBars } from '../components/charts/RankedBars';
import { TimeSeries } from '../components/charts/TimeSeries';
import { handoffLabel } from '../features/testing/conversation';
import { Button } from '@repo/ui/button';
import { Panel } from '@repo/ui/card';
import { Chip } from '@repo/ui/chip';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { Stat, StatGrid } from '@repo/ui/stat';
import { useAgent } from '../components/layout/AgentContext';
import { errorMessage, type AnalyticsSnapshot, type DailyPoint } from '../lib/api';
import { DEFAULT_DAYS, metricTiles, n, pct, RANGES, rangeLabel } from '../features/analytics/scope';
import { createLatestGuard } from '../features/testing/latest';
import { PageHeader } from '../components/layout/PageHeader';
import { useApi } from '../lib/useApi';
import { StaleNotice } from '../components/StaleNotice';
import { useFreshness } from '../lib/useFreshness';
import { useLiveRefresh } from '../lib/useLiveRefresh';

export { RANGES, rangeLabel, n, pct };

export function useAnalytics(
    days: number,
    agentId: string | null,
    initial: AnalyticsSnapshot | null = null,
) {
    const { isLoaded } = useAuth();
    const api = useApi();
    const [data, setData] = useState<AnalyticsSnapshot | null>(initial);
    const [loading, setLoading] = useState(initial === null);
    const [error, setError] = useState<string | null>(null);
    const seeded = useRef(initial !== null);
    const { freshness, read, failed } = useFreshness(initial !== null);
    // Only the latest request may write: a slower, older response must not overwrite a later click.
    const guard = useRef(createLatestGuard()).current;
    const busy = useRef(false);
    const load = useCallback(async (fresh = false, background = false) => {
        if (!isLoaded) return;
        if (background && busy.current) return;
        const current = guard.begin();
        busy.current = true;
        if (!background) {
            setLoading(true);
            setError(null);
        }
        try {
            const snapshot = await api.getAnalytics(days, agentId, { fresh });
            if (!current()) return;
            setData(snapshot);
            setError(null);
            read();
        } catch (err) {
            if (!current()) return;
            if (background) {
                failed();
                return;
            }
            setError(errorMessage(err));
            setData(null);
        } finally {
            if (current()) {
                busy.current = false;
                setLoading(false);
            }
        }
    }, [api, isLoaded, days, agentId, guard, read, failed]);
    useEffect(() => {
        if (seeded.current) {
            // The server already rendered the first state, so skip only that first fetch.
            seeded.current = false;
            return;
        }
        void load();
    }, [load]);
    const reload = useCallback(() => load(true), [load]);
    useLiveRefresh(() => { void load(true, true); }, { watch: ['/api/v1/analytics'], poll: true });
    return { data, loading, error, reload, freshness };
}

export default function DashboardClient({ initial = null }: { initial?: AnalyticsSnapshot | null }) {
    const { agents } = useAgent();
    const [scope, setScope] = useState<string | null>(null);
    const [days, setDays] = useState(DEFAULT_DAYS);
    const { data, loading, error, reload, freshness } = useAnalytics(days, scope, initial);
    const scopeName = scope ? agents.find((a) => a.id === scope)?.name ?? 'Selected agent' : 'All agents';
    return (
        <>
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
                <PageHeader
                    title="Dashboard"
                    description={`${scopeName} · ${rangeLabel(days).toLowerCase()}${data ? ` · ${data.timezone} time` : ''}`}
                >
                    <Button onClick={reload} loading={loading} icon={<RefreshCw size={14} className="text-muted" />}>Refresh</Button>
                </PageHeader>
                <ScopeBar agents={agents} scope={scope} days={days} onScope={setScope} onDays={setDays} />
                {error && <ErrorBanner message={error} onRetry={() => void reload()} />}
                <StaleNotice freshness={freshness} />
                {loading && !data ? <Loading size={22} pad="py-24" /> : data ? <Report data={data} scope={scope} days={days} /> : null}
            </div>
        </>
    );
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
    return (
        <ErrorState
            icon={<AlertTriangle size={15} />}
            message={`Could not load this: ${message}.`}
            detail="Nothing is shown below rather than zeros, which would read as no traffic."
            onRetry={onRetry}
        />
    );
}

function Report({ data, scope, days }: { data: AnalyticsSnapshot; scope: string | null; days: number }) {
    const range = rangeLabel(days).toLowerCase();
    const escalated = data.escalated_runs ?? data.escalation_reasons.reduce((sum, e) => sum + e.count, 0);
    return (
        <div className="space-y-4 sm:space-y-6">
            <StatGrid columns={5}>
                {metricTiles(data).map((t) => (
                    <Stat key={t.label} label={t.label} value={t.value} note={t.note} className="p-5" />
                ))}
            </StatGrid>
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-4 sm:gap-6">
                <Panel title="Questions per day" meta={`${n(data.total_runs)} questions · ${range}`} className="lg:col-span-3" hint="Customer questions only: your own tests on the Testing tab are left out, Playground previews are counted.">
                    <DailyChart points={data.daily_usage} />
                </Panel>
                <Panel title="How questions ended" meta={`${n(data.total_runs)} questions`} className="lg:col-span-2" hint="Every question in the range, by what happened to it.">
                    <Composition
                        total={data.total_runs}
                        unit="questions"
                        empty="No questions in this range."
                        parts={data.outcome_breakdown.map((o) => ({ key: o.outcome, label: outcomeLabel(o.outcome), count: o.count, color: outcomeColor(o.outcome) }))}
                    />
                </Panel>
            </div>
            {/* The server ignores agent scope for this breakdown, so it shows only in the all-agents view. */}
            {scope === null && (
                <Panel title="By agent" meta={`${data.per_agent.length} ${data.per_agent.length === 1 ? 'agent' : 'agents'} · ${range}`} hint="The totals above, split by agent.">
                    <List unit="questions" total={data.total_runs} empty="No agent has answered a question in this range."
                        rows={data.per_agent.map((r, i) => ({
                            key: r.agent_name ?? 'Deleted agent', count: r.runs,
                            color: seriesColor(i),
                            trailing: `${pct(r.answer_rate)} answered`,
                        }))} />
                </Panel>
            )}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 sm:gap-6">
                <Panel title="Most asked questions" meta={`Top ${data.top_queries.length}`} hint="Grouped by exact wording, so two phrasings of a question are two rows.">
                    <List rows={data.top_queries.map((q) => ({ key: q.query, count: q.count, color: RANK_BLUE }))} unit="asks" empty="No questions recorded in this range." />
                </Panel>
                <Panel title="Why questions went to your team" meta={`${n(escalated)} handed over`} hint="The reason the agent gave each time it passed a question to a person.">
                    <List rows={data.escalation_reasons.map((e) => ({ key: handoffLabel(e.reason), count: e.count, color: RANK_ORANGE }))} unit="questions" empty="Nothing was handed to your team in this range." />
                </Panel>
            </div>
        </div>
    );
}
function ScopeBar({ agents, scope, days, onScope, onDays }: {
    agents: { id: string; name: string }[]; scope: string | null; days: number;
    onScope: (id: string | null) => void; onDays: (d: number) => void;
}) {
    return (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <div className="flex flex-wrap gap-1.5">
                <Chip active={scope === null} onClick={() => onScope(null)}>All agents</Chip>
                {agents.map((a) => <Chip key={a.id} active={scope === a.id} onClick={() => onScope(a.id)}>{a.name}</Chip>)}
            </div>
            <div className="h-4 w-px bg-ghost hidden sm:block" />
            <div className="flex flex-wrap gap-1.5">
                {RANGES.map((d) => <Chip key={d} active={days === d} onClick={() => onDays(d)}>{rangeLabel(d)}</Chip>)}
            </div>
        </div>
    );
}
export function DailyChart({ points }: { points: DailyPoint[] }) {
    return (
        <TimeSeries
            title="Questions per day"
            points={points}
            unit="questions"
            total={(p) => p.runs}
            series={[
                { key: 'answered', label: 'Answered', color: outcomeColor('answered'), value: (p) => p.answered },
                { key: 'escalated', label: 'Handed to your team', color: outcomeColor('escalated'), value: (p) => p.escalated },
                { key: 'other', label: 'Other replies', color: outcomeColor('clarified'), value: (p) => Math.max(0, p.runs - p.answered - p.escalated) },
            ]}
        />
    );
}

export function List({ rows, total, unit, empty }: {
    rows: { key: string; count: number; trailing?: string; color?: string }[]; total?: number; unit: string; empty: string;
}) {
    return <RankedBars rows={rows} total={total} unit={unit} empty={empty} />;
}
