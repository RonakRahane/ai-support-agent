// No 'use client': server pages import DEFAULT_FILTERS, which a client module would hand over as a proxy.

import type {
    InboxCounts, InboxOrder, InboxPriority, InboxState, InboxStatus,
    InboxTicket, SentimentFilter,
} from '../../lib/api';

export interface InboxFilters {
    status: InboxStatus;
    state: InboxState | null;
    priority: InboxPriority | null;
    sentiment: SentimentFilter | null;
    assignee: 'unassigned' | null;
    minAgeHours: number | null;
    order: InboxOrder;
}

export interface InboxSeed {
    tickets: InboxTicket[];
    counts: InboxCounts | null;
}

export const DEFAULT_FILTERS: InboxFilters = {
    status: 'open',
    state: null,
    priority: null,
    sentiment: null,
    assignee: null,
    minAgeHours: null,
    order: 'priority',
};

// Keep the old object when equal: a new one would re-fetch and replace the shown queue with a spinner.
export function sameFilters(a: InboxFilters, b: InboxFilters): boolean {
    return a.status === b.status
        && a.state === b.state
        && a.priority === b.priority
        && a.sentiment === b.sentiment
        && a.assignee === b.assignee
        && a.minAgeHours === b.minAgeHours
        && a.order === b.order;
}
