'use client';

import { useCallback, useEffect, useState } from 'react';

import {
    errorMessage,
    type CreditLedgerEntry,
    type CreditUsageResponse,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useFreshness } from '../../lib/useFreshness';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

export const HISTORY_ROWS = 25;

export const BURN_DAYS = 30;

export function useCreditHistory(enabled: boolean) {
    const api = useApi();

    const [entries, setEntries] = useState<CreditLedgerEntry[] | null>(null);
    const [usage, setUsage] = useState<CreditUsageResponse | null>(null);
    const [error, setError] = useState<string | null>(null);
    const { freshness, read, failed } = useFreshness();

    const load = useCallback(async (background = false) => {
        if (!enabled) return;
        try {
            if (!background) setError(null);
            const [ledger, series] = await Promise.all([
                api.getCreditLedger(HISTORY_ROWS, { fresh: background }),
                api.getCreditUsage(BURN_DAYS, { fresh: background }),
            ]);
            setEntries(ledger.entries);
            setUsage(series);
            setError(null);
            read();
        } catch (err) {
            if (background) failed();
            else setError(errorMessage(err));
        }
    }, [api, enabled, read, failed]);

    useEffect(() => {
        void load();
    }, [load]);
    useLiveRefresh(() => { void load(true); }, { watch: ['/api/v1/credits'], poll: true });

    return { entries, usage, error, freshness, reload: () => load() };
}
