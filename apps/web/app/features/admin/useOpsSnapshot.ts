'use client';

// Refresh skips the read cache.
// Only the newest read is shown, so a slow answer for an old window never replaces a newer one.

import { useCallback, useEffect, useRef, useState } from 'react';
import { errorMessage, type OpsSnapshot } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { createLatestGuard } from '../testing/latest';

export function useOpsSnapshot(windowMinutes: string) {
    const api = useApi();
    const [snapshot, setSnapshot] = useState<OpsSnapshot | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    const guard = useRef(createLatestGuard()).current;
    const load = useCallback(async (fresh = false) => {
        const current = guard.begin();
        setLoading(true);
        setError(null);
        try {
            const next = await api.getOpsSnapshot(Number(windowMinutes), { fresh });
            if (current()) setSnapshot(next);
        } catch (err) {
            if (!current()) return;
            setError(errorMessage(err));
            setSnapshot(null);
        } finally {
            if (current()) setLoading(false);
        }
    }, [api, windowMinutes, guard]);

    useEffect(() => { void load(); }, [load]);

    return { snapshot, loading, error, refresh: () => void load(true) };
}
