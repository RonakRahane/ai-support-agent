'use client';

// Background re-reads wait while a row is busy, so they never undo that row's pending change.

import { useCallback, useEffect, useRef, useState } from 'react';
import { useAgent } from '../../components/layout/AgentContext';
import { errorMessage, type KnowledgeGap, type LearningSettings } from '../../lib/api';
import type { ModeFilter } from './gaps';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';
import { createLatestGuard } from '../testing/latest';

// The server's maximum per read.
export const GAP_LIST_LIMIT = 100;

export function useKnowledgeGaps(status: string, mode: ModeFilter) {
    const { activeAgentId } = useAgent();
    const api = useApi();

    const [gaps, setGaps] = useState<KnowledgeGap[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [busyId, setBusyId] = useState<string | null>(null);
    const [learning, setLearning] = useState<LearningSettings | null>(null);
    const [windowDays, setWindowDays] = useState<number | null>(null);

    // Only the newest load may write: with an agent id, each load also runs a slow detection sweep.
    const guard = useRef(createLatestGuard()).current;
    const load = useCallback(async ({ fresh = false, background = false }: { fresh?: boolean; background?: boolean } = {}) => {
        const current = guard.begin();
        try {
            if (!background) { setLoading(true); setError(null); }
            const failureMode = mode === 'all' ? undefined : mode;
            const res = await api.listKnowledgeGaps(
                { status, agentId: activeAgentId, failureMode, limit: GAP_LIST_LIMIT },
                { fresh: fresh || background },
            );
            if (!current()) return;
            setGaps(res.gaps);
            setLearning(res.learning ?? null);
            setWindowDays(res.window_days ?? null);
        } catch (err) {
            if (!current() || background) return;
            setError(errorMessage(err));
            setGaps([]);
        } finally {
            if (current()) setLoading(false);
        }
    }, [api, activeAgentId, status, mode, guard]);

    useEffect(() => { load(); }, [load]);
    useLiveRefresh(() => { if (busyId === null) void load({ background: true }); }, { poll: true });

    const run = useCallback(async (id: string, fn: () => Promise<void>) => {
        setBusyId(id);
        setError(null);
        try {
            await fn();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusyId(null);
        }
    }, []);

    const patch = useCallback((updated: KnowledgeGap) => {
        setGaps((prev) => prev.map((g) => (g.id === updated.id ? updated : g)));
    }, []);

    const resolve = useCallback(
        (id: string) => run(id, async () => patch(await api.resolveKnowledgeGap(id))), [api, run, patch]);

    const dismiss = useCallback((id: string) => run(id, async () => {
        await api.dismissKnowledgeGap(id);
        setGaps((prev) => prev.filter((g) => g.id !== id));
    }), [api, run]);

    // No agent id, so this poll starts no detection sweep; fresh, so it skips the cache.
    const recheck = useCallback((id: string) => run(id, async () => {
        const { gaps: all } = await api.listKnowledgeGaps({ status: 'all' }, { fresh: true });
        const fresh = all.find((g) => g.id === id);
        if (fresh) patch(fresh);
    }), [api, run, patch]);

    const draft = useCallback(
        (id: string) => run(id, async () => patch(await api.draftGapSuggestion(id))),
        [api, run, patch],
    );

    const forget = useCallback((id: string) => setGaps((prev) => prev.filter((g) => g.id !== id)), []);

    return { gaps, learning, windowDays, loading, error, busyId, load, resolve, dismiss, recheck, draft, forget, activeAgentId };
}
