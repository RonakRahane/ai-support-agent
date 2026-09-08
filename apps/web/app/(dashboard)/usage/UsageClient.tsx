'use client';

// Plan quotas (credit month, UTC) and the runs chart (chosen range) are kept visibly apart
// because they cover different periods.

import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '@clerk/nextjs';
import { CreditCard, ExternalLink, Info } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Card, Panel } from '@repo/ui/card';
import { Chip } from '@repo/ui/chip';
import { Meter } from '@repo/ui/meter';
import { Skeleton } from '@repo/ui/skeleton';
import { Loading } from '@repo/ui/spinner';
import { Stat } from '@repo/ui/stat';
import { ApiError, errorMessage, type AnalyticsSnapshot, type SubscriptionResponse, type UsageBlock } from '../../lib/api';
import { DailyChart, ErrorBanner, RANGES, rangeLabel, n, useAnalytics } from '../DashboardClient';
import { SOURCES_COUNTED, STORAGE_COUNTED, formatBytes, meterState, quotaNote, type QuotaKind } from '../../features/billing/plan';
import { creditMonth, resetLabel } from '../../features/billing/credits';
import { PageHeader } from '../../components/layout/PageHeader';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

function useSubscription() {
    const { isLoaded } = useAuth();
    const api = useApi();
    const [sub, setSub] = useState<SubscriptionResponse | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [unavailable, setUnavailable] = useState(false);
    const [portalBusy, setPortalBusy] = useState(false);

    const load = useCallback(async (background = false) => {
        if (!isLoaded) return;
        if (!background) {
            setLoading(true);
            setError(null);
            setUnavailable(false);
        }
        try {
            setSub(await api.getSubscription({ fresh: background }));
            setError(null);
            setUnavailable(false);
        } catch (err) {
            if (background) return;
            if (err instanceof ApiError && err.isUnavailable) setUnavailable(true);
            else setError(errorMessage(err));
            setSub(null);
        } finally {
            if (!background) setLoading(false);
        }
    }, [api, isLoaded]);

    useEffect(() => { void load(); }, [load]);
    useLiveRefresh(() => { void load(true); }, { watch: ['/api/v1/billing'], poll: true });

    const openPortal = useCallback(async () => {
        setPortalBusy(true);
        setError(null);
        try {
            const { portal_url } = await api.openBillingPortal();
            window.location.href = portal_url;
        } catch (err) {
            setError(errorMessage(err));
            setPortalBusy(false);
        }
    }, [api]);

    return { sub, loading, error, unavailable, openPortal, portalBusy, reload: () => load() };
}

// Must equal SEED_DAYS in usage/page.tsx.
export const USAGE_DEFAULT_DAYS = 30;

export default function UsageClient({ initial = null }: { initial?: AnalyticsSnapshot | null }) {
    const [days, setDays] = useState(USAGE_DEFAULT_DAYS);
    const { sub, loading, error, unavailable, openPortal, portalBusy, reload } = useSubscription();
    const analytics = useAnalytics(days, null, initial);

    return (
        <>
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
                <PageHeader
                    title="Usage"
                    description="What your plan includes and how much of it this month has used, across every agent."
                >
                    {sub?.billing_enabled && (
                        <Button onClick={openPortal} loading={portalBusy} icon={<ExternalLink size={14} className="text-muted" />}>
                            Manage billing
                        </Button>
                    )}
                </PageHeader>

                {error && <ErrorBanner message={error} onRetry={() => void reload()} />}
                {/* Billing off counts as unavailable: nothing is metered, so the meters would be wrong. */}
                {(unavailable || (sub && !sub.billing_enabled)) && (
                    <Card className="flex items-start gap-2 p-3.5 text-[13px] text-muted">
                        <Info size={15} className="mt-0.5 shrink-0" />
                        <span>
                            {unavailable ? 'Billing is not set up' : 'Billing is turned off'}, so nothing is metered
                            and there is no allowance to show. The chart below still shows real usage.
                        </span>
                    </Card>
                )}

                {loading ? <PlanSkeleton /> : sub && sub.billing_enabled ? <PlanSummary sub={sub} /> : null}

                <Panel title={`Questions per day · ${rangeLabel(days).toLowerCase()}`} hint="Customer questions over the range you pick below, which is separate from the credit month.">
                    <div className="flex flex-wrap gap-1.5 mb-5">
                        {RANGES.map((d) => (
                            <Chip key={d} active={days === d} onClick={() => setDays(d)}>{rangeLabel(d)}</Chip>
                        ))}
                    </div>
                    {analytics.error ? <ErrorBanner message={analytics.error} onRetry={() => void analytics.reload()} />
                        : analytics.loading && !analytics.data ? <Loading />
                        : analytics.data ? (
                            <>
                                <DailyChart points={analytics.data.daily_usage} />
                                <p className="text-[11px] text-muted mt-2">
                                    {n(analytics.data.total_runs)} runs across {n(analytics.data.total_conversations)} conversations in this range.
                                </p>
                            </>
                        ) : null}
                </Panel>
            </div>
        </>
    );
}

