'use client';

import { useCallback, useRef, useState } from 'react';

import { errorMessage, type ApiClient, type ConversationTrace } from '../../lib/api';
import { createLatestGuard } from '../testing/latest';

export function useTicketTrace(api: ApiClient) {
    const [trace, setTrace] = useState<ConversationTrace | null>(null);
    const [traceError, setTraceError] = useState<string | null>(null);
    const traceGuard = useRef(createLatestGuard()).current;
    const shown = useRef<string | null>(null);

    const readTrace = useCallback(async (conversationId: string) => {
        shown.current = conversationId;
        const current = traceGuard.begin();
        try {
            setTraceError(null);
            const fresh = await api.getConversationTrace(conversationId);
            if (!current()) return;
            setTrace(fresh);
        } catch (err) {
            if (!current()) return;
            setTrace(null);
            setTraceError(errorMessage(err));
        }
    }, [api, traceGuard]);

    const refreshTrace = useCallback(async (conversationId: string) => {
        try {
            const next = await api.getConversationTrace(conversationId, { fresh: true });
            if (shown.current === conversationId) setTrace(next);
        } catch {
            // One dropped poll is not an outage.
        }
    }, [api]);

    return { trace, setTrace, traceError, readTrace, refreshTrace, traceGuard };
}
