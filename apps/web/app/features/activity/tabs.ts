import { agentPath } from '../../components/layout/agentRoute';
import { DEFAULT_FILTERS, type InboxFilters } from '../inbox/filters';

export type ActivityTabId = 'tickets' | 'chat-logs';

export interface ActivityTab {
    id: ActivityTabId;
    label: string;
    blurb: string;
}

export const ACTIVITY_TABS: readonly ActivityTab[] = [
    {
        id: 'tickets',
        label: 'Tickets',
        blurb: 'Customers the agent handed to a person. Unclaimed ones are waiting for someone now; claimed, resolved and closed tickets are under the filters beside it.',
    },
    {
        id: 'chat-logs',
        label: 'Chat logs',
        blurb: 'Every conversation a customer had with this agent on your site, answered or not. Your own testing is on the Testing tab.',
    },
];

export const DEFAULT_ACTIVITY_TAB: ActivityTabId = 'tickets';

// Must match the Unclaimed chip's filters, so the first queue and the active chip agree.
export const UNCLAIMED_FILTERS: InboxFilters = { ...DEFAULT_FILTERS, status: 'open', state: 'ESCALATED' };

// A linked ticket can be in any state, so a link opens every ticket with that one selected.
export const ALL_TICKET_FILTERS: InboxFilters = { ...DEFAULT_FILTERS, status: 'all', state: null };

export function filtersFor(tab: ActivityTabId, linked = false): InboxFilters {
    if (tab === 'tickets' && !linked) return { ...UNCLAIMED_FILTERS };
    return { ...ALL_TICKET_FILTERS };
}

// Old 'escalations' and 'tickets' links both open Tickets.
export function tabFromParam(value: string | null | undefined): ActivityTabId {
    return value === 'chat-logs' ? 'chat-logs' : DEFAULT_ACTIVITY_TAB;
}

export function ticketHref(agentId: string, ticketId: string): string {
    return `${agentPath(agentId, 'activity')}?tab=tickets&ticket=${encodeURIComponent(ticketId)}`;
}

export function ticketFromParam(value: string | null | undefined): string | null {
    const id = value?.trim();
    return id ? id : null;
}
