import type { LatestTicket } from '../../lib/api';

// Far more than the API sends, small enough for localStorage.
export const MARK_CAP = 200;

export interface TicketMarks {
    // Tickets already in view on the Activity page; they no longer count in the title.
    seen: string[];
    // Tickets already notified; never notify twice.
    alerted: string[];
}

export interface ReadContext {
    visible: boolean;
    onActivity: boolean;
    alertsOn: boolean;
}

export interface AlertStep {
    marks: TicketMarks;
    unseen: number;
    alert: LatestTicket[];
}

export function remember(list: readonly string[], ids: readonly string[], cap = MARK_CAP): string[] {
    const adding = new Set(ids);
    return [...list.filter((id) => !adding.has(id)), ...adding].slice(-cap);
}

// The first read in a browser is a baseline: tickets already waiting are not alerted.
export function step(marks: TicketMarks | null, latest: readonly LatestTicket[], context: ReadContext): AlertStep {
    const ids = latest.map((ticket) => ticket.ticket_id);
    if (!marks) {
        return { marks: { seen: remember([], ids), alerted: remember([], ids) }, unseen: 0, alert: [] };
    }
    const seen = context.visible && context.onActivity ? remember(marks.seen, ids) : marks.seen;
    const told = new Set(marks.alerted);
    const fresh = latest.filter((ticket) => !told.has(ticket.ticket_id));
    const known = new Set(seen);
    return {
        marks: { seen, alerted: fresh.length ? remember(marks.alerted, fresh.map((t) => t.ticket_id)) : marks.alerted },
        unseen: latest.filter((ticket) => !known.has(ticket.ticket_id)).length,
        alert: !context.visible && context.alertsOn ? fresh : [],
    };
}

export interface AlertCopy {
    title: string;
    body: string;
    urgent: boolean;
    // Same tag per ticket, so a second tab replaces the notification rather than adding one.
    tag: string;
    // The ticket a click opens: the critical one, else the newest.
    open: string;
}

export function alertCopy(tickets: readonly LatestTicket[], agentName: string | null): AlertCopy {
    const first = tickets.find((ticket) => ticket.critical) ?? tickets[0]!;
    const urgent = first.critical;
    const others = tickets.length - 1;
    const agent = agentName ? ` · ${agentName}` : '';
    const title = urgent
        ? `Urgent ticket${agent}`
        : tickets.length === 1 ? `New ticket${agent}` : `${tickets.length} new tickets${agent}`;
    let body: string;
    if (urgent) {
        body = others > 0
            ? `A customer needs a person now, and ${others} more ${others === 1 ? 'is' : 'are'} waiting.`
            : 'A customer needs a person now.';
    } else {
        body = tickets.length === 1 ? 'A customer is waiting for a person.' : 'Customers are waiting for a person.';
    }
    return { title, body, urgent, tag: `ticket-${first.ticket_id}`, open: first.ticket_id };
}

const COUNT_PREFIX = /^\(\d+\) /;

export function titleWithCount(title: string, count: number): string {
    const base = title.replace(COUNT_PREFIX, '');
    return count > 0 ? `(${count}) ${base}` : base;
}

export function parseMarks(raw: string | null | undefined): TicketMarks | null {
    if (!raw) return null;
    try {
        const value = JSON.parse(raw) as Partial<TicketMarks> | null;
        const strings = (list: unknown) => Array.isArray(list) && list.every((id) => typeof id === 'string');
        if (!value || !strings(value.seen) || !strings(value.alerted)) return null;
        return { seen: value.seen as string[], alerted: value.alerted as string[] };
    } catch {
        return null;
    }
}
