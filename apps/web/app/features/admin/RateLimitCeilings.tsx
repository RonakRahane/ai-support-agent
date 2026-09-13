'use client';

// No per-merchant breakdown, which would reveal other merchants' volume; totals are per process.

import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle } from '../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import {
    errorMessage,
    type RateLimitCeiling,
    type RateLimitReport,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';

export function RateLimitCeilings() {
    const api = useApi();

    const [report, setReport] = useState<RateLimitReport | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    const load = useCallback(async (fresh = false) => {
        setLoading(true);
        setError(null);
        try {
            setReport(await api.getRateLimits({ fresh }));
        } catch (err) {
            setError(errorMessage(err));
            setReport(null);
        } finally {
            setLoading(false);
        }
    }, [api]);

    useEffect(() => { void load(); }, [load]);

    if (loading) return <Loading pad="py-10" />;
    if (!report) {
        return (
            <ErrorState
                variant="block"
                icon={<AlertTriangle size={15} />}
                message={error ?? 'The rate-limit configuration could not be read.'}
                onRetry={() => void load(true)}
            />
        );
    }

    return (
        <div className="space-y-4">
            <div className="flex items-center gap-2">
                <Badge tone={!report.enabled ? 'warning' : failingOpen(report) ? 'danger' : 'success'}>
                    {!report.enabled ? 'Disabled' : failingOpen(report) ? 'Failing open' : 'Enforcing'}
                </Badge>
                {report.enabled && failingOpen(report) && (
                    <span className="text-[11px] text-danger">
                        This process let a request through unmetered {Math.round(report.failed_open_seconds_ago ?? 0)} s ago: Redis was unreachable.
                    </span>
                )}
                <span className="text-[11px] text-muted">
                    {report.trusted_proxy_hops} trusted proxy hop
                    {report.trusted_proxy_hops === 1 ? '' : 's'}
                </span>
            </div>

            <CeilingTable classes={Object.entries(report.endpoint_classes ?? {})} />
            <ProcessTotals totals={Object.entries(report.process_totals ?? {})} />
        </div>
    );
}

// Mirrors the server's 15-minute window for the failing-open health signal.
const FAIL_OPEN_RECENT_SECONDS = 900;

function failingOpen(report: RateLimitReport): boolean {
    const ago = report.failed_open_seconds_ago;
    return typeof ago === 'number' && ago <= FAIL_OPEN_RECENT_SECONDS;
}

function CeilingTable({ classes }: { classes: [string, RateLimitCeiling[]][] }) {
    return (
        <div className="overflow-x-auto">
            <table className="w-full text-[13px] border border-ghost rounded-xl border-separate border-spacing-0">
                <thead>
                    <tr className="text-[11px] uppercase tracking-tight text-muted">
                        <th className="text-left font-medium px-4 py-2 border-b border-ghost">Endpoint class</th>
                        <th className="text-left font-medium px-4 py-2 border-b border-ghost">Keyed on</th>
                        <th className="text-right font-medium px-4 py-2 border-b border-ghost">Burst</th>
                        <th className="text-right font-medium px-4 py-2 border-b border-ghost">Per minute</th>
                    </tr>
                </thead>
                <tbody>
                    {classes.flatMap(([name, ceilings]) =>
                        ceilings.map((ceiling, index) => (
                            <tr key={`${name}-${ceiling.dimension}`}>
                                <td className="px-4 py-2 border-b border-ghost text-foreground font-medium">
                                    {index === 0 ? name : ''}
                                </td>
                                <td className="px-4 py-2 border-b border-ghost text-muted">
                                    {ceiling.dimension}
                                    {ceiling.plan_scaled && <span className="ml-1.5 text-[10px]">plan-scaled</span>}
                                </td>
                                <td className="px-4 py-2 border-b border-ghost text-right tabular-nums">{ceiling.burst}</td>
                                <td className="px-4 py-2 border-b border-ghost text-right tabular-nums">{ceiling.per_minute}</td>
                            </tr>
                        )),
                    )}
                </tbody>
            </table>
        </div>
    );
}

function ProcessTotals({ totals }: { totals: [string, number][] }) {
    if (totals.length === 0) return null;
    return (
        <div>
            <h3 className="text-[11px] font-medium uppercase tracking-tight text-muted mb-2">
                This worker&apos;s totals
            </h3>
            <dl className="flex flex-wrap gap-x-6 gap-y-1 text-[13px]">
                {totals.map(([label, value]) => (
                    <div key={label} className="flex items-baseline gap-1.5">
                        <dt className="text-muted">{label}</dt>
                        <dd className="text-foreground font-medium tabular-nums">{value}</dd>
                    </div>
                ))}
            </dl>
            <p className="text-[11px] text-muted mt-2 leading-relaxed">
                Counted in this server process only. With more than one replica, these are not
                platform totals.
            </p>
        </div>
    );
}
