import { Suspense } from 'react';
import type { Metadata } from 'next';

import { Loading } from '@repo/ui/spinner';

import { type InboxSeed } from '../../../../features/inbox/filters';
import { DEFAULT_ACTIVITY_TAB, filtersFor } from '../../../../features/activity/tabs';

const SEED_FILTERS = filtersFor(DEFAULT_ACTIVITY_TAB);
import { serverApi } from '../../../../lib/api/server';
import InboxClient from './InboxClient';

export const metadata: Metadata = { title: 'Activity' };
export const dynamic = 'force-dynamic';

async function SeededInbox({ agentId }: { agentId: string }) {
    let initial: InboxSeed | null = null;
    try {
        const api = await serverApi();
        const [list, counts] = await Promise.all([
            api.listInbox({
                agentId,
                status: SEED_FILTERS.status,
                order: SEED_FILTERS.order,
                ...(SEED_FILTERS.state ? { state: SEED_FILTERS.state } : {}),
            }),
            // A failed counts call must not stop the queue from loading.
            api.getInboxCounts(agentId).catch(() => null),
        ]);
        initial = { tickets: list.tickets, counts };
    } catch (err) {
        console.error('inbox seed failed:', err);
    }
    return <InboxClient agentId={agentId} initial={initial} />;
}

export default async function InboxPage({ params }: { params: Promise<{ agentId: string }> }) {
    const { agentId } = await params;
    return (
        <Suspense fallback={<Loading size={22} pad="py-24" />}>
            <SeededInbox agentId={agentId} />
        </Suspense>
    );
}
