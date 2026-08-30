'use client';

import {
    useCallback, useEffect, useRef, useState, type Dispatch, type SetStateAction,
} from 'react';

import {
    ApiError, errorMessage, type ImprovementSuggestion, type SuggestionEdit, type SuggestionFilter,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';
import { createLatestGuard } from '../testing/latest';
import { CONFLICT_RECHECK_MS } from './conflicts';
import { TEST_POLL_MS } from './replay';
import { applyUpdate, patchSuggestion, type SuggestionView } from './suggestionWrites';
import { isChecking } from './suggestions';

interface LoadOptions {
    fresh?: boolean;
    background?: boolean;
    supersede?: boolean;
}

export function useSuggestions(agentId: string) {
    const api = useApi();
    const [filter, setFilter] = useState<SuggestionFilter>('open');
    const [view, setView] = useState<SuggestionView | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const guard = useRef(createLatestGuard()).current;
    const busy = useRef(false);

    const load = useCallback(async ({ fresh = false, background = false, supersede = false }: LoadOptions = {}) => {
        if (!agentId) return;
        if (background && !supersede && busy.current) return;
        const current = guard.begin();
        busy.current = true;
        if (!background) {
            setLoading(true);
            setError(null);
        }
        try {
            const next = await api.listImprovementSuggestions(agentId, { status: filter, fresh });
            if (!current()) return;
            setView({ ...next, filter });
            setError(null);
        } catch (err) {
            if (!current() || background) return;
            setError(errorMessage(err));
        } finally {
            if (current()) {
                busy.current = false;
                setLoading(false);
            }
        }
    }, [api, agentId, filter, guard]);

    useEffect(() => { void load(); }, [load]);
    // Also re-read when an answer is taught elsewhere, so it shows at once.
    useLiveRefresh(
        () => { void load({ fresh: true, background: true }); },
        { poll: true, watch: [`/api/v1/agents/${encodeURIComponent(agentId)}/improvement`] },
    );
    const now = useTestPolling(view, load);

    const reload = useCallback(() => { void load({ fresh: true }); }, [load]);
    const writes = useSuggestionWrites(api, agentId, load, setView);

    return { filter, setFilter, view, loading, error, reload, now, ...writes };
}

type Load = (options?: LoadOptions) => Promise<void>;

function useTestPolling(view: SuggestionView | null, load: Load): number {
    const [now, setNow] = useState(() => Date.now());
    const running = view?.suggestions.some((s) => (s.status === 'testing' && !s.test_stale) || isChecking(s)) ?? false;
    useEffect(() => { setNow(Date.now()); }, [view]);
    useEffect(() => {
        if (!running) return;
        setNow(Date.now());
        const timer = window.setInterval(() => {
            setNow(Date.now());
            if (document.visibilityState === 'visible') void load({ fresh: true, background: true });
        }, TEST_POLL_MS);
        return () => window.clearInterval(timer);
    }, [running, load]);
    return now;
}

// Re-read right after each write, so a poll in flight cannot put a dismissed card back.
function useSuggestionWrites(
    api: ReturnType<typeof useApi>, agentId: string, load: Load,
    setView: Dispatch<SetStateAction<SuggestionView | null>>,
) {
    const settle = useCallback(() => { void load({ fresh: true, background: true, supersede: true }); }, [load]);
    const timers = useRef(new Set<number>());
    useEffect(() => {
        const pending = timers.current;
        return () => { for (const timer of pending) window.clearTimeout(timer); };
    }, []);
    const recheckLater = useCallback(() => {
        const timer = window.setTimeout(() => {
            timers.current.delete(timer);
            void load({ fresh: true, background: true });
        }, CONFLICT_RECHECK_MS);
        timers.current.add(timer);
    }, [load]);
    const guarded = useCallback(async (send: () => Promise<void>) => {
        try {
            await send();
            settle();
        } catch (err) {
            if (err instanceof ApiError && (err.isConflict || err.isNotFound)) settle();
            throw err;
        }
    }, [settle]);
    const write = useCallback((send: () => Promise<ImprovementSuggestion>) => guarded(async () => {
        const updated = await send();
        setView((current) => (current ? applyUpdate(current, updated) : current));
    }), [guarded, setView]);

    return {
        edit: async (id: string, body: SuggestionEdit) => {
            await write(() => api.editImprovementSuggestion(agentId, id, body));
            recheckLater();
        },
        dismiss: (id: string) => write(() => api.dismissImprovementSuggestion(agentId, id)),
        apply: (id: string) => write(() => api.applyImprovementSuggestion(agentId, id)),
        learn: (id: string) => write(() => api.learnImprovementSuggestion(agentId, id)),
        rollBack: (id: string, reason: string) => write(() => api.rollBackImprovementSuggestion(agentId, id, reason)),
        // The test endpoint answers 202, not the suggestion, so the card is set to testing locally.
        test: (id: string) => guarded(async () => {
            const started = await api.startSuggestionTest(agentId, id);
            const test_result = {
                state: 'queued' as const, started_at: new Date().toISOString(),
                max_credits: started.max_credits, max_replays: started.max_replays,
            };
            setView((current) => current && patchSuggestion(current, id, { status: 'testing', test_stale: false, test_result }));
        }),
    };
}

export type CardWrite = 'save' | 'dismiss' | 'apply' | 'learn' | 'rollback' | 'test';

export function useCardWrites() {
    const [pending, setPending] = useState<CardWrite | null>(null);
    const [error, setError] = useState<string | null>(null);

    const run = useCallback(async (kind: CardWrite, action: () => Promise<void>): Promise<boolean> => {
        setPending(kind);
        setError(null);
        try {
            await action();
            return true;
        } catch (err) {
            setError(errorMessage(err));
            return false;
        } finally {
            setPending(null);
        }
    }, []);
    const clear = useCallback(() => setError(null), []);

    return { pending, error, run, clear };
}
