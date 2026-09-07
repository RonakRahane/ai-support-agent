import type { SubscriptionResponse } from '../../lib/api';

export type AgentRoom =
    | { kind: 'open' }
    | { kind: 'room'; plan: string; limit: number }
    | { kind: 'full'; plan: string; limit: number };

const UNLIMITED = -1;

export function agentRoom(
    subscription: Pick<SubscriptionResponse, 'billing_enabled' | 'plan'>,
    agentCount: number,
): AgentRoom {
    if (!subscription.billing_enabled) return { kind: 'open' };
    const limit = subscription.plan.limits.agents;
    // No limit sent: keep the form open and let the server's refusal explain.
    if (limit === undefined || limit === UNLIMITED) return { kind: 'open' };
    const plan = subscription.plan.name;
    return agentCount < limit ? { kind: 'room', plan, limit } : { kind: 'full', plan, limit };
}
