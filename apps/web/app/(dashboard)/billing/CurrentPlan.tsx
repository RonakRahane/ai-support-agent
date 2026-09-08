'use client';

// Credit usage lives on the balance card, because packs can exceed the plan's own grant.

import { CreditCard, ExternalLink } from '../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import type { SubscriptionResponse } from '../../lib/api';
import { SOURCES_COUNTED, STORAGE_COUNTED, formatBytes, planStatus } from '../../features/billing/plan';
import { PORTAL } from '../../features/billing/useBilling';
import { UsageMeter } from './UsageMeter';

export function CurrentPlan({
    subscription,
    busyPlan,
    onOpenPortal,
}: {
    subscription: SubscriptionResponse;
    busyPlan: string | null;
    onOpenPortal: () => void;
}) {
    const status = planStatus(subscription.subscription.status);
    const { billing_enabled: enabled } = subscription;

    return (
        <Card>
            <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                    <div className="flex items-center gap-2">
                        <h2 className="text-[16px] sm:text-lg font-semibold">{subscription.plan.name}</h2>
                        <Badge tone={status.tone}>{status.label}</Badge>
                    </div>
                    <p className="mt-1 text-sm text-muted">
                        {subscription.plan.price_usd_month > 0
                            ? `$${subscription.plan.price_usd_month}/month`
                            : 'No charge'}
                        {subscription.subscription.current_period_end &&
                            ` · renews ${new Date(
                                subscription.subscription.current_period_end,
                            ).toLocaleDateString()}`}
                    </p>
                    {subscription.subscription.cancel_at_period_end && (
                        <p className="mt-1 text-xs text-warning">
                            Cancels at the end of the current period.
                        </p>
                    )}
                </div>

                {/* Polar's portal needs an existing billing account, so it is hidden when status is none. */}
                {enabled && subscription.subscription.status !== 'none' && (
                    <Button
                        onClick={onOpenPortal}
                        loading={busyPlan === PORTAL}
                        icon={<CreditCard className="h-4 w-4" />}
                    >
                        Invoices and payment method
                        <ExternalLink className="h-3 w-3 opacity-60" aria-hidden />
                    </Button>
                )}
            </div>

            {enabled && (
                <div className="mt-5">
                    <UsageMeter label="Knowledge sources" usage={subscription.usage.documents} kind="sources" />
                    <p className="mt-1.5 text-[11px] text-muted">{SOURCES_COUNTED}</p>
                    {subscription.usage.storage && (
                        <div className="mt-4">
                            <UsageMeter label="Knowledge storage" usage={subscription.usage.storage} kind="storage" format={formatBytes} />
                            <p className="mt-1.5 text-[11px] text-muted">{STORAGE_COUNTED}</p>
                        </div>
                    )}
                </div>
            )}
        </Card>
    );
}
