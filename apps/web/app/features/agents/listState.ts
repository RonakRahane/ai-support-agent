// An empty list after a failed load is an outage, not an account with no agents.

export type AgentListState = 'loading' | 'ready' | 'stale' | 'failed';

export function agentListState({ count, fromServer, hydrated }: {
    count: number;
    fromServer: boolean;
    hydrated: boolean;
}): AgentListState {
    if (fromServer) return 'ready';
    if (!hydrated) return 'loading';
    return count > 0 ? 'stale' : 'failed';
}

export function knownCount(state: AgentListState, count: number): number | null {
    return state === 'ready' ? count : null;
}
