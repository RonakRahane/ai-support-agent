// Foreign and made-up ids are refused the same way, so the answer never reveals other accounts' agents.

export type AgentAccess =
    | 'resolving'
    | 'unverified'
    | 'refused'
    | 'granted';

export interface AccessInput {
    agentId: string;
    agents: readonly { id: string }[];
    isHydrated: boolean;
    agentsFromServer: boolean;
}

export function resolveAgentAccess({
    agentId,
    agents,
    isHydrated,
    agentsFromServer,
}: AccessInput): AgentAccess {
    if (!isHydrated) return 'resolving';

    // Never grant from a cached list: it is per browser and may hold the previous user's agents.
    if (!agentsFromServer) return 'unverified';

    return agents.some((candidate) => candidate.id === agentId) ? 'granted' : 'refused';
}
