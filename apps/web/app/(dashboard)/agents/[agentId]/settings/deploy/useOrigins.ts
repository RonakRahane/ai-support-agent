'use client';

// Every save sends the whole list, so nothing is written until this agent's list has been read.

import { useCallback, useEffect, useState } from 'react';
import { errorMessage } from '../../../../../lib/api';
import {
    MAX_ORIGINS, canWriteOrigins, nextOriginsAfterAdd, nextOriginsAfterRemove,
    type OriginsStatus,
} from './originRules';
import { useApi } from '../../../../../lib/useApi';
import { useQuietReread } from '../../../../../lib/useLiveRefresh';

export type { OriginsStatus } from './originRules';

export function useOrigins(agentId: string | null) {
    const api = useApi();

    const [origins, setOrigins] = useState<string[]>([]);
    const [status, setStatus] = useState<OriginsStatus>('loading');
    const [error, setError] = useState<string | null>(null);
    // True once this agent's list has loaded; switching agents clears it.
    const [loaded, setLoaded] = useState(false);
    const [attempt, setAttempt] = useState(0);

    useEffect(() => {
        if (!agentId) return;
        let cancelled = false;
        setLoaded(false);
        setStatus('loading');
        api.getAgentOrigins(agentId)
            .then((res) => {
                if (cancelled) return;
                setOrigins(res.origins);
                setError(null);
                setLoaded(true);
                setStatus('ready');
            })
            .catch((err) => {
                if (cancelled) return;
                setError(errorMessage(err));
                setStatus('error');
            });
        return () => { cancelled = true; };
    }, [api, agentId, attempt]);

    useQuietReread(
        agentId, (id) => api.getAgentOrigins(id, { fresh: true }),
        (res) => setOrigins(res.origins), () => status === 'ready', { onReturn: true },
    );

    const save = useCallback(async (next: string[]) => {
        if (!agentId) return;
        const previous = origins;
        setOrigins(next);
        setStatus('saving');
        try {
            const res = await api.setAgentOrigins(agentId, next);
            setOrigins(res.origins);
            setError(null);
            setStatus('ready');
        } catch (err) {
            setOrigins(previous);
            setError(errorMessage(err));
            setStatus('error');
        }
    }, [api, agentId, origins]);

    return {
        origins,
        status,
        error,
        loaded,
        canWrite: canWriteOrigins(loaded, status),
        isFull: origins.length >= MAX_ORIGINS,
        add: useCallback((raw: string) => {
            const next = nextOriginsAfterAdd(origins, raw, loaded, status);
            if (next) void save(next);
        }, [origins, loaded, status, save]),
        remove: useCallback((entry: string) => {
            const next = nextOriginsAfterRemove(origins, entry, loaded, status);
            if (next) void save(next);
        }, [origins, loaded, status, save]),
        retry: useCallback(() => { setAttempt((n) => n + 1); }, []),
    };
}
