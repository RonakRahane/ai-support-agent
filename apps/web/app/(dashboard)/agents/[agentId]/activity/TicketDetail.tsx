'use client';

// The open tab is kept in the URL (?view=) and switches without a server round trip.

import { useMemo } from 'react';
import { Badge } from '@repo/ui/badge';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { CollapsibleSection } from '../../../../components/CollapsibleSection';
import { Inbox } from '../../../../components/glyphs';
import { SectionTabs } from '../../../../components/layout/SectionTabs';
import type { ConversationTrace, InboxTicketDetail } from '../../../../lib/api';
import type { InboxActions } from '../../../../features/inbox/useInbox';
import type { ShopifyContext } from '../../../../features/inbox/useShopify';
import { buildTimeline, toolCalls } from '../../../../features/inbox/timeline';
import { describeState, priorityTone, refundBadge } from '../../../../features/inbox/state';
import { describeOwner, timeAgo } from '../../../../features/inbox/format';
import { Timeline } from './Timeline';
import { ReplyBox } from './ReplyBox';
import { TeachFromTicket } from './TeachFromTicket';
import { TicketActions } from './TicketActions';
import { CustomerPanel, EscalationPanel, ShopifyPanel, SuggestedResponsePanel } from './TicketContext';
import { HistoryList, ReviewPanel, SentimentPanel, SlaPanel } from './TicketInsights';

export type TicketView = 'conversation' | 'details';

const VIEWS: { id: TicketView; label: string }[] = [
    { id: 'conversation', label: 'Conversation' },
    { id: 'details', label: 'Details' },
];

export function ticketViewFromParam(value: string | null | undefined): TicketView {
    if (value === 'details' || value === 'trace' || value === 'context' || value === 'history') {
        return 'details';
    }
    return 'conversation';
}

function DetailHeader({ detail }: { detail: InboxTicketDetail }) {
    const state = describeState(detail.state);
    const refund = refundBadge(detail.refund_tag);
    return (
        <header className="px-5 pt-4 pb-3">
            <div className="flex flex-wrap items-center gap-2">
                <Badge tone={priorityTone(detail.priority)} className="capitalize">{detail.priority}</Badge>
                <span title={state.blurb}><Badge tone={state.tone}>{state.label}</Badge></span>
                {refund && <Badge tone={refund.tone}>{refund.label}</Badge>}
                <span className="text-[12px] text-muted">
                    opened {timeAgo(detail.created_at)}
                    {detail.assigned_to && ` · ${describeOwner(detail.assigned_to)}`}
                    {detail.resolved_by && ` · resolved by ${detail.resolved_by}`}
                </span>
                <span className="ml-auto truncate font-mono text-[11px] text-muted">{detail.ticket_id}</span>
            </div>
            <p className="mt-2.5 line-clamp-2 text-[14px] font-medium leading-relaxed text-foreground" title={detail.reason}>
                {detail.reason}
            </p>
        </header>
    );
}

function ViewStrip({ view, hrefFor, counts }: {
    view: TicketView;
    hrefFor: (view: TicketView) => string;
    counts: Partial<Record<TicketView, number>>;
}) {
    return (
        <div className="px-5">
            <SectionTabs
                shallow
                label="Ticket views"
                tabs={VIEWS.map((entry) => {
                    const count = counts[entry.id];
                    return {
                        href: hrefFor(entry.id),
                        label: count ? `${entry.label} · ${count}` : entry.label,
                        active: entry.id === view,
                    };
                })}
            />
        </div>
    );
}

export function TicketDetail({
    detail, trace, traceError, loading, error, busy, notice, actions, agentName, shopify, view, hrefFor,
}: {
    view: TicketView;
    hrefFor: (view: TicketView) => string;
    detail: InboxTicketDetail | null;
    trace: ConversationTrace | null;
    traceError: string | null;
    loading: boolean;
    error: string | null;
    busy: boolean;
    notice: string | null;
    actions: InboxActions;
    agentName: string;
    shopify: ShopifyContext;
}) {
    const entries = useMemo(() => buildTimeline(detail?.transcript ?? [], trace), [detail, trace]);
    const calls = useMemo(() => toolCalls(trace), [trace]);
    const openTrace = () => window.history.replaceState(null, '', hrefFor('details'));

    if (loading) return <Loading label="Opening the ticket" />;
    if (!detail) {
        return error
            ? <ErrorState className="m-5" variant="block" title="This ticket could not be opened" message={error} />
            : (
                <EmptyState
                    icon={<Inbox size={24} />}
                    title="Pick a thread"
                    description="The transcript, what the agent retrieved, and the reply box all open here."
                    flush
                    className="flex h-full flex-col justify-center"
                />
            );
    }

    return (
        <div className="flex h-full min-h-0 flex-col">
            <DetailHeader detail={detail} />
            <ViewStrip
                view={view}
                hrefFor={hrefFor}
                counts={{ details: calls.length + detail.history.length }}
            />
            <div className="min-h-0 flex-1 overflow-y-auto hide-scrollbar p-5">
                {error && <div className="mb-4"><ErrorState message={error} /></div>}
                {view === 'conversation' && (
                    <div className="space-y-5">
                        <Timeline entries={entries} traceError={traceError} mode="conversation" onOpenTrace={openTrace} />
                        <ReplyBox detail={detail} agentName={agentName} busy={busy} notice={notice} onSend={actions.reply} />
                        <TicketActions
                            detail={detail}
                            busy={busy}
                            onClaim={actions.claim}
                            onMove={actions.move}
                            onResolve={actions.resolve}
                            onReopen={actions.reopen}
                        />
                        {detail.agent_id && (
                            <CollapsibleSection
                                title="Teach agent from this ticket"
                                summary="Save a reusable Q&A"
                            >
                                <TeachFromTicket key={detail.ticket_id} agentId={detail.agent_id} detail={detail} />
                            </CollapsibleSection>
                        )}
                    </div>
                )}
                {view === 'details' && (
                    <div className="space-y-4">
                        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
                            <CustomerPanel detail={detail} />
                            <ShopifyPanel shopify={shopify} calls={calls} />
                            <EscalationPanel detail={detail} />
                            <SuggestedResponsePanel detail={detail} />
                        </div>
                        <CollapsibleSection
                            title="Agent trace"
                            summary={`${calls.length} tool call${calls.length === 1 ? '' : 's'}`}
                        >
                            <Timeline entries={entries} traceError={traceError} mode="trace" />
                        </CollapsibleSection>
                        <CollapsibleSection
                            title="Review, SLA & history"
                            summary={`${detail.history.length} event${detail.history.length === 1 ? '' : 's'}`}
                        >
                            <div className="space-y-4">
                                <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
                                    <ReviewPanel detail={detail} />
                                    <SentimentPanel detail={detail} busy={busy} onOverride={actions.setSentiment} />
                                    <SlaPanel detail={detail} />
                                </div>
                                <HistoryList detail={detail} />
                            </div>
                        </CollapsibleSection>
                    </div>
                )}
            </div>
        </div>
    );
}
