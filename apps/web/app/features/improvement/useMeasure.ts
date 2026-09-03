'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

import { errorMessage, type ImprovementMeasure } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useFreshness } from '../../lib/useFreshness';
import { useLiveRefresh } from '../../lib/useLiveRefresh';
import { createLatestGuard } from '../testing/latest';

export function useMeasure(agentId: string) {
    const api = useApi();
    const [data, setData] = useState<ImprovementMeasure | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const guard = useRef(createLatestGuard()).current;
    const busy = useRef(false);
    const { freshness, read, failed } = useFreshness();

    const load = useCallback(async ({ fresh = false, background = false } = {}) => {
        if (!agentId) return;
        if (background && busy.current) return;
        const current = guard.begin();
        busy.current = true;
        if (!background) {
            setLoading(true);
            setError(null);
        }
        try {
            const next = await api.getImprovementMeasure(agentId, { fresh });
            if (!current()) return;
            setData(next);
            setError(null);
            read();
        } catch (err) {
            if (!current()) return;
            if (background) {
                failed();
                return;
            }
            setError(errorMessage(err));
            setData(null);
        } finally {
            if (current()) {
                busy.current = false;
                setLoading(false);
            }
        }
    }, [api, agentId, guard, read, failed]);

    useEffect(() => { void load(); }, [load]);
    useLiveRefresh(() => { void load({ fresh: true, background: true }); }, { poll: true });

    const reload = useCallback(() => { void load({ fresh: true }); }, [load]);
    return { data, loading, error, reload, freshness };
}
