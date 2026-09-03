'use client';

// A 404 means replay is off, so the card shows no Test button.

import { useEffect, useRef, useState } from 'react';

import { ApiError, errorMessage, type TestPlan } from '../../lib/api';
import { useApi } from '../../lib/useApi';

export type PlanState =
    | { kind: 'idle' }
    | { kind: 'loading' }
    | { kind: 'ready'; plan: TestPlan }
    | { kind: 'unavailable' }
    | { kind: 'failed'; message: string };

export function useTestPlan(agentId: string, suggestionId: string, wanted: boolean, key: string): PlanState {
    const api = useApi();
    const [state, setState] = useState<PlanState>({ kind: 'idle' });
    const reads = useRef(0);

    useEffect(() => {
        if (!wanted) {
            setState({ kind: 'idle' });
            return;
        }
        let cancelled = false;
        const fresh = reads.current > 0;
        reads.current += 1;
        setState((current) => (current.kind === 'ready' ? current : { kind: 'loading' }));
        api.getSuggestionTestPlan(agentId, suggestionId, { fresh })
            .then((plan) => { if (!cancelled) setState({ kind: 'ready', plan }); })
            .catch((err: unknown) => {
                if (cancelled) return;
                setState(err instanceof ApiError && err.isNotFound
                    ? { kind: 'unavailable' }
                    : { kind: 'failed', message: errorMessage(err) });
            });
        return () => { cancelled = true; };
    }, [api, agentId, suggestionId, wanted, key]);

    return state;
}
