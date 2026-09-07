import { request, type TokenGetter } from './http';

export interface PlanLimits {
    conversations_per_month: number;
    credits_per_month?: number;
    documents: number;
    stores: number;
    trace_retention_days: number;
    crawl_pages?: number;
    agents?: number;
    memory_entries?: number;
    domains?: number;
    note_chars?: number;
    storage_mb?: number;
}

export interface PlanFeatures {
    self_improvement: boolean;
    powered_by_badge: boolean;
}

export interface Plan {
    slug: string;
    name: string;
    price_usd_month: number;
    limits: PlanLimits;
    features?: PlanFeatures;
}

export interface UsageBlock {
    used: number;
    limit: number;
    unlimited: boolean;
    remaining: number;
    percent_used: number;
}

export interface SubscriptionResponse {
    billing_enabled: boolean;
    subscription: {
        status: string;
        plan_slug: string;
        cancel_at_period_end: boolean;
        current_period_end: string | null;
    };
    plan: Plan;
    period: string;
    usage: {
        conversations: UsageBlock;
        documents: UsageBlock;
        storage?: UsageBlock;
    };
    credits: CreditSummary;
}

// One part of the balance: carried over from earlier months, or one kind of movement this month.
export interface StatementLine {
    line: string;
    amount: number;
}

// unlimited is a flag, not a big number; period is the UTC credit month, not the billing cycle.
export interface CreditSummary {
    plan: string;
    period: string;
    balance: number;
    allocated: number;
    consumed: number;
    purchased: number;
    unlimited: boolean;
    percent_used: number;
    level: string;
    unit: string;
    movements: Record<string, number>;
    // The parts of the balance in statement order; they add up to balance.
    statement?: StatementLine[];
}

export interface TopUpPack {
    slug: string;
    name: string;
    credits: number;
    price_usd?: number;
}

export interface KnowledgePrices {
    crawl_page: number;
    embedding_chunk: number;
}

export interface CreditBalance extends CreditSummary {
    billing_enabled: boolean;
    knowledge_prices?: KnowledgePrices;
    projection: {
        window_days: number;
        days_remaining: number | null;
        message_credits?: number | null;
    };
    top_up_packs: TopUpPack[];
}

export interface CreditLedgerEntry {
    id: string;
    entry_type: string;
    amount: number;
    balance_after: number;
    reason: string;
    reference_type: string | null;
    reference_id: string | null;
    period: string;
    created_at: string | null;
    line?: string;
}

export interface CreditUsageResponse {
    days: number;
    timezone: string;
    // credits_owed: what the day's answers cost at each run's model price.
    messages_per_day: { date: string; messages: number; credits_owed?: number }[];
    // message_credits: the day's charges for answers alone.
    credits_per_day: { date: string; credits: number; message_credits?: number }[];
}

export function createBillingApi(getToken: TokenGetter) {
    return {
        listPlans: () => request<{ plans: Plan[] }>(getToken, '/api/v1/billing/plans'),

        getSubscription: (options: { fresh?: boolean } = {}) =>
            request<SubscriptionResponse>(getToken, '/api/v1/billing/subscription', { fresh: options.fresh }),

        createCheckout: (planSlug: string) =>
            request<{ checkout_url: string; checkout_id: string; changed: boolean; plan_slug: string | null }>(getToken, '/api/v1/billing/checkout', {
                method: 'POST',
                body: { plan_slug: planSlug },
            }),

        openBillingPortal: () =>
            request<{ portal_url: string }>(getToken, '/api/v1/billing/portal', {
                method: 'POST',
            }),

        getCreditBalance: (options: { fresh?: boolean } = {}) =>
            request<CreditBalance>(getToken, '/api/v1/credits/balance', { fresh: options.fresh }),

        getCreditLedger: (limit = 25, options: { fresh?: boolean } = {}) =>
            request<{ entries: CreditLedgerEntry[]; limit: number; offset: number }>(
                getToken,
                `/api/v1/credits/ledger?limit=${limit}`,
                { fresh: options.fresh },
            ),

        getCreditUsage: (days = 30, options: { fresh?: boolean } = {}) =>
            request<CreditUsageResponse>(getToken, `/api/v1/credits/usage?days=${days}`, { fresh: options.fresh }),

        // Grants nothing itself: credits arrive when Polar confirms the payment through the webhook.
        createTopUpCheckout: (packSlug: string) =>
            request<{ checkout_url: string; checkout_id: string; credits: number }>(
                getToken,
                '/api/v1/credits/top-up',
                { method: 'POST', body: { pack_slug: packSlug } },
            ),
    };
}
