// Workspace admins only; credits a deleted chat used stay spent.

import { LONG_REQUEST_MS, request, type TokenGetter } from './http';
import type { PurgePage } from './account';

export function createConversationsApi(getToken: TokenGetter) {
    return {
        deleteConversation: (conversationId: string) =>
            request<void>(getToken, `/api/v1/conversations/${encodeURIComponent(conversationId)}`, {
                method: 'DELETE',
            }),

        deleteTestChats: (agentId: string) =>
            request<PurgePage>(
                getToken,
                `/api/v1/conversations?agent_id=${encodeURIComponent(agentId)}&traffic=internal`,
                { method: 'DELETE', timeoutMs: LONG_REQUEST_MS },
            ),
    };
}
