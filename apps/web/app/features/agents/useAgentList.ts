'use client';

import { useAgent } from '../../components/layout/AgentContext';
import { agentListState, knownCount, type AgentListState } from './listState';

export interface AgentListStatus {
    state: AgentListState;
    total: number | null;
    error: string | null;
    retrying: boolean;
    retry: () => void;
}

export function useAgentList(): AgentListStatus {
    const { agents, agentsFromServer, agentsError, isHydrated, isRefreshing, refreshAgents } = useAgent();
    const state = agentListState({ count: agents.length, fromServer: agentsFromServer, hydrated: isHydrated });
    return {
        state,
        total: knownCount(state, agents.length),
        error: agentsError,
        retrying: isRefreshing,
        retry: () => void refreshAgents(),
    };
}
