'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

import { errorMessage, type WidgetKeyState } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';
import { createLatestGuard } from '../testing/latest';

export function useWidgetKey(agentId: string | null) {
    const api = useApi();

    const [state, setState] = useState<WidgetKeyState | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [refreshError, setRefreshError] = useState<string | null>(null);
    const [busy, setBusy] = useState(false);
    // One guard for reads and rotations: a late answer for the previous agent must not land here.
    const latest = useRef(createLatestGuard());

    const load = useCallback(async () => {
        const isCurrent = latest.current.begin();
        setError(null);
        setRefreshError(null);
        // Cleared, not kept: the previous agent's key would be the wrong credential.
        setState(null);
        if (!agentId) return;
        try {
            const next = await api.getWidgetKey(agentId);
            if (isCurrent()) setState(next);
        } catch (err) {
            if (!isCurrent()) return;
            setError(errorMessage(err));
            setState(null);
        }
    }, [api, agentId]);

    useEffect(() => {
        const guard = latest.current;
        void load();
        return () => guard.abandon();
    }, [load]);

    const refresh = useCallback(async () => {
        if (!agentId) return;
        const isCurrent = latest.current.begin();
        try {
            const next = await api.getWidgetKey(agentId, { fresh: true });
            if (isCurrent()) { setState(next); setError(null); setRefreshError(null); }
        } catch (err) {
            if (isCurrent()) setRefreshError(errorMessage(err));
        }
    }, [api, agentId]);
    useLiveRefresh(() => { void refresh(); }, { onReturn: true });

    const rotate = useCallback(async () => {
        if (!agentId) return false;
        const isCurrent = latest.current.begin();
        setBusy(true);
        setError(null);
        try {
            const next = await api.rotateWidgetKey(agentId);
            if (isCurrent()) setState(next);
            return true;
        } catch (err) {
            if (isCurrent()) setError(errorMessage(err));
            return false;
        } finally {
            setBusy(false);
        }
    }, [api, agentId]);

    return { state, error, refreshError, busy, load, refresh, rotate };
}
