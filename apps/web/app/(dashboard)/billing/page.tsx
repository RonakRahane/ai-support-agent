'use client';

import { AlertTriangle } from '../../components/glyphs';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { useBilling } from '../../features/billing/useBilling';
import { CreditSection } from './CreditSection';
import { CurrentPlan } from './CurrentPlan';
import { PlanCard } from './PlanCard';
import { StaleNotice } from '../../components/StaleNotice';

export default function BillingPage() {
    const {
        subscription,
        balance,
        balanceError,
        plans,
        loading,
        busyPlan,
        error,
        upgrade,
        topUp,
        openPortal,
        reload,
        freshness,
    } = useBilling();

    const metered = Boolean(balance?.billing_enabled);
    const currentSlug = subscription?.subscription.plan_slug ?? 'free';

    return (
        <div className="flex h-full flex-col">
            <div className="mx-auto w-full max-w-[1400px] flex-1 space-y-4 sm:space-y-6 px-4 pb-12 pt-6 md:px-8">
                {error && (
                    <ErrorState
                        icon={<AlertTriangle className="h-4 w-4" />}
                        message={error}
                        onRetry={subscription ? undefined : () => void reload()}
                        retrying={loading}
                    />
                )}

                <StaleNotice freshness={freshness} />

                {loading ? (
                    <Loading />
                ) : subscription ? (
                    <>
                        <CreditSection
                            balance={balance}
                            error={balanceError}
                            busyPlan={busyPlan}
                            onBuy={topUp}
                            onRetry={() => void reload()}
                        />

                        <CurrentPlan
                            subscription={subscription}
                            busyPlan={busyPlan}
                            onOpenPortal={openPortal}
                        />

                        <section className="space-y-3">
                            <h2 className="text-sm font-semibold">Plans</h2>
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
                                {plans.map((plan) => (
                                    <PlanCard
                                        key={plan.slug}
                                        plan={plan}
                                        isCurrent={plan.slug === currentSlug}
                                        busy={busyPlan === plan.slug}
                                        disabled={busyPlan !== null}
                                        purchasable={metered}
                                        onSelect={() => upgrade(plan.slug)}
                                    />
                                ))}
                            </div>
                        </section>
                    </>
                ) : null}
            </div>
        </div>
    );
}
