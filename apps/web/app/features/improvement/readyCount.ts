import type { LatestTicket, NavCounts } from '../../lib/api';

export const readyCountPath = (agentId: string) =>
    `/api/v1/agents/${encodeURIComponent(agentId)}/improvement/suggestions/ready-count`;

export function readyLabel(ready: number): string {
    return `${ready} ${ready === 1 ? 'fix' : 'fixes'} ready to review`;
}

export function waitingLabel(waiting: number): string {
    return `${waiting} ${waiting === 1 ? 'question' : 'questions'} waiting for an answer`;
}

export function ticketsLabel(open: number, critical: number): string {
    const tickets = `${open} unclaimed ${open === 1 ? 'ticket' : 'tickets'}`;
    return critical > 0 ? `${tickets}, ${critical} urgent` : tickets;
}

const count = (value: unknown) => (typeof value === 'number' && value > 0 ? value : 0);

// A server without the ticket fields (mid-deploy) reads as no tickets, not a failure.
export function navCountsFrom(answer: NavCounts | null | undefined): NavCounts | null {
    if (!answer || typeof answer.ready !== 'number') return null;
    const latest: LatestTicket[] = Array.isArray(answer.latest_tickets)
        ? answer.latest_tickets
            .filter((ticket) => typeof ticket?.ticket_id === 'string')
            .map((ticket) => ({ ticket_id: ticket.ticket_id, critical: ticket.critical === true }))
        : [];
    return {
        ready: answer.ready,
        waiting: count(answer.waiting),
        open_tickets: count(answer.open_tickets),
        critical_tickets: count(answer.critical_tickets),
        latest_tickets: latest,
    };
}

export function navBadge(
    section: string,
    counts: NavCounts | null,
): { count?: number; countLabel?: string; urgent?: boolean } {
    if (section === 'improvement' && counts?.ready) return { count: counts.ready, countLabel: readyLabel(counts.ready) };
    if (section === 'gaps' && counts?.waiting) return { count: counts.waiting, countLabel: waitingLabel(counts.waiting) };
    if (section === 'activity' && counts?.open_tickets) {
        const critical = counts.critical_tickets ?? 0;
        return { count: counts.open_tickets, countLabel: ticketsLabel(counts.open_tickets, critical), urgent: critical > 0 };
    }
    return {};
}
