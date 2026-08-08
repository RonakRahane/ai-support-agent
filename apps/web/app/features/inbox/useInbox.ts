'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
    errorMessage,
    type ApiClient, type InboxCounts, type InboxState,
    type InboxTicket, type InboxTicketDetail, type SentimentLabel,
} from '../../lib/api';
import { describeDelivery, inboxActionError } from './format';
import { runWrite } from './run';
import { createLatestGuard } from '../testing/latest';
import { useTicketRefresh } from './useTicketRefresh';
import { useTicketTrace } from './useTicketTrace';

export type { InboxFilters, InboxSeed } from './filters';
import type { InboxFilters, InboxSeed } from './filters';
import { useApi } from '../../lib/useApi';
import { useFreshness } from '../../lib/useFreshness';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

function useQueue(
    api: ApiClient, agentId: string, filters: InboxFilters, initial: InboxSeed | null = null,
) {
    const [tickets, setTickets] = useState<InboxTicket[]>(initial?.tickets ?? []);
    const [counts, setCounts] = useState<InboxCounts | null>(initial?.counts ?? null);
    const [loading, setLoading] = useState(initial === null);
    const [listError, setListError] = useState<string | null>(null);
    const [countsError, setCountsError] = useState<string | null>(null);

    const guard = useRef(createLatestGuard()).current;
    const { freshness, read, failed } = useFreshness(initial !== null);

    const load = useCallback(async (quiet = false, background = false) => {
        const current = guard.begin();
        try {
            if (!quiet) setLoading(true);
            if (!background) setListError(null);
            const res = await api.listInbox({
                agentId,
                status: filters.state ? undefined : filters.status,
                state: filters.state ?? undefined,
                priority: filters.priority ?? undefined,
                sentiment: filters.sentiment ?? undefined,
                assignee: filters.assignee ?? undefined,
                minAgeHours: filters.minAgeHours ?? undefined,
                order: filters.order,
            }, { fresh: background });
            if (!current()) return;
            setTickets(res.tickets);
            read();
        } catch (err) {
            if (!current()) return;
            if (background) {
                failed();
                return;
            }
            setListError(errorMessage(err));
            setTickets([]);
        } finally {
            if (current()) setLoading(false);
        }
    }, [api, agentId, filters, guard, read, failed]);

    const loadCounts = useCallback(async (background = false) => {
        try {
            const next = await api.getInboxCounts(agentId, { fresh: background });
            setCountsError(null);
            setCounts(next);
        } catch (err) {
            if (background) {
                failed();
                return;
            }
            setCounts(null);
            setCountsError(errorMessage(err));
        }
    }, [api, agentId, failed]);

    // The server already sent the first data, so the first run skips the fetch instead of flashing a spinner.
    const seededList = useRef(initial !== null);
    const seededCounts = useRef(initial !== null && initial.counts !== null);
    useEffect(() => {
        if (seededList.current) { seededList.current = false; return; }
        load();
    }, [load]);
    useEffect(() => {
        if (seededCounts.current) { seededCounts.current = false; return; }
        loadCounts();
    }, [loadCounts]);

    const drop = useCallback((ticketId: string) => {
        setTickets((current) => current.filter((ticket) => ticket.ticket_id !== ticketId));
    }, []);

    return { tickets, counts, loading, listError, countsError, freshness, load, loadCounts, drop };
}

