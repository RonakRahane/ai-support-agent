'use client';

import { useEffect, useRef, useState } from 'react';
import { usePathname, useSearchParams } from 'next/navigation';
import { Card } from '@repo/ui/card';
import { useAgent } from '../../../../components/layout/AgentContext';
import {
    useInbox,
    type InboxFilters as Filters, type InboxSeed,
} from '../../../../features/inbox/useInbox';
import { sameFilters } from '../../../../features/inbox/filters';
import { SectionTabs } from '../../../../components/layout/SectionTabs';
import { BackToList, useMobileDetail } from '../../../../components/layout/MobileDetail';
import { PageDescription, PageTitle } from '../../../../components/layout/PageHeader';
import { useShopify } from '../../../../features/inbox/useShopify';
import {
    ACTIVITY_TABS, DEFAULT_ACTIVITY_TAB, filtersFor, tabFromParam, ticketFromParam,
} from '../../../../features/activity/tabs';
import { ChatLogs } from './ChatLogs';
import { InboxFilters } from './InboxFilters';
import { TicketList } from './TicketList';
import { TicketDetail, ticketViewFromParam } from './TicketDetail';
import { StaleNotice } from '../../../../components/StaleNotice';
import { useConfirmDelete } from '../../../../components/deletes/ConfirmDelete';
import { useCanDelete } from '../../../../features/deletes/useCanDelete';

export default function InboxClient({ agentId, initial = null }: {
    agentId: string; initial?: InboxSeed | null;
}) {
    const pathname = usePathname() ?? '';
    const searchParams = useSearchParams();
    const tab = tabFromParam(searchParams?.get('tab'));
    const view = ticketViewFromParam(searchParams?.get('view'));
    const linked = ticketFromParam(searchParams?.get('ticket'));
    const [filters, setFilters] = useState<Filters>(filtersFor(tab, Boolean(linked)));
    const inbox = useInbox(agentId, filters, tab === DEFAULT_ACTIVITY_TAB && !linked ? initial : null);
    const shopify = useShopify();

    // Keep the same object for equal filters; a new one would refetch and drop the server-rendered queue.
    useEffect(() => {
        if (tab === 'chat-logs') return;
        const next = filtersFor(tab, Boolean(linked));
        setFilters((current) => (sameFilters(current, next) ? current : next));
    }, [tab, linked]);

    // Runs after the queue's mount effects, which clear the selection, so the linked ticket stays open.
    const { setSelectedId } = inbox;
    useEffect(() => { if (linked) setSelectedId(linked); }, [linked, setSelectedId]);

    const pane = useMobileDetail();
    const { show: showPane, close: closePane } = pane;
    useEffect(() => { if (linked) showPane(); }, [linked, showPane]);
    const shownTab = useRef(tab);
    useEffect(() => {
        if (shownTab.current === tab) return;
        shownTab.current = tab;
        closePane();
    }, [tab, closePane]);
    const blurb = ACTIVITY_TABS.find((entry) => entry.id === tab)?.blurb ?? '';

    const { agents } = useAgent();
    const agentName = agents.find((agent) => agent.id === agentId)?.name ?? agentId;

    const queueTab = tab !== 'chat-logs';

    const canDelete = useCanDelete();
    const ticketDeletes = useConfirmDelete('ticket', inbox.removeTicket, {
        handOver: { selected: inbox.selectedId, ids: inbox.tickets.map((ticket) => ticket.ticket_id), select: setSelectedId },
        onDeleted: () => { void inbox.loadCounts(); },
        onRemoved: inbox.drop,
    });

    return (
        <div className="mx-auto max-w-[1400px] space-y-4 sm:space-y-6 px-4 pb-12 pt-6 md:px-8 lg:flex lg:h-[calc(var(--card-inner)*2)] lg:flex-col lg:pb-6">
            <div className="space-y-3">
                <div>
                    <PageTitle>Activity</PageTitle>
                    <PageDescription>{blurb}</PageDescription>
                </div>
                <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 border-b">
                    <SectionTabs
                        flush
                        shallow
                        tabs={ACTIVITY_TABS.map((entry) => ({
                            href: `${pathname}?tab=${entry.id}`,
                            label: entry.label,
                            active: tab === entry.id,
                        }))}
                    />
                    {queueTab && (
                        <div className="pb-2">
                            <InboxFilters
                                filters={filters}
                                counts={inbox.counts}
                                countsError={inbox.countsError}
                                onChange={setFilters}
                            />
                        </div>
                    )}
                </div>
            </div>

            {tab === 'chat-logs' ? <ChatLogs agentId={agentId} agentName={agentName} /> : (
            <>
            <div className="grid grid-cols-1 gap-5 lg:min-h-0 lg:flex-1 lg:grid-cols-[340px_minmax(0,1fr)]">
                <Card padding="none" className={`overflow-hidden lg:flex lg:min-h-0 lg:flex-col ${pane.listClass}`}>
                    <div className="flex items-center justify-between border-b px-4 py-3">
                        <p className="text-[13px] font-medium text-foreground">Queue</p>
                        {!inbox.listError && !inbox.loading && (
                            <p className="text-[12px] tabular-nums text-muted">
                                {inbox.tickets.length} shown
                            </p>
                        )}
                    </div>
                    <StaleNotice freshness={inbox.freshness} className="border-b px-4 py-2" />
                    <TicketList
                        tickets={inbox.tickets}
                        loading={inbox.loading}
                        error={inbox.listError}
                        selectedId={inbox.selectedId}
                        onSelect={(id) => { inbox.setSelectedId(id); pane.show(); }}
                        onRetry={() => inbox.load()}
                        leaving={ticketDeletes.leaving}
                        onDelete={canDelete ? ticketDeletes.ask : null}
                    />
                </Card>

                <Card padding="none" className={`overflow-hidden lg:flex lg:min-h-0 lg:flex-col ${pane.detailClass}`}>
                    <BackToList label="All tickets" onBack={pane.back} anchor={pane.anchor} />
                    <TicketDetail
                        view={view}
                        hrefFor={(next) => `${pathname}?tab=${tab}&view=${next}`}
                        detail={inbox.detail}
                        trace={inbox.trace}
                        traceError={inbox.traceError}
                        loading={inbox.detailLoading}
                        error={inbox.detailError}
                        busy={inbox.busy}
                        notice={inbox.notice}
                        actions={inbox.actions}
                        agentName={agentName}
                        shopify={shopify}
                    />
                </Card>
            </div>
            {ticketDeletes.dialog}
            </>
            )}
        </div>
    );
}
