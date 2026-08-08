// A 409 means the screen was out of date, not that the request was wrong.

import { ApiError, errorMessage, type InboxSla, type InboxTicket } from '../../lib/api';
import type { Tone } from '@repo/ui/tone';
import { timeAgo } from '../../lib/time';

export { timeAgo };

export function untilOrSince(value: string | null | undefined, now = Date.now()): string {
    if (!value) return 'no deadline recorded';
    const ms = Date.parse(value);
    if (Number.isNaN(ms)) return 'no deadline recorded';
    if (ms <= now) return timeAgo(value, now);

    const mins = Math.round((ms - now) / 60000);
    if (mins < 60) return `in ${mins} min`;
    const hrs = Math.round(mins / 60);
    return hrs < 24 ? `in ${hrs} hr` : `in ${Math.round(hrs / 24)}d`;
}

export interface SlaLine {
    label: string;
    value: string;
    tone: Tone;
}

// Breach flags come from the server, never the local clock, so list and detail agree.
export function describeSla(ticket: InboxTicket, now = Date.now()): SlaLine[] {
    const sla: InboxSla = ticket.sla;
    return [
        line('First response', sla.first_response_due_at, sla.first_response_breached,
            Boolean(ticket.first_response_at), 'Answered', now),
        line('Resolution', sla.resolution_due_at, sla.resolution_breached,
            Boolean(ticket.resolved_at), 'Resolved', now),
    ];
}

function line(
    label: string, due: string | null, breached: boolean,
    met: boolean, metWord: string, now: number,
): SlaLine {
    if (!due) return { label, value: 'No deadline recorded', tone: 'neutral' };
    if (breached) {
        return {
            label,
            value: met ? `${metWord} late — due ${timeAgo(due, now)}` : `Breached, due ${timeAgo(due, now)}`,
            tone: 'danger',
        };
    }
    if (met) return { label, value: `${metWord} in time`, tone: 'success' };
    return { label, value: `Due ${untilOrSince(due, now)}`, tone: 'warning' };
}

export interface ActionFailure {
    message: string;
    stale: boolean;
}

export function inboxActionError(err: unknown): ActionFailure {
    if (err instanceof ApiError && err.isConflict) {
        return {
            stale: true,
            message: `This ticket moved while you were looking at it — someone else claimed, resolved or closed it. Reloading it now. (${err.message})`,
        };
    }
    if (err instanceof ApiError && err.isNotFound) {
        return {
            stale: true,
            message: 'This ticket is no longer in this agent’s inbox.',
        };
    }
    return { stale: false, message: errorMessage(err) };
}

export function describeDelivery(delivery: 'live' | 'queued', firstResponse: boolean): string {
    const clock = firstResponse ? ' First response recorded, so that SLA has stopped.' : '';
    return delivery === 'live'
        ? `Sent. The customer has this conversation open, so it reached their browser.${clock}`
        : `Sent. The customer is not connected right now, so it is queued and will be there when they return.${clock}`;
}

export function describeOwner(assignedTo: string | null): string {
    return assignedTo ? `Claimed by ${assignedTo}` : 'Nobody has claimed this';
}
