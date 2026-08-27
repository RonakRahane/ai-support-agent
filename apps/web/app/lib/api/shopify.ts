import { request, type TokenGetter } from './http';

export interface ShopifyScopeGap {
    scope: string;
    tools: string[];
}

export interface ShopifyStoreDocument {
    id: string;
    title: string;
    status: string;
    chunk_count: number;
    failure_reason: string | null;
    indexed_at: string | null;
    kind: string;
}

export interface ShopifyStoreKnowledge {
    documents: ShopifyStoreDocument[];
    indexed_at: string | null;
}

export interface ShopifyConnection {
    id: string;
    agent_id?: string | null;
    shop_domain: string;
    shop_name: string | null;
    status: 'active' | 'revoked' | 'error';
    scopes: string[];
    scope_gaps: ShopifyScopeGap[];
    last_error: string | null;
    installed_at: string | null;
    last_verified_at: string | null;
    knowledge: ShopifyStoreKnowledge;
}

export interface ShopifyConnectionsResponse {
    configured: boolean;
    commerce_tools_enabled: boolean;
    connections: ShopifyConnection[];
}

export interface ShopifyHealthResult {
    id: string;
    ok: boolean;
    status: string;
    detail: string | null;
    last_verified_at: string | null;
}

export interface ShopifyKnowledgeRefresh {
    id: string;
    scheduled: boolean;
    agent_id: string | null;
    knowledge: ShopifyStoreKnowledge;
}

export interface ShopifyInstallCompleted {
    status: 'connected';
    id: string;
    shop_domain: string;
    agent_id: string | null;
}

export function createShopifyApi(getToken: TokenGetter) {
    return {
        getShopifyConnections: () =>
            request<ShopifyConnectionsResponse>(getToken, '/api/v1/shopify/connections'),

        startShopifyInstall: (shopDomain: string, agentId?: string | null) =>
            request<{ install_url: string }>(getToken, '/api/v1/shopify/install', {
                method: 'POST',
                body: { shop_domain: shopDomain, agent_id: agentId || null },
            }),

        // Only the account that started the install can claim it; a used or expired code is a 404.
        completeShopifyInstall: (code: string) =>
            request<ShopifyInstallCompleted>(getToken, '/api/v1/shopify/install/complete', {
                method: 'POST',
                body: { code },
            }),

        disconnectShopify: (connectionId: string) =>
            request<{ status: string }>(
                getToken,
                `/api/v1/shopify/connections/${encodeURIComponent(connectionId)}`,
                { method: 'DELETE' },
            ),

        // The only call that changes a binding; a reconnect never re-points a store's tools.
        setShopifyAgent: (connectionId: string, agentId: string | null) =>
            request<{ id: string; shop_domain: string; agent_id: string | null }>(
                getToken,
                `/api/v1/shopify/connections/${encodeURIComponent(connectionId)}/agent`,
                { method: 'PUT', body: { agent_id: agentId } },
            ),

        checkShopifyConnection: (connectionId: string) =>
            request<ShopifyHealthResult>(
                getToken,
                `/api/v1/shopify/connections/${encodeURIComponent(connectionId)}/check`,
                { method: 'POST' },
            ),

        refreshShopifyKnowledge: (connectionId: string) =>
            request<ShopifyKnowledgeRefresh>(
                getToken,
                `/api/v1/shopify/connections/${encodeURIComponent(connectionId)}/knowledge/refresh`,
                { method: 'POST' },
            ),
    };
}
