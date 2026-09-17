'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { WifiOff } from '../glyphs';
import { Button } from '@repo/ui/button';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { useAgent } from './AgentContext';
import { agentPath } from './agentRoute';

export function LegacyAgentRedirect({ section, sub = '' }: { section: string; sub?: string }) {
    const router = useRouter();
    const { agents, lastUsedAgentId, agentsFromServer, isHydrated, isRefreshing, refreshAgents } = useAgent();

    useEffect(() => {
        if (!isHydrated || !agentsFromServer) return;

        // Only a server-confirmed id may reach the address bar; a cached list may belong to a previous user.
        const remembered = agents.find((a) => a.id === lastUsedAgentId);
        const target = remembered ?? (agents.length === 1 ? agents[0] : undefined);

        // Keep the query string: Shopify's install returns here with a one-time code to claim.
        const search = window.location.search;
        router.replace(target ? `${agentPath(target.id, section, sub)}${search}` : `/agents${search}`);
    }, [isHydrated, agentsFromServer, agents, lastUsedAgentId, router, section, sub]);

    if (isHydrated && !agentsFromServer) {
        return (
            <div className="px-4 md:px-8 py-16 max-w-[720px] mx-auto">
                <ErrorState
                    variant="block"
                    icon={<WifiOff size={15} />}
                    message="This page now lives under each agent, and your agents could not be loaded."
                    detail="Try again, or open the agent from All agents."
                    onRetry={() => void refreshAgents()}
                    retrying={isRefreshing}
                />
                <div className="mt-4">
                    <Link href="/agents"><Button variant="ghost">All agents</Button></Link>
                </div>
            </div>
        );
    }

    return (
        <div className="px-4 md:px-8 py-24">
            <Loading size={22} pad="py-0" label="Taking you to the new address" />
        </div>
    );
}
