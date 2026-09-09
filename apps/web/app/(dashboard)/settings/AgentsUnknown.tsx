'use client';

import { ErrorState } from '@repo/ui/error-state';

import { AlertTriangle } from '../../components/glyphs';
import type { AgentListStatus } from '../../features/agents/useAgentList';

// No cached rows here: a delete must target an agent the server has confirmed.
export function AgentsUnknown({ list }: { list: AgentListStatus }) {
    if (list.state === 'loading') return <p className="text-[13px] text-muted">Loading your agents…</p>;
    return (
        <ErrorState
            icon={<AlertTriangle size={15} />}
            message={`Your agents could not be loaded${list.error ? `: ${list.error}` : '.'} Deleting an agent needs the list from the server.`}
            onRetry={list.retry}
            retrying={list.retrying}
        />
    );
}
