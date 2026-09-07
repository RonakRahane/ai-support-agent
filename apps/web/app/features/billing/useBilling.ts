'use client';

import { useCallback, useEffect, useState } from 'react';
import {
    errorMessage,
    type CreditBalance,
    type Plan,
    type SubscriptionResponse,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useFreshness } from '../../lib/useFreshness';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

export const PORTAL = 'portal';

export function useBilling() {
    const api = useApi();

    const [subscription, setSubscription] = useState<SubscriptionResponse | null>(null);
    const [balance, setBalance] = useState<CreditBalance | null>(null);
    const [plans, setPlans] = useState<Plan[]>([]);
    const [loading, setLoading] = useState(true);
    const [busyPlan, setBusyPlan] = useState<string | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [balanceError, setBalanceError] = useState<string | null>(null);
    const { freshness, read, failed } = useFreshness();

    const load = useCallback(async (background = false) => {
        try {
            if (!background) {
                setLoading(true);
                setError(null);
                setBalanceError(null);
            }
            const [sub, planList, credits] = await Promise.all([
                api.getSubscription({ fresh: background }),
                api.listPlans(),
                api.getCreditBalance({ fresh: background }).catch((err: unknown) => {
                    if (background) throw err;
                    setBalanceError(errorMessage(err));
                    return null;
                }),
            ]);
            setSubscription(sub);
            setPlans(planList.plans);
            setBalance(credits);
            read();
            if (background) {
                setError(null);
                setBalanceError(null);
            }
        } catch (err) {
            if (background) failed();
            else setError(errorMessage(err));
        } finally {
            if (!background) setLoading(false);
        }
    }, [api, read, failed]);

    useEffect(() => {
        void load();
    }, [load]);
    useLiveRefresh(() => { void load(true); }, { watch: ['/api/v1/billing', '/api/v1/credits'], poll: true });

    const leaveFor = async (key: string, open: () => Promise<string>) => {
        try {
            setBusyPlan(key);
            setError(null);
            window.location.href = await open();
        } catch (err) {
            setError(errorMessage(err));
            setBusyPlan(null);
        }
    };

    return {
        subscription,
        balance,
        plans,
        loading,
        busyPlan,
        error,
        balanceError,
        freshness,
        reload: () => load(),
        // The plan switched in place; Polar's webhook lands later, so re-read once after 4 s, past the cache.
        upgrade: async (planSlug: string) => {
            try {
                setBusyPlan(planSlug);
                setError(null);
                const result = await api.createCheckout(planSlug);
                if (result.changed) {
                    await load();
                    window.setTimeout(() => { void load(true); }, 4000);
                    setBusyPlan(null);
                    return;
                }
                window.location.href = result.checkout_url;
            } catch (err) {
                setError(errorMessage(err));
                setBusyPlan(null);
            }
        },
        // Credits are granted by Polar's webhook once payment settles, never from here.
        topUp: (packSlug: string) =>
            leaveFor(packSlug, async () => (await api.createTopUpCheckout(packSlug)).checkout_url),
        openPortal: () =>
            leaveFor(PORTAL, async () => (await api.openBillingPortal()).portal_url),
    };
}
