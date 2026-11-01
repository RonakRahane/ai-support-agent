// Admin routes are guarded on the server; getViewer and updateWorkspace touch only the caller's account.

import { request, type TokenGetter } from './http';
import type { KnowledgePrices } from './billing';

export interface Viewer {
    id: string;
    email: string | null;
    role: string;
    display_timezone: string;
    workspace_name: string | null;
    created_at: string | null;
}

export interface WorkspaceSettings {
    workspace_name?: string | null;
    display_timezone?: string;
}

export interface OpsSignal {
    name: string;
    value: number | null;
    unit: string;
    // (string & {}) allows future statuses but keeps autocomplete for the known ones.
    status: 'ok' | 'warning' | 'critical' | 'unknown' | 'informational' | (string & {});
    meaning: string;
    alert_when: string;
    scope?: 'window' | 'platform' | 'process' | (string & {});
    labels?: Record<string, string>;
    runbook?: string | null;
}

export interface OpsProcess {
    id: string;
    host: string;
    pid: number;
    started_at: string;
    uptime_seconds: number;
}

export interface OpsSnapshot {
    generated_at: string;
    window_minutes: number;
    status: OpsSignal['status'];
    alerts: OpsSignal[];
    signals: OpsSignal[];
    // Server reads that failed; their signals are missing from this snapshot.
    missing?: string[];
    process?: OpsProcess;
    detail: {
        runs?: Record<string, number | null>;
        circuits?: unknown;
        pool?: Record<string, number> | null;
    };
}

export interface LLMModelAdmin {
    id: string;
    model_id: string;
    display_name: string;
    provider: string;
    description: string | null;
    input_cost_per_1m: number;
    output_cost_per_1m: number;
    is_enabled: boolean;
    is_default: boolean;
    sort_order: number;
    tier: 'basic' | 'pro';
    credits_per_message: number;
    // Plan slugs that may use the model; null is every plan.
    allowed_plans: string[] | null;
    // Reasoning effort sent to OpenRouter verbatim. null = use server env default.
    reasoning_effort: string | null;
    created_at: string | null;
    updated_at: string | null;
}

export interface RateLimitCeiling {
    dimension: string;
    burst: number;
    per_minute: number;
    plan_scaled: boolean;
}

export interface RateLimitReport {
    enabled: boolean;
    trusted_proxy_hops: number;
    plan_multipliers: Record<string, number>;
    plan_multipliers_apply_to: string[];
    endpoint_classes: Record<string, RateLimitCeiling[]>;
    process_totals: Record<string, number>;
    // Seconds since this process last let a request through unmetered; null if never.
    failed_open_seconds_ago?: number | null;
}

export function createAdminApi(getToken: TokenGetter) {
    return {
        // Not an admin route: any caller reads their own row to decide whether to show the admin console.
        getViewer: (options: { fresh?: boolean } = {}) => request<Viewer>(getToken, '/api/v1/account/me', options),

        updateWorkspace: (changes: WorkspaceSettings) =>
            request<Viewer>(getToken, '/api/v1/account/me', { method: 'PATCH', body: changes }),

        getOpsSnapshot: (windowMinutes?: number, options: { fresh?: boolean } = {}) =>
            request<OpsSnapshot>(
                getToken,
                '/api/v1/metrics' + (windowMinutes ? `?window_minutes=${windowMinutes}` : ''),
                { fresh: options.fresh },
            ),

        getRateLimits: (options: { fresh?: boolean } = {}) =>
            request<RateLimitReport>(getToken, '/api/v1/admin/rate-limits', { fresh: options.fresh }),

        listAdminModels: () =>
            request<LLMModelAdmin[]>(getToken, '/api/v1/admin/models'),

        createAdminModel: (data: Omit<LLMModelAdmin, 'id' | 'created_at' | 'updated_at'>) =>
            request<LLMModelAdmin>(getToken, '/api/v1/admin/models', {
                method: 'POST',
                body: data,
            }),

        updateAdminModel: (id: string, data: Partial<Omit<LLMModelAdmin, 'id' | 'model_id' | 'created_at' | 'updated_at'>>) =>
            request<LLMModelAdmin>(getToken, '/api/v1/admin/models/' + encodeURIComponent(id), {
                method: 'PUT',
                body: data,
            }),

        deleteAdminModel: (id: string) =>
            request<void>(getToken, '/api/v1/admin/models/' + encodeURIComponent(id), {
                method: 'DELETE',
            }),

        listCreditPrices: () => request<KnowledgePrices>(getToken, '/api/v1/admin/credit-prices', { fresh: true }),
        setCreditPrice: (operation: keyof KnowledgePrices, credits: number) =>
            request<KnowledgePrices>(getToken, '/api/v1/admin/credit-prices/' + encodeURIComponent(operation), {
                method: 'PATCH',
                body: { credits },
            }),

        listAdminPlans: () => request<AdminPlansResponse>(getToken, '/api/v1/admin/plans'),
        patchAdminPlan: (slug: string, changes: AdminPlanPatch) =>
            request<AdminPlan>(getToken, '/api/v1/admin/plans/' + encodeURIComponent(slug), {
                method: 'PATCH',
                body: changes,
            }),
    };
}

// null means the code default and -1 means unlimited.
export const PLAN_LIMIT_FIELDS = [
    'max_conversations_month', 'max_documents', 'max_stores', 'trace_retention_days',
    'max_crawl_pages', 'max_agents', 'max_memory_entries', 'max_domains', 'max_note_chars',
    'max_storage_mb',
] as const;
export type PlanLimitField = (typeof PLAN_LIMIT_FIELDS)[number];

export interface AdminPlan {
    id: string;
    slug: string;
    kind: 'plan' | 'topup';
    name: string;
    price_usd_month: number | null;
    price_usd: number | null;
    credits: number | null;
    polar_product_id: string | null;
    limits: Record<PlanLimitField, number | null>;
    defaults: Record<PlanLimitField, number> | null;
    self_improvement: boolean | null;
    powered_by_badge: boolean | null;
    sort_order: number | null;
    is_active: boolean;
    updated_at: string | null;
}

export interface AdminPlansResponse {
    plans: AdminPlan[];
    internal: { slug: string; name: string; limits: Record<string, number> };
    builtin_slugs: string[];
}

export type AdminPlanPatch = Partial<
    Pick<AdminPlan, 'name' | 'price_usd_month' | 'price_usd' | 'credits' | 'polar_product_id' | 'self_improvement' | 'powered_by_badge' | 'sort_order' | 'is_active'>
    & Record<PlanLimitField, number | null>
>;
