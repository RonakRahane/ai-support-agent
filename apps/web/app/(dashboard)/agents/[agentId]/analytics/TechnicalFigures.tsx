'use client';

import { Skeleton } from '@repo/ui/skeleton';
import { Stat, StatGrid } from '@repo/ui/stat';
import { useAnalytics } from '../../../DashboardClient';
import { technicalTiles } from '../../../../features/analytics/scope';

const DAYS = 30;

export function TechnicalFigures({ agentId }: { agentId: string }) {
    const { data, loading, error, reload } = useAnalytics(DAYS, agentId);

    if (error) {
        return (
            <p className="text-[12px] text-muted">
                The figures for how the agent ran could not be loaded: {error}{' '}
                <button type="button" onClick={() => void reload()} className="font-medium text-foreground underline underline-offset-2">
                    Try again
                </button>
            </p>
        );
    }

    return (
        <section aria-label="Technical figures" className="space-y-3">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                <p className="whitespace-nowrap text-[11px] font-medium uppercase tracking-[0.08em] text-muted">Last {DAYS} days</p>
                <p className="text-[12px] text-muted">Customer questions to this agent, not your tests</p>
            </div>
            <StatGrid columns={4}>
                {loading || !data
                    ? [0, 1, 2, 3].map((i) => (
                        <div key={i} className="rounded-xl border bg-card p-4 space-y-2">
                            <Skeleton width="60%" height={10} />
                            <Skeleton width="40%" height={22} />
                        </div>
                    ))
                    : technicalTiles(data).map((t) => (
                        <Stat key={t.label} label={t.label} value={t.value} note={t.note} className="p-4" />
                    ))}
            </StatGrid>
        </section>
    );
}
