'use client';

import { useCallback, useEffect, useState } from 'react';

import { errorMessage, type PreferenceDataset } from '../../lib/api';
import { useApi } from '../../lib/useApi';

export function useImprovement(agentId: string) {
    const api = useApi();

    const [dataset, setDataset] = useState<PreferenceDataset | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [loaded, setLoaded] = useState(false);

    const load = useCallback(async () => {
        if (!agentId) return;
        setLoading(true);
        setError(null);
        try {
            setDataset(await api.getPreferenceDataset(agentId, { limit: 25 }));
            setLoaded(true);
        } catch (err) {
            setError(errorMessage(err));
            setDataset(null);
            setLoaded(false);
        } finally {
            setLoading(false);
        }
    }, [api, agentId]);

    useEffect(() => { load(); }, [load]);

    return { dataset, loading, loaded, error, load };
}
