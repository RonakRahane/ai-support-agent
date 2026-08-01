'use client';

// Fails closed. This is a UI guard only; the API scopes every request to the caller.

import Link from 'next/link';
import { Bot, ShieldAlert, WifiOff } from '../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { useAgent } from '../../../components/layout/AgentContext';
import { resolveAgentAccess } from '../../../features/agents/access';

export default function AgentGateFallback({
    children,
    agentId,
}: {
    children: React.ReactNode;
    agentId: string;
}) {
    const { agents, agentsFromServer, isHydrated, isRefreshing, refreshAgents } = useAgent();

    switch (resolveAgentAccess({ agentId, agents, isHydrated, agentsFromServer })) {
        // Until the check finishes, render nothing: no page fetching under an unchecked id, no false refusal.
        case 'resolving':
            return <Resolving />;
        case 'unverified':
            return <CannotVerify busy={isRefreshing} onRetry={() => void refreshAgents()} />;
        case 'refused':
            return <NoSuchAgent />;
        case 'granted':
            return <>{children}</>;
    }
}

function Resolving() {
    return (
        <div className="px-4 md:px-8 py-24">
            <Loading size={22} pad="py-0" />
        </div>
    );
}

function CannotVerify({ busy, onRetry }: { busy: boolean; onRetry: () => void }) {
    return (
        <div className="px-4 md:px-8 py-16 max-w-[720px] mx-auto">
            <ErrorState
                variant="block"
                icon={<WifiOff size={15} />}
                message="We could not check which agents this account has."
                detail="This page opens once your agent list loads."
                onRetry={onRetry}
                retrying={busy}
            />
            <div className="mt-4">
                <Link href="/agents"><Button variant="ghost">All agents</Button></Link>
            </div>
        </div>
    );
}

// Same refusal for foreign and unknown ids; a per-id lookup here would reveal other tenants' agents.
export function NoSuchAgent() {
    return (
        <div className="px-4 md:px-8 py-16 max-w-[720px] mx-auto">
            <EmptyState
                icon={<ShieldAlert size={18} />}
                title="This account has no such agent"
                description="The link may name an agent that has been deleted, or one that belongs to a different account. Either way it is not available here."
                action={
                    <Link href="/agents">
                        <Button icon={<Bot size={14} />}>Choose an agent</Button>
                    </Link>
                }
            />
        </div>
    );
}
