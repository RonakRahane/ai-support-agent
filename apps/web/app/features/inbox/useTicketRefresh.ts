'use client';

// A visitor can correct their email mid-ticket; a one-time read would reply to the old address.

import { useCallback, useRef } from 'react';
import type { ApiClient, InboxTicketDetail } from '../../lib/api';

export function useTicketRefresh(
    api: ApiClient,
    agentId: string,
    ticketId: string | null,
    setDetail: (detail: InboxTicketDetail) => void,
): () => Promise<void> {
    const selected = useRef(ticketId);
    selected.current = ticketId;
    return useCallback(async () => {
        if (!ticketId) return;
        try {
            const next = await api.getInboxTicket(ticketId, agentId, { fresh: true });
            if (selected.current === ticketId) setDetail(next);
        } catch {
            // One dropped poll is not an outage.
        }
    }, [api, agentId, ticketId, setDetail]);
}
