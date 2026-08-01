'use client';

import { Bot, Plus, SearchX, WifiOff } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import type { AgentListStatus } from '../../features/agents/useAgentList';
import type { Agent } from '../../components/layout/AgentContext';
import type { AgentSection } from '../../components/layout/agentRoute';
import { AgentCard } from './AgentCard';
import { AgentRow } from './AgentRow';
import type { ViewMode } from './AgentsToolbar';

export function AgentsList({ status, ...listing }: {
    status: AgentListStatus;
} & ListingProps) {
    const { state, error, retrying, retry: onRetry } = status;
    if (state === 'loading') return <Loading label="Loading your agents" />;
    if (state === 'failed') {
        return (
            <ErrorState
                variant="block"
                icon={<WifiOff size={15} />}
                message={`Your agents could not be loaded${error ? `: ${error}` : '.'}`}
                detail="This is not an empty account — the list did not load."
                onRetry={onRetry}
                retrying={retrying}
            />
        );
    }
    return (
        <>
            {state === 'stale' && (
                <ErrorState
                    className="mb-4"
                    icon={<WifiOff size={15} />}
                    message={`The server did not answer${error ? ` (${error})` : ''}, so this is the copy of your agent list saved in this browser.`}
                    detail="It may be out of date: an agent added or deleted elsewhere will not show here until the list loads."
                    onRetry={onRetry}
                    retrying={retrying}
                />
            )}
            <Listing {...listing} />
        </>
    );
}

interface ListingProps {
    view: ViewMode;
    agents: Agent[];
    total: number;
    query: string;
    onClearQuery: () => void;
    onCreate: () => void;
    onOpen: (agent: Agent, section?: AgentSection) => void;
    onDelete: (id: string) => void;
}

function Listing({
    view,
    agents,
    total,
    query,
    onClearQuery,
    onCreate,
    onOpen,
    onDelete,
}: ListingProps) {
    if (agents.length === 0) {
        return total === 0 ? (
            <EmptyState
                icon={<Bot size={20} />}
                title="No agents yet"
                description="An agent is one assistant with its own knowledge, settings and history. Create the first one to start."
                action={<Button variant="primary" onClick={onCreate} icon={<Plus size={14} />}>New AI Agent</Button>}
            />
        ) : (
            <EmptyState
                icon={<SearchX size={20} />}
                title={`No agent matches “${query}”`}
                description={`This account has ${total} ${total === 1 ? 'agent' : 'agents'}. None of them match what you typed.`}
                action={<Button onClick={onClearQuery}>Clear the search</Button>}
            />
        );
    }

    if (view === 'list') {
        return (
            <Card padding="none" className="divide-y divide-ghost overflow-hidden shadow-xs">
                {agents.map((agent) => (
                    <AgentRow key={agent.id} agent={agent} onOpen={onOpen} />
                ))}
            </Card>
        );
    }

    return (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {agents.map((agent) => (
                <AgentCard
                    key={agent.id}
                    agent={agent}
                    onOpen={onOpen}
                    onDelete={onDelete}
                />
            ))}
        </div>
    );
}
