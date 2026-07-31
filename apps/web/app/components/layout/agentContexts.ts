'use client';

import { createContext, useContext } from 'react';
import type { Agent } from './agentModel';

export interface AgentContextType {
    agents: Agent[];
    activeAgent: Agent | null;
    activeAgentId: string | null;
    lastUsedAgentId: string | null;
    agentsFromServer: boolean;
    agentsError: string | null;
    selectAgent: (id: string | null) => void;
    createAgent: (data: { name: string; description?: string; model?: string }) => Promise<Agent>;
    updateAgent: (id: string, updates: Partial<Agent>) => void;
    deleteAgent: (id: string) => Promise<void>;
    clearActiveAgent: () => void;
    refreshAgents: () => Promise<void>;
    syncAgents: () => Promise<void>;
    lastRefreshedAt: Date | null;
    isRefreshing: boolean;
    isHydrated: boolean;
}

export type AgentData = Pick<
    AgentContextType,
    'agents' | 'activeAgent' | 'activeAgentId' | 'lastUsedAgentId' | 'agentsFromServer'
    | 'agentsError' | 'lastRefreshedAt' | 'isRefreshing' | 'isHydrated'
>;
export type AgentActions = Omit<AgentContextType, keyof AgentData>;

export const AgentContext = createContext<AgentContextType>({
    agents: [],
    activeAgent: null,
    activeAgentId: null,
    lastUsedAgentId: null,
    agentsFromServer: false,
    agentsError: null,
    selectAgent: () => {},
    createAgent: async () => ({} as Agent),
    updateAgent: () => {},
    deleteAgent: async () => {},
    clearActiveAgent: () => {},
    refreshAgents: async () => {},
    syncAgents: async () => {},
    lastRefreshedAt: null,
    isRefreshing: false,
    isHydrated: false,
});

export const AgentDataContext = createContext<AgentData | null>(null);

export const useAgent = () => useContext(AgentContext);

export function useActiveAgentId(): string | null {
    const data = useContext(AgentDataContext);
    return data?.activeAgentId ?? null;
}

export function useAgentList(): { agents: Agent[]; isHydrated: boolean } {
    const data = useContext(AgentDataContext);
    return { agents: data?.agents ?? [], isHydrated: data?.isHydrated ?? false };
}
