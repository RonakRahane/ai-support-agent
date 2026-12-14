'use client';

import { Badge } from '@repo/ui/badge';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { Inbox } from '../../../../components/glyphs';
import { RowDeleteButton } from '../../../../components/deletes/RowDeleteButton';
import { DELETE_COPY, exitClass, exitInner } from '../../../../features/deletes/rows';
import type { InboxTicket } from '../../../../lib/api';
import { describeState, priorityTone, refundBadge } from '../../../../features/inbox/state';
import { describeSentiment, describeTrend } from '../../../../features/inbox/sentiment';
import { describeOwner, timeAgo } from '../../../../features/inbox/format';

function slaLabel(ticket: InboxTicket): string | null {
    const { first_response_breached: first, resolution_breached: resolution } = ticket.sla;
    if (!first && !resolution) return null;
    return first && resolution ? 'Both SLAs late' : first ? 'First response late' : 'Resolution late';
}

function TicketRow({ ticket, active, leaving, onSelect, onDelete }: {
    ticket: InboxTicket;
    active: boolean;
    leaving: boolean;
    onSelect: (id: string) => void;
    onDelete: ((id: string) => void) | null;
}) {
    const state = describeState(ticket.state);
    const sentiment = describeSentiment(ticket.sentiment);
    const trend = describeTrend(ticket.sentiment?.trend);
    const sla = slaLabel(ticket);
    const worsening = trend.label === 'Getting worse';
    const refund = refundBadge(ticket.refund_tag);

    return (
        <li className={exitClass(leaving)}>
            <div className={`group relative ${exitInner(leaving)}`}>
                <button
                    type="button"
                    onClick={() => onSelect(ticket.ticket_id)}
                    aria-current={active ? 'true' : undefined}
                    className={`relative w-full py-3.5 pl-4 pr-12 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/60 ${
                        active ? 'bg-surface-hover' : 'hover:bg-surface-hover/60'
                    }`}
                >
                    <div className="flex items-center justify-between gap-3">
                        <div className="flex min-w-0 items-center gap-1.5">
                            <Badge tone={priorityTone(ticket.priority)} className="capitalize">{ticket.priority}</Badge>
                            {refund && <Badge tone={refund.tone}>{refund.label}</Badge>}
                        </div>
                        <span className="shrink-0 text-[12px] tabular-nums text-muted">{timeAgo(ticket.created_at)}</span>
                    </div>
                    <p className="mt-2 line-clamp-2 text-[13px] text-foreground">{ticket.reason}</p>
                    <p className="mt-1.5 flex flex-wrap items-center gap-x-1.5 text-[12px] text-muted">
                        <span>{state.label}</span>
                        {ticket.assigned_to && (
                            <>
                                <span aria-hidden>·</span>
                                <span className="truncate">{describeOwner(ticket.assigned_to)}</span>
                            </>
                        )}
                        {sentiment.scored && (
                            <>
                                <span aria-hidden>·</span>
                                <span className={worsening ? 'text-danger' : ''}>
                                    {worsening ? `${sentiment.label}, getting worse` : sentiment.label}
                                </span>
                            </>
                        )}
                        {sla && (
                            <>
                                <span aria-hidden>·</span>
                                <span className="font-medium text-danger">{sla}</span>
                            </>
                        )}
                    </p>
                </button>
                {onDelete && (
                    <RowDeleteButton
                        label={DELETE_COPY.ticket.label}
                        onClick={() => onDelete(ticket.ticket_id)}
                        className="absolute right-2.5 top-1/2 -translate-y-1/2"
                    />
                )}
            </div>
        </li>
    );
}

export function TicketList({ tickets, loading, error, selectedId, onSelect, onRetry, leaving, onDelete }: {
    tickets: InboxTicket[];
    loading: boolean;
    error: string | null;
    selectedId: string | null;
    onSelect: (id: string) => void;
    onRetry: () => void;
    leaving: ReadonlySet<string>;
    onDelete: ((id: string) => void) | null;
}) {
    if (loading) return <Loading label="Reading the queue" />;

    if (error) {
        return (
            <ErrorState
                className="m-4"
                variant="block"
                title="The queue could not be loaded"
                message={error}
                detail="This is not an empty inbox. Nothing is being shown because the request failed."
                onRetry={onRetry}
            />
        );
    }

    if (tickets.length === 0) {
        return (
            <EmptyState
                icon={<Inbox size={24} />}
                title="Nothing in this queue"
                description="Threads land here when this agent hands a conversation to a person. Widen the filters above if you expected something."
                flush
            />
        );
    }

    return (
        <ul className="divide-y lg:min-h-0 lg:flex-1 lg:overflow-y-auto hide-scrollbar" aria-label="Tickets">
            {tickets.map((ticket) => (
                <TicketRow
                    key={ticket.ticket_id}
                    ticket={ticket}
                    active={ticket.ticket_id === selectedId}
                    leaving={leaving.has(ticket.ticket_id)}
                    onSelect={onSelect}
                    onDelete={onDelete}
                />
            ))}
        </ul>
    );
}
