import { Suspense } from 'react';
import type { Metadata } from 'next';

import { Loading } from '@repo/ui/spinner';

import type { TraceSummary } from '../../../../lib/api';
import { serverApi } from '../../../../lib/api/server';
import TracesClient from './TracesClient';

export const metadata: Metadata = { title: 'Analytics' };
export const dynamic = 'force-dynamic';

async function SeededTraces({ agentId }: { agentId: string }) {
    let initial: TraceSummary[] | null = null;
    try {
        const api = await serverApi();
        initial = (await api.listTraces(50, agentId)).traces;
    } catch (err) {
        console.error('traces seed failed:', err);
    }
    return <TracesClient initial={initial} />;
}

export default async function TracesPage({ params }: { params: Promise<{ agentId: string }> }) {
    const { agentId } = await params;
    return (
        <Suspense fallback={<Loading size={22} pad="py-24" />}>
            <SeededTraces agentId={agentId} />
        </Suspense>
    );
}
