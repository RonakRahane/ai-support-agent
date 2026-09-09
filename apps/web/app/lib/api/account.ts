import { LONG_REQUEST_MS, request, type TokenGetter } from './http';

export interface PurgePage {
    scope?: string;
    deleted: number;
    remaining: number;
    complete: boolean;
    originals_removed: number;
    buffers_cleared: number;
    orphan_chunks_removed: number;
}

export interface AccountPurge {
    knowledge: PurgePage;
    conversations: PurgePage;
    agents: PurgePage;
    remaining: number;
    complete: boolean;
    // Credit ledger rows are kept on purpose, so the page shows this number instead of implying zero.
    credit_entries_retained: number;
}

function scoped(path: string, agentId?: string): string {
    return agentId ? `${path}?agent_id=${encodeURIComponent(agentId)}` : path;
}

export function createAccountApi(getToken: TokenGetter) {
    return {
        deleteConversations: (agentId?: string) =>
            request<PurgePage>(getToken, scoped('/api/v1/account/conversations', agentId), {
                method: 'DELETE',
                timeoutMs: LONG_REQUEST_MS,
            }),

        deleteKnowledge: (agentId?: string) =>
            request<PurgePage>(getToken, scoped('/api/v1/account/knowledge', agentId), {
                method: 'DELETE',
                timeoutMs: LONG_REQUEST_MS,
            }),

        deleteAccount: () =>
            request<AccountPurge>(getToken, '/api/v1/account', { method: 'DELETE', timeoutMs: LONG_REQUEST_MS }),
    };
}

// A safety stop, not a size limit; it throws so a purge that stopped early never looks finished.
export async function runToCompletion<T extends { remaining: number; complete: boolean }>(
    page: () => Promise<T>,
    onProgress?: (result: T, round: number) => void,
    maxRounds = 200,
): Promise<T> {
    for (let round = 1; round <= maxRounds; round += 1) {
        const result = await page();
        onProgress?.(result, round);
        if (result.complete) return result;
    }
    throw new Error(
        'The deletion did not finish. Nothing has been restored — what was already ' +
        'removed is gone — but rows remain. Run it again to continue.',
    );
}
