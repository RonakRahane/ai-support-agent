'use client';

// Reconnect sends the store's own agent, never the page's, so it cannot move the store.

import { errorMessage, type ApiClient, type ShopifyConnection } from '../../lib/api';

export interface ShopifyActionDeps {
    api: ApiClient;
    agentId: string | null;
    setConnecting: (busy: boolean) => void;
    setBusyId: (id: string | null) => void;
    setError: (message: string | null) => void;
    setNotice: (message: string | null) => void;
    load: () => Promise<void>;
}

export function shopifyActions(deps: ShopifyActionDeps) {
    return { ...installActions(deps), ...connectionActions(deps) };
}

function installActions(deps: ShopifyActionDeps) {
    const { api, agentId, setConnecting, setError, setNotice, load } = deps;

    const connect = async (shopDomain: string) => {
        const domain = shopDomain.trim();
        if (!domain) {
            setError('Enter your store domain, for example acme.myshopify.com');
            return;
        }
        await startInstall(domain, agentId);
    };

    const reconnect = async (connection: ShopifyConnection) => {
        await startInstall(connection.shop_domain, connection.agent_id ?? null);
    };

    const startInstall = async (domain: string, boundAgentId: string | null) => {
        try {
            setConnecting(true);
            setError(null);
            const { install_url } = await api.startShopifyInstall(domain, boundAgentId);
            // Full navigation, not a popup: Shopify's approval screen refuses to render in a cross-origin frame.
            window.location.href = install_url;
        } catch (err) {
            setError(errorMessage(err));
            setConnecting(false);
        }
    };

    const disconnect = async (connection: ShopifyConnection) => {
        try {
            await api.disconnectShopify(connection.id);
            setNotice(`${connection.shop_domain} disconnected.`);
            await load();
        } catch (err) {
            setError(errorMessage(err));
        }
    };

    return { connect, reconnect, disconnect };
}

function connectionActions(deps: ShopifyActionDeps) {
    const { api, setBusyId, setError, setNotice, load } = deps;

    const rebind = async (connection: ShopifyConnection, nextAgentId: string | null) => {
        try {
            setBusyId(connection.id);
            setError(null);
            await api.setShopifyAgent(connection.id, nextAgentId);
            setNotice(
                nextAgentId
                    ? `${connection.shop_domain} now answers for the selected agent. Its policies are being re-imported.`
                    : `${connection.shop_domain} is no longer assigned to one agent.`,
            );
            await load();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusyId(null);
        }
    };

    const check = async (connection: ShopifyConnection) => {
        try {
            setBusyId(connection.id);
            setError(null);
            const result = await api.checkShopifyConnection(connection.id);
            setNotice(
                result.ok
                    ? `${connection.shop_domain} answered — the connection is working.`
                    : (result.detail ?? `${connection.shop_domain} did not answer.`),
            );
            await load();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusyId(null);
        }
    };

    const refresh = async (connection: ShopifyConnection) => {
        try {
            setBusyId(connection.id);
            setError(null);
            const result = await api.refreshShopifyKnowledge(connection.id);
            setNotice(
                result.scheduled
                    ? `Re-importing the store's policies. This page shows each document's status as it finishes.`
                    : `The import could not be scheduled just now. It will run with the next daily refresh.`,
            );
            await load();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusyId(null);
        }
    };

    return { rebind, check, refresh };
}
