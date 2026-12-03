import { request, type TokenGetter } from './http';
import type {
    InboxPriority,
    InboxReplyReceipt,
    InboxState,
    InboxTicket,
    InboxTicketDetail,
    SentimentLabel,
} from './inboxTicket';

export type InboxStatus = 'open' | 'pending' | 'assigned' | 'resolved' | 'closed' | 'all';
export type InboxOrder = 'priority' | 'newest';

export type SentimentFilter = SentimentLabel | 'unscored';

export interface InboxQuery {
    status?: InboxStatus;
    state?: InboxState;
    agentId?: string | null;
    priority?: InboxPriority;
    assignee?: string;
    sentiment?: SentimentFilter;
    minAgeHours?: number;
    order?: InboxOrder;
    limit?: number;
    offset?: number;
}

// Drop empty values: agent_id= filters on an empty id and returns a queue that looks caught up.
function inboxQuery(params: InboxQuery): string {
    const query = new URLSearchParams();
    if (params.status) query.set('status', params.status);
    if (params.state) query.set('state', params.state);
    if (params.agentId) query.set('agent_id', params.agentId);
    if (params.priority) query.set('priority', params.priority);
    if (params.assignee) query.set('assignee', params.assignee);
    if (params.sentiment) query.set('sentiment', params.sentiment);
    if (params.minAgeHours !== undefined) query.set('min_age_hours', String(params.minAgeHours));
    if (params.order) query.set('order', params.order);
    if (params.offset) query.set('offset', String(params.offset));
    query.set('limit', String(params.limit ?? 50));
    return query.toString();
}

function inboxPath(ticketId: string, suffix: string, agentId?: string | null): string {
    const scope = agentId ? `?agent_id=${encodeURIComponent(agentId)}` : '';
    return `/api/v1/inbox/${encodeURIComponent(ticketId)}${suffix}${scope}`;
}

export interface InboxCounts {
    pending: number;
    assigned: number;
    resolved: number;
    closed: number;
    open: number;
    by_state: Record<InboxState, number>;
}

export function createInboxApi(getToken: TokenGetter) {
    return {
        // Always pass the agent id: without it the call widens to the whole account.
        listInbox: (params: InboxQuery = {}, options: { fresh?: boolean } = {}) =>
            request<{ tickets: InboxTicket[]; count: number }>(
                getToken, `/api/v1/inbox?${inboxQuery(params)}`, { fresh: options.fresh },
            ),

        getInboxCounts: (agentId?: string | null, options: { fresh?: boolean } = {}) => {
            const query = agentId ? `?agent_id=${encodeURIComponent(agentId)}` : '';
            return request<InboxCounts>(getToken, `/api/v1/inbox/counts${query}`, { fresh: options.fresh });
        },

        getInboxTicket: (ticketId: string, agentId?: string | null, options: { fresh?: boolean } = {}) =>
            request<InboxTicketDetail>(getToken, inboxPath(ticketId, '', agentId), { fresh: options.fresh }),
    };
}

export function createInboxActionsApi(getToken: TokenGetter) {
    return {
        assignInboxTicket: (ticketId: string, agentId?: string | null, assignee = '') =>
            request<InboxTicket>(getToken, inboxPath(ticketId, '/assign', agentId), {
                method: 'POST',
                body: { assignee },
            }),

        resolveInboxTicket: (ticketId: string, agentId?: string | null, notes = '') =>
            request<InboxTicket>(getToken, inboxPath(ticketId, '/resolve', agentId), {
                method: 'POST',
                body: { notes },
            }),

        reopenInboxTicket: (ticketId: string, agentId?: string | null, reason = '') =>
            request<InboxTicket>(getToken, inboxPath(ticketId, '/reopen', agentId), {
                method: 'POST',
                body: { reason },
            }),

        transitionInboxTicket: (
            ticketId: string,
            agentId: string | null | undefined,
            body: { to_state: InboxState; reason?: string; assignee?: string },
        ) =>
            request<InboxTicket>(getToken, inboxPath(ticketId, '/transition', agentId), {
                method: 'POST',
                body: { reason: '', assignee: '', ...body },
            }),

        overrideInboxSentiment: (
            ticketId: string, agentId: string | null | undefined, label: SentimentLabel,
        ) =>
            request<InboxTicket>(getToken, inboxPath(ticketId, '/sentiment', agentId), {
                method: 'POST',
                body: { label },
            }),

        replyToInboxTicket: (ticketId: string, agentId: string | null | undefined, body: string) =>
            request<InboxReplyReceipt>(getToken, inboxPath(ticketId, '/reply', agentId), {
                method: 'POST',
                body: { body },
            }),

        replyToConversation: (conversationId: string, agentId: string | null | undefined, body: string) => {
            const scope = agentId ? `?agent_id=${encodeURIComponent(agentId)}` : '';
            return request<InboxReplyReceipt>(
                getToken,
                `/api/v1/inbox/conversations/${encodeURIComponent(conversationId)}/reply${scope}`,
                { method: 'POST', body: { body } },
            );
        },

        // Workspace admins only; the chat stays, resolved if no ticket is left open.
        deleteInboxTicket: (ticketId: string, agentId?: string | null) =>
            request<void>(getToken, inboxPath(ticketId, '', agentId), { method: 'DELETE' }),
    };
}
