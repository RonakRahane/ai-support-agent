'use client';

// Rows are run metadata only, never the customer's message or the agent's answer.

import { useEffect, useRef, useState } from 'react';
import { AlertTriangle, RotateCw } from '../../components/glyphs';

import { Badge } from '@repo/ui/badge';
import { Button } from '@repo/ui/button';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { errorMessage, type FleetRun } from '../../lib/api';
import { outcomeLabel } from '../../lib/chartColors';
import { usd } from '../../lib/money';
import { useApi } from '../../lib/useApi';
import { createLatestGuard } from '../testing/latest';

const OUTCOMES = ['', 'answered', 'clarified', 'escalated', 'blocked', 'quota_exceeded', 'greeted'] as const;

function tone(outcome: string | null): 'success' | 'warning' | 'danger' | 'neutral' {
    if (outcome === 'answered') return 'success';
    if (outcome === 'clarified') return 'warning';
    if (outcome === 'escalated' || outcome === 'blocked' || outcome === 'quota_exceeded') return 'danger';
    return 'neutral';
}

// Only drafted answers are checked; older rows also marked clarifications and hand-offs as passed.
function verification(run: FleetRun): 'passed' | 'rejected' | null {
    if (run.verification_passed === false) return 'rejected';
    return run.verification_passed === true && run.outcome === 'answered' ? 'passed' : null;
}

function when(iso: string): string {
    const at = new Date(iso);
    return Number.isNaN(at.getTime()) ? iso : at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
        + ' · ' + at.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

function seconds(ms: number): string {
    return `${(ms / 1000).toFixed(1)}s`;
}

export function FleetRuns() {
    const api = useApi();
    const [runs, setRuns] = useState<FleetRun[] | null>(null);
    const [outcome, setOutcome] = useState<string>('');
    const [error, setError] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);

    const guard = useRef(createLatestGuard()).current;
    const load = (filter = outcome, fresh = false) => {
        const current = guard.begin();
        setLoading(true);
        setError(null);
        api.getFleetRuns(50, filter || undefined, { fresh })
            .then((next) => { if (current()) setRuns(next); })
            .catch((err) => { if (current()) setError(errorMessage(err)); })
            .finally(() => { if (current()) setLoading(false); });
    };

    useEffect(() => { load(outcome); }, [outcome]); // eslint-disable-line react-hooks/exhaustive-deps

    return (
        <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                    {OUTCOMES.map((o) => (
                        <button
                            key={o || 'all'}
                            onClick={() => setOutcome(o)}
                            className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border transition-colors ${outcome === o
                                ? 'bg-surface-hover text-foreground border-subtle'
                                : 'bg-surface text-muted border-ghost hover:text-foreground'}`}
                        >
                            {o ? outcomeLabel(o) : 'All outcomes'}
                        </button>
                    ))}
                </div>
                <Button size="sm" onClick={() => load(outcome, true)} loading={loading} icon={<RotateCw size={13} />}>Refresh</Button>
            </div>

            {error ? <ErrorState icon={<AlertTriangle size={15} />} message={error} onRetry={() => load(outcome, true)} /> : null}
            {!error && runs === null ? <Loading size={18} pad="py-8" className="text-xs" /> : null}
            {!error && runs !== null && runs.length === 0 ? (
                <EmptyState title="No runs" description="No agent run has been recorded with this outcome." />
            ) : null}

            {runs && runs.length > 0 ? (
                <div className="overflow-x-auto">
                    <table className="w-full text-[11px]">
                        <thead>
                            <tr className="text-left text-muted border-b border-ghost">
                                <th className="py-1.5 pr-3 font-medium">When</th>
                                <th className="py-1.5 pr-3 font-medium">Agent</th>
                                <th className="py-1.5 pr-3 font-medium">Door</th>
                                <th className="py-1.5 pr-3 font-medium">Outcome</th>
                                <th className="py-1.5 pr-3 font-medium text-right">Took</th>
                                <th className="py-1.5 pr-3 font-medium text-right">Tools</th>
                                <th className="py-1.5 pr-3 font-medium text-right">Tokens</th>
                                <th className="py-1.5 pr-3 font-medium text-right">Cost</th>
                                <th className="py-1.5 pr-3 font-medium">Verified</th>
                                <th className="py-1.5 pr-3 font-medium">Model</th>
                                <th className="py-1.5 font-medium">Trace</th>
                            </tr>
                        </thead>
                        <tbody>
                            {runs.map((run) => (
                                <tr key={run.trace_id} className="border-b border-ghost last:border-0">
                                    <td className="py-1.5 pr-3 whitespace-nowrap text-muted">{when(run.created_at)}</td>
                                    <td className="py-1.5 pr-3 whitespace-nowrap">
                                        <span className="text-foreground">{run.agent_name ?? '—'}</span>
                                        <span className="ml-1.5 font-mono text-[10px] text-muted">{run.agent_id}</span>
                                    </td>
                                    <td className="py-1.5 pr-3 text-muted">{run.source ?? '—'}</td>
                                    <td className="py-1.5 pr-3"><Badge tone={tone(run.outcome)}>{run.outcome ? outcomeLabel(run.outcome) : run.status}</Badge></td>
                                    <td className="py-1.5 pr-3 text-right font-mono tabular-nums text-foreground">{seconds(run.wall_time_ms)}</td>
                                    <td className="py-1.5 pr-3 text-right font-mono tabular-nums text-muted">{run.tool_call_count}</td>
                                    <td className="py-1.5 pr-3 text-right font-mono tabular-nums text-muted">{(run.prompt_tokens + run.completion_tokens).toLocaleString()}</td>
                                    <td className="py-1.5 pr-3 text-right font-mono tabular-nums text-muted">{usd(run.total_cost_usd)}</td>
                                    <td className="py-1.5 pr-3">
                                        {verification(run) === null ? <span className="text-muted">—</span>
                                            : verification(run) === 'passed' ? <Badge tone="success">passed</Badge> : <Badge tone="danger">rejected</Badge>}
                                    </td>
                                    <td className="py-1.5 pr-3 font-mono text-[10px] text-muted whitespace-nowrap">{run.model ?? '—'}</td>
                                    <td className="py-1.5 font-mono text-[10px] text-muted">{run.trace_id}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            ) : null}
        </div>
    );
}
