'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

import type { NavCounts } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';
import { createLatestGuard } from '../testing/latest';
import { navCountsFrom, readyCountPath } from './readyCount';

export function useReadyCount(
    agentId: string | null,
    { background = false }: { background?: boolean } = {},
): NavCounts | null {
    const api = useApi();
    const [counts, setCounts] = useState<NavCounts | null>(null);
    const guard = useRef(createLatestGuard()).current;

    const load = useCallback(async (fresh: boolean) => {
        if (!agentId) return;
        const current = guard.begin();
        try {
            const answer = await api.getReadySuggestionCount(agentId, { fresh });
            if (!current()) return;
            setCounts(navCountsFrom(answer));
        } catch {
        }
    }, [api, agentId, guard]);

    useEffect(() => {
        setCounts(null);
        void load(false);
    }, [load]);
    // Gap and ticket writes move these counts too; hidden tabs keep reading while ticket alerts are on.
    const watch = agentId ? [readyCountPath(agentId), '/api/v1/gaps', '/api/v1/inbox'] : undefined;
    useLiveRefresh(() => { void load(true); }, { poll: agentId !== null, background, watch });

    return counts;
}
