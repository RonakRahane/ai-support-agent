import { request, type TokenGetter } from './http';

// Never send an empty agent_id: the server treats it as a filter on an agent with an empty id.
export function analyticsPath(days: number, agentId: string | null, traffic: AnalyticsTraffic = 'customer'): string {
    const query = new URLSearchParams({ days: String(days) });
    if (agentId) query.set('agent_id', agentId);
    if (traffic === 'all') query.set('traffic', 'all');
    return `/api/v1/analytics/summary?${query}`;
}

export type AnalyticsTraffic = 'customer' | 'all';

export interface DailyPoint {
    date: string;
    runs: number;
    answered: number;
    escalated: number;
}

export interface PerAgentRow {
    agent_name: string | null;
    runs: number;
    answer_rate: number | null;
}

// A rate with nothing behind it is null: show a dash, not 0.
export interface AnalyticsSnapshot {
    traffic?: AnalyticsTraffic;
    total_runs: number;
    total_conversations: number;
    answer_rate: number | null;
    escalation_rate: number | null;
    verification_rate: number | null;
    avg_confidence: number | null;
    avg_response_time_sec: number | null;
    // No dollar costs: model spend is shown only on the platform admin pages.
    total_tokens: number;
    tool_calls: number;
    daily_usage: DailyPoint[];
    top_queries: { query: string; count: number }[];
    outcome_breakdown: { outcome: string; count: number }[];
    escalation_reasons: { reason: string; count: number }[];
    escalated_runs?: number;
    per_agent: PerAgentRow[];
    timezone: string;
}

export interface ConversationRow {
    id: string;
    status: string;
    source: string | null;
    preview: string;
    summary: string | null;
    message_count: number;
    confidence: number | null;
    created_at: string | null;
    last_activity: string | null;
}

export type ConversationTraffic = 'customer' | 'internal' | 'all';

export function conversationsPath(
    agentId: string | null, traffic: ConversationTraffic, limit = 50,
): string {
    const query = new URLSearchParams({ limit: String(limit), traffic });
    if (agentId) query.set('agent_id', agentId);
    return `/api/v1/analytics/conversations?${query}`;
}

export function createAnalyticsApi(getToken: TokenGetter) {
    return {
        getAnalytics: (
            days: number, agentId?: string | null,
            options: { fresh?: boolean; traffic?: AnalyticsTraffic } = {},
        ) => request<AnalyticsSnapshot>(
            getToken, analyticsPath(days, agentId ?? null, options.traffic), { fresh: options.fresh },
        ),

        // Never 'all' here: it would put customer chats in the merchant's test history.
        listConversations: (
            agentId: string | null, traffic: ConversationTraffic, limit = 50,
            options: { fresh?: boolean } = {},
        ) => request<ConversationRow[]>(getToken, conversationsPath(agentId, traffic, limit), { fresh: options.fresh }),
    };
}
