'use client';

// No per-merchant breakdown, which would reveal other merchants' volume.

import { useState } from 'react';
import { AlertTriangle, RefreshCw } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { Select } from '@repo/ui/field';
import type { OpsProcess, OpsSignal } from '../../lib/api';
import { HealthVolume } from './HealthVolume';
import { DOT, Section, SignalCards, Signals } from './SignalCards';
import { formatSignalValue, groupSignals, normalStatus, overallLabel, unjudgedCount, type SignalStatus } from './signals';
import { useOpsSnapshot } from './useOpsSnapshot';

const WINDOWS = [
    { value: '15', label: 'Last 15 minutes' },
    { value: '60', label: 'Last hour' },
    { value: '360', label: 'Last 6 hours' },
    { value: '1440', label: 'Last 24 hours' },
];

// Hidden from the list but still raised in alerts and reported by /health.
const WATCHED_ELSEWHERE = new Set([
    'database_up',
    'database_probe_ms',
    'redis_up',
    'redis_probe_ms',
    'db_pool_saturation',
    'db_pool_in_use',
]);

const WHERE_THE_PROBES_WENT = (
    <>
        Database, Redis and pool probes appear here only when they alert. Point your uptime monitor at{' '}
        <code className="font-mono text-[11px]">/health</code>: it answers 503 when Postgres is unreachable and
        reports Redis as degraded.
    </>
);

export function PlatformHealth() {
    const [windowMinutes, setWindowMinutes] = useState('60');
    const { snapshot, loading, error, refresh } = useOpsSnapshot(windowMinutes);

    if (loading && !snapshot) return <Loading pad="py-12" />;
    if (!snapshot) {
        return (
            <ErrorState
                variant="block"
                icon={<AlertTriangle size={15} />}
                message={error ?? 'The health snapshot could not be read.'}
                onRetry={refresh}
            />
        );
    }

    const alerts = groupSignals(snapshot.alerts).flatMap((group) => group.items);
    const listed = snapshot.signals.filter((signal: OpsSignal) => !WATCHED_ELSEWHERE.has(signal.name));
    const missing = snapshot.missing ?? [];

    return (
        <div className="space-y-6">
            <Toolbar
                windowMinutes={windowMinutes}
                onWindowChange={setWindowMinutes}
                onRefresh={refresh}
                loading={loading}
                status={normalStatus(snapshot.status)}
                alerts={alerts.length}
                unjudged={unjudgedCount(snapshot.signals)}
                generatedAt={snapshot.generated_at}
                process={snapshot.process}
            />

            {error && <ErrorState icon={<AlertTriangle size={15} />} message={error} />}
            {missing.length > 0 && (
                <ErrorState
                    icon={<AlertTriangle size={15} />}
                    message={`Some figures could not be read (${missing.join(', ')}), so their signals are left out of this snapshot.`}
                />
            )}

            {alerts.length > 0 && (
                <Section title="Needs attention" meta={`${alerts.length} alerting`} urgent>
                    <SignalCards items={alerts} />
                </Section>
            )}

            <HealthVolume runs={snapshot.detail.runs ?? {}} />

            <Signals groups={groupSignals(listed)} footnote={WHERE_THE_PROBES_WENT} />
        </div>
    );
}

function Toolbar({ windowMinutes, onWindowChange, onRefresh, loading, status, alerts, unjudged, generatedAt, process }: {
    windowMinutes: string;
    onWindowChange: (value: string) => void;
    onRefresh: () => void;
    loading: boolean;
    status: SignalStatus;
    alerts: number;
    unjudged: number;
    generatedAt: string | null;
    process?: OpsProcess;
}) {
    const windowLabel = WINDOWS.find((w) => w.value === windowMinutes)?.label.toLowerCase() ?? '';
    return (
        <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-3">
                <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${DOT[alerts > 0 && status === 'ok' ? 'warning' : status]}`} aria-hidden />
                <div className="min-w-0">
                    <p className="text-[14px] font-medium text-foreground">{overallLabel(status, alerts, unjudged)}</p>
                    {generatedAt && (
                        <p className="text-[12px] text-muted">
                            Updated {new Date(generatedAt).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', second: '2-digit' })}
                            {windowLabel ? ` · ${windowLabel}` : ''}
                            {process ? ` · process ${process.id}, up ${formatSignalValue('uptime', process.uptime_seconds, 'seconds')}` : ''}
                        </p>
                    )}
                </div>
            </div>
            <div className="flex items-center gap-2">
                <Select
                    aria-label="Window"
                    value={windowMinutes}
                    onChange={(e) => onWindowChange(e.target.value)}
                    options={WINDOWS}
                    className="w-44"
                />
                <Button variant="secondary" icon={<RefreshCw size={14} />} onClick={onRefresh} loading={loading}>
                    Refresh
                </Button>
            </div>
        </div>
    );
}
