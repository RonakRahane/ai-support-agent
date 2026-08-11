'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

import type { TicketTaught, TicketTeaching } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { createLatestGuard } from '../testing/latest';
import { TEST_POLL_MS } from './replay';

export function useTicketTeaching(agentId: string, ticketId: string) {
    const api = useApi();
    const [state, setState] = useState<TicketTeaching | null>(null);
    const guard = useRef(createLatestGuard()).current;

    const load = useCallback(async (fresh = false) => {
        const current = guard.begin();
        try {
            const next = await api.getTicketTeaching(agentId, ticketId, { fresh });
            if (current()) setState(next);
        } catch {
            // On failure the card stays hidden rather than offer something that may be refused.
        }
    }, [api, agentId, ticketId, guard]);

    useEffect(() => { void load(); }, [load]);

    const checking = state?.taught?.auto === 'checking';
    useEffect(() => {
        if (!checking) return;
        const timer = window.setInterval(() => {
            if (document.visibilityState === 'visible') void load(true);
        }, TEST_POLL_MS);
        return () => window.clearInterval(timer);
    }, [checking, load]);

    // A just-taught answer wins over any read still in flight, which would show the ticket as untaught.
    const setTaught = useCallback((taught: TicketTaught) => {
        guard.abandon();
        setState((current) => (current ? { ...current, taught } : current));
    }, [guard]);

    return { learning: state?.learning ?? null, taught: state?.taught ?? null, setTaught };
}
