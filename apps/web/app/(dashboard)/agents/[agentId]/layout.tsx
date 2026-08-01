// Other tenants' ids and unknown ids get the same refusal; if the list fails, the client check takes over.

import { unstable_rethrow } from 'next/navigation';
import { Suspense } from 'react';

import { Loading } from '@repo/ui/spinner';

import { serverAgents } from '../../../lib/api/server';
import { resolveAgentAccess } from '../../../features/agents/access';
import AgentGateFallback, { NoSuchAgent } from './AgentGateFallback';

// Not async on purpose: the access check streams behind Suspense so the sidebar does not wait for it.
export default function AgentShellLayout({
    children,
    params,
}: {
    children: React.ReactNode;
    params: Promise<{ agentId: string }>;
}) {
    return (
        <Suspense fallback={<div className="px-4 md:px-8 py-24"><Loading size={22} pad="py-0" /></div>}>
            <Gate params={params}>{children}</Gate>
        </Suspense>
    );
}

async function Gate({
    children,
    params,
}: {
    children: React.ReactNode;
    params: Promise<{ agentId: string }>;
}) {
    const { agentId } = await params;

    let agents: readonly { id: string }[] | null = null;
    try {
        agents = await serverAgents();
    } catch (err) {
        // Let Next's own control-flow errors (redirect, notFound, dynamic usage) through; only real failures fall back.
        unstable_rethrow(err);
        console.error('agent shell: server-side agent list failed:', err);
    }

    if (agents === null) {
        return <AgentGateFallback agentId={agentId}>{children}</AgentGateFallback>;
    }

    const verdict = resolveAgentAccess({
        agentId,
        agents,
        isHydrated: true,
        agentsFromServer: true,
    });

    switch (verdict) {
        case 'granted':
            return <>{children}</>;
        case 'refused':
            return <NoSuchAgent />;
        case 'resolving':
        case 'unverified':
            return <AgentGateFallback agentId={agentId}>{children}</AgentGateFallback>;
    }
}