function PlanSkeleton() {
    return (
        <div className="space-y-4 sm:space-y-6">
            <Card className="space-y-2"><Skeleton width="30%" height={14} /><Skeleton width="45%" height={10} /></Card>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {[0, 1].map((i) => (
                    <Card key={i} className="space-y-3">
                        <Skeleton width="55%" height={10} /><Skeleton width="35%" height={26} /><Skeleton height={6} rounded="rounded-full" />
                    </Card>
                ))}
            </div>
        </div>
    );
}

function PlanSummary({ sub }: { sub: SubscriptionResponse }) {
    const { plan, subscription, usage, period } = sub;
    return (
        <div className="space-y-4 sm:space-y-6">
            <Card className="flex flex-wrap items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                    <CreditCard size={16} className="text-muted mt-1 shrink-0" />
                    <div>
                        <p className="text-[14px] font-medium text-foreground">{plan.name}</p>
                        <p className="text-[13px] text-muted mt-0.5">
                            ${plan.price_usd_month}/month · {subscription.status}
                            {period ? ` · credits for ${creditMonth(period)}${resetLabel(period) ? `, renewing ${resetLabel(period)}` : ''}` : ''}
                        </p>
                        {subscription.cancel_at_period_end && (
                            <p className="text-[12px] text-warning mt-1.5">
                                This plan is set to cancel at the end of the current period
                                {subscription.current_period_end ? ` (${subscription.current_period_end.slice(0, 10)})` : ''}.
                            </p>
                        )}
                    </div>
                </div>
                <div className="text-[11px] text-muted text-right leading-relaxed">
                    <p>{plan.limits.stores === 0 ? 'No connected stores' : `${plan.limits.stores} connected store${plan.limits.stores === 1 ? '' : 's'}`}</p>
                    <p>{plan.limits.trace_retention_days} days of trace history</p>
                </div>
            </Card>

            <div className={`grid grid-cols-1 md:grid-cols-2 gap-4 ${usage.storage ? 'lg:grid-cols-3' : ''}`}>
                <Quota label="Credits used this month" block={usage.conversations} kind="credits" />
                <Quota label="Knowledge sources" block={usage.documents} kind="sources" hint={SOURCES_COUNTED} />
                {usage.storage && (
                    <Quota label="Knowledge storage" block={usage.storage} kind="storage" hint={STORAGE_COUNTED} format={formatBytes} />
                )}
            </div>
        </div>
    );
}

function Quota({ label, block, kind, hint, format = n }: {
    label: string; block: UsageBlock; kind: QuotaKind; hint?: string; format?: (value: number) => string;
}) {
    const state = meterState(block);
    return (
        <Stat
            label={label}
            value={
                <>
                    {format(block.used)}
                    <span className="text-muted text-[14px] font-normal"> / {block.unlimited ? 'unlimited' : format(block.limit)}</span>
                </>
            }
        >
            {!block.unlimited && (
                <>
                    <Meter
                        className="mt-4"
                        percent={state.percent}
                        tone={state.tone}
                        label={`${label}: ${state.percent.toFixed(1)}% used`}
                    />
                    <p className={`text-[12px] mt-2.5 ${
                        state.exhausted ? 'text-danger' : state.warning ? 'text-warning' : 'text-muted'
                    }`}>
                        {quotaNote(kind, block)}
                    </p>
                </>
            )}
            {block.unlimited && <p className="text-[12px] text-muted mt-4">{quotaNote(kind, block)}</p>}
            {hint && <p className="text-[11px] text-muted mt-1.5">{hint}</p>}
        </Stat>
    );
}
