// The only place the API's agent shape is converted; missing values stay null instead of a guessed default.

import type { ApiAgent } from '../../lib/api';

export interface Agent {
    id: string;
    name: string;
    description: string | null;
    model: string | null;
    createdAt: string | null;
    avatarUrl?: string;
    conversationCount: number;
    messageCount: number;
    totalTokensUsed: number;
    runs: number;
    answerRate: number | null;
    avgConfidence: number | null;
    avgLatencyMs: number | null;
    // Stored rows including test traffic, so the delete confirmation counts what it removes.
    storedConversations: number;
    storedMessages: number;
}

// `?? null`, not `||`: 0 is a real reading. createdAt has no fallback, so it never sorts as new.
export function mapApiAgentToAgent(apiAgent: ApiAgent): Agent {
    return {
        id: apiAgent.id,
        name: apiAgent.name,
        description: apiAgent.description || null,
        model: apiAgent.model || null,
        createdAt: apiAgent.created_at
            ? apiAgent.created_at.split('T')[0] || apiAgent.created_at
            : null,
        avatarUrl: apiAgent.avatar || undefined,
        conversationCount: apiAgent.conversation_count ?? 0,
        messageCount: apiAgent.message_count ?? 0,
        totalTokensUsed: apiAgent.total_tokens_used ?? 0,
        runs: apiAgent.runs ?? 0,
        answerRate: apiAgent.answer_rate ?? null,
        avgConfidence: apiAgent.avg_confidence ?? null,
        avgLatencyMs: apiAgent.avg_latency_ms ?? null,
        storedConversations: apiAgent.stored_conversations ?? 0,
        storedMessages: apiAgent.stored_messages ?? 0,
    };
}
