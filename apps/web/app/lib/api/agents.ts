import { request, type TokenGetter } from './http';

export interface ApiAgent {
    id: string;
    user_id: string;
    name: string;
    description?: string | null;
    system_prompt?: string | null;
    model: string;
    avatar?: string | null;
    is_active: boolean;
    config?: Record<string, any> | null;
    guardrails?: Record<string, { outbound: boolean; inbound: boolean }>;
    created_at: string;
    updated_at: string;
    temperature: number;
    escalation_threshold: number;
    support_available: boolean;
    support_available_at: string | null;
    escalation_alerts_enabled: boolean;
    escalation_email: string | null;
    conversation_count: number;
    message_count: number;
    total_tokens_used: number;
    runs: number;
    // null when there is no run to average, never 0.
    answer_rate: number | null;
    avg_confidence: number | null;
    avg_latency_ms: number | null;
    stored_conversations: number;
    stored_messages: number;
}

export interface AvailableModel {
    model_id: string;
    display_name: string;
    provider: string;
    is_default: boolean;
    tier: 'basic' | 'pro';
    credits_per_message: number;
    // The account's plan may not use it: listed so the merchant sees what an upgrade adds, never selectable.
    locked: boolean;
    available_on: string[];
}

export function createAgentsApi(getToken: TokenGetter) {
    return {
        listAgents: (options: { fresh?: boolean } = {}) =>
            request<ApiAgent[]>(getToken, '/api/v1/agents', options),

        createAgent: (data: { name: string; description?: string; system_prompt?: string; model?: string }) =>
            request<ApiAgent>(getToken, '/api/v1/agents', {
                method: 'POST',
                body: data,
            }),

        // Not for the agent-shell check: an unchecked URL id here would reveal which ids exist.
        getAgent: (agentId: string, options: { fresh?: boolean } = {}) =>
            request<ApiAgent>(getToken, `/api/v1/agents/${encodeURIComponent(agentId)}`, options),

        updateAgent: (agentId: string, updates: Partial<ApiAgent>) =>
            request<ApiAgent>(getToken, `/api/v1/agents/${encodeURIComponent(agentId)}`, {
                method: 'PUT',
                body: updates,
            }),

        deleteAgent: (agentId: string) =>
            request<void>(getToken, `/api/v1/agents/${encodeURIComponent(agentId)}`, {
                method: 'DELETE',
            }),

        // Origins use their own endpoint: this PUT replaces config wholesale and would wipe the allowlist.
        getAgentOrigins: (agentId: string, options: { fresh?: boolean } = {}) =>
            request<{ origins: string[] }>(
                getToken, `/api/v1/agents/${encodeURIComponent(agentId)}/origins`, options,
            ),

        setAgentOrigins: (agentId: string, origins: string[]) =>
            request<{ origins: string[] }>(
                getToken, `/api/v1/agents/${encodeURIComponent(agentId)}/origins`,
                { method: 'PUT', body: { origins } },
            ),

        listAvailableModels: () =>
            request<AvailableModel[]>(getToken, '/api/v1/agents/available-models'),
    };
}
