// Always pass the agent id; without it the server falls back to the caller's oldest agent.

import { Suspense } from 'react';
import type { Metadata } from 'next';

import { Loading } from '@repo/ui/spinner';

import type { DocumentSummary } from '../../../../lib/api';
import { serverApi } from '../../../../lib/api/server';
import FilesClient from './FilesClient';

export const metadata: Metadata = { title: 'Knowledge sources' };
export const dynamic = 'force-dynamic';

async function SeededFiles({ agentId }: { agentId: string }) {
    let initial: DocumentSummary[] | null = null;
    try {
        initial = await serverApi().then((api) => api.listDocuments(agentId));
    } catch (err) {
        console.error('sources seed failed:', err);
    }
    return <FilesClient agentId={agentId} initial={initial} />;
}

export default async function FilesPage({ params }: { params: Promise<{ agentId: string }> }) {
    const { agentId } = await params;
    return (
        <Suspense fallback={<Loading size={22} pad="py-24" />}>
            <SeededFiles agentId={agentId} />
        </Suspense>
    );
}
