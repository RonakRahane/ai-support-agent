'use client';

import { useCallback, useEffect, useState } from 'react';
import type { UsageBlock } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

// Polled as well as watched: a website's size is only known once it has been crawled and indexed.
export function useKnowledgeStorage(): UsageBlock | null {
    const api = useApi();
    const [usage, setUsage] = useState<UsageBlock | null>(null);

    const load = useCallback(async (fresh: boolean) => {
        try {
            const subscription = await api.getSubscription({ fresh });
            setUsage(subscription.usage.storage ?? null);
        } catch {
            // A failed read keeps what is drawn; the Billing page is where read failures are reported.
        }
    }, [api]);

    useEffect(() => {
        void load(false);
    }, [load]);

    useLiveRefresh(() => {
        void load(true);
    }, { watch: ['/api/v1/documents', '/api/v1/qa'], poll: true });

    return usage;
}