// Start the trace read alongside the ticket read; reading them one after another is slow.
function useTicket(api: ApiClient, agentId: string, ticketId: string | null, conversationId: string | null) {
    const [detail, setDetail] = useState<InboxTicketDetail | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const { trace, setTrace, traceError, readTrace, refreshTrace: refreshTraceOf, traceGuard } = useTicketTrace(api);

    const selected = useRef(ticketId);
    selected.current = ticketId;
    const read = useCallback(async () => {
        if (!ticketId) return null;
        const fresh = await api.getInboxTicket(ticketId, agentId);
        if (selected.current === ticketId) setDetail(fresh);
        return fresh;
    }, [api, agentId, ticketId]);

    const refresh = useTicketRefresh(api, agentId, ticketId, setDetail);
    const traceOf = detail?.conversation_id ?? conversationId;
    const refreshTrace = useCallback(async () => {
        if (traceOf) await refreshTraceOf(traceOf);
    }, [traceOf, refreshTraceOf]);

    useEffect(() => {
        if (!ticketId) {
            setDetail(null);
            setTrace(null);
            setLoading(false);
            setError(null);
            traceGuard.abandon();
            return;
        }
        let cancelled = false;
        setTrace(null);
        const traceAhead = conversationId ? readTrace(conversationId) : null;
        (async () => {
            try {
                setLoading(true);
                setError(null);
                const fresh = await api.getInboxTicket(ticketId, agentId);
                if (cancelled) return;
                setDetail(fresh);
                setLoading(false);
                if (traceAhead && fresh.conversation_id === conversationId) await traceAhead;
                else await readTrace(fresh.conversation_id);
            } catch (err) {
                if (cancelled) return;
                setDetail(null);
                setTrace(null);
                setLoading(false);
                setError(inboxActionError(err).message);
            }
        })();
        return () => { cancelled = true; traceGuard.abandon(); };
    }, [api, agentId, ticketId, conversationId, readTrace, traceGuard, setTrace]);

    return {
        detail, trace, traceError, read, readTrace, refresh, refreshTrace, setError,
        detailLoading: loading, detailError: error,
    };
}

export interface InboxActions {
    claim: () => Promise<boolean>;
    move: (to: InboxState, reason?: string) => Promise<boolean>;
    resolve: (notes: string) => Promise<boolean>;
    reopen: (reason: string) => Promise<boolean>;
    setSentiment: (label: SentimentLabel) => Promise<boolean>;
    reply: (body: string) => Promise<boolean>;
}

export function useInbox(
    agentId: string, filters: InboxFilters, initial: InboxSeed | null = null,
) {
    const api = useApi();

    const [selectedId, setSelectedId] = useState<string | null>(null);
    const [busy, setBusy] = useState(false);
    const [notice, setNotice] = useState<string | null>(null);

    const queue = useQueue(api, agentId, filters, initial);
    const selectedRow = queue.tickets.find((t) => t.ticket_id === selectedId) ?? null;
    const ticket = useTicket(api, agentId, selectedId, selectedRow?.conversation_id ?? null);

    useEffect(() => { setSelectedId(null); }, [filters, agentId]);

    const { tickets, load, loadCounts } = queue;
    useEffect(() => {
        setSelectedId((current) => current ?? tickets[0]?.ticket_id ?? null);
    }, [tickets]);

    const { read, refresh, refreshTrace, setError } = ticket;

    useLiveRefresh(() => {
        void load(true, true);
        void loadCounts(true);
        void refresh();
        void refreshTrace();
    }, { poll: true });

    const run = useCallback(async (action: (id: string) => Promise<unknown>): Promise<boolean> => {
        if (!selectedId) return false;
        setBusy(true);
        setError(null);
        setNotice(null);
        const succeeded = await runWrite(() => action(selectedId), {
            onError: (err) => setError(inboxActionError(err).message),
            afterwards: () => Promise.all([read(), load(true), loadCounts()]),
        });
        setBusy(false);
        return succeeded;
    }, [selectedId, setError, read, load, loadCounts]);

    // Workspace admins only; the server refuses anyone else and the dialog shows why.
    const removeTicket = useCallback((ticketId: string) => api.deleteInboxTicket(ticketId, agentId), [api, agentId]);

    const actions: InboxActions = useMemo(() => ({
        // No assignee is sent: the server claims for the signed-in caller.
        claim: () => run((id) => api.assignInboxTicket(id, agentId)),
        move: (to, reason = '') => run((id) => api.transitionInboxTicket(id, agentId, { to_state: to, reason })),
        resolve: (notes) => run((id) => api.resolveInboxTicket(id, agentId, notes)),
        reopen: (reason) => run((id) => api.reopenInboxTicket(id, agentId, reason)),
        setSentiment: (label) => run((id) => api.overrideInboxSentiment(id, agentId, label)),
        reply: (body) => run(async (id) => {
            const sent = await api.replyToInboxTicket(id, agentId, body);
            setNotice(describeDelivery(sent.delivery, sent.first_response));
        }),
    }), [api, agentId, run]);

    return { ...queue, ...ticket, selectedId, setSelectedId, busy, notice, actions, removeTicket };
}
