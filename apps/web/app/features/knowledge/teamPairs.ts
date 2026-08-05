// A team pair has no source document, so it is never labelled as generated.

import type { QACitation, QAPair } from '../../lib/api';
import { ticketHref } from '../activity/tabs';

export const isTeamPair = (pair: Pick<QAPair, 'origin'>) => pair.origin === 'team';

export function citationKey(citation: QACitation, index: number): string {
    return citation.chunk_id || citation.message_id || `${citation.kind}-${index}`;
}

export interface TeamTicket {
    id: string;
    href: string;
}

export function teamTickets(pair: QAPair): TeamTicket[] {
    const seen = new Set<string>();
    const tickets: TeamTicket[] = [];
    for (const citation of pair.citations ?? []) {
        const id = citation.kind === 'team_reply' ? citation.ticket_id?.trim() : undefined;
        if (!id || seen.has(id)) continue;
        seen.add(id);
        tickets.push({ id, href: ticketHref(pair.agent_id, id) });
    }
    return tickets;
}

export function teamSourceLead(pair: QAPair): string {
    const tickets = teamTickets(pair).length;
    if (tickets > 1) return "From your team's replies on tickets";
    if (tickets === 1) return "From your team's reply on ticket";
    return (pair.citations ?? []).some((c) => c.kind === 'team_reply')
        ? "From your team's reply."
        : 'Written by your team.';
}
