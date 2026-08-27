'use client';

import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import {
    errorMessage,
    type ShopifyConnection,
    type ShopifyConnectionsResponse,
} from '../../lib/api';
import { useAgent } from '../../components/layout/AgentContext';
import { callbackOutcome, installAgentId } from './shopify';
import { shopifyActions } from './shopifyActions';
import { useInstallCompletion } from './useInstallCompletion';
import { useApi } from '../../lib/useApi';

export function useShopifyConnections() {
    const api = useApi();
    const { activeAgentId } = useAgent();
    const searchParams = useSearchParams();

    const [data, setData] = useState<ShopifyConnectionsResponse | null>(null);
    const [loading, setLoading] = useState(true);
    const [connecting, setConnecting] = useState(false);
    const [busyId, setBusyId] = useState<string | null>(null);
    const [selectedAgentId, setSelectedAgentId] = useState<string | undefined>(undefined);
    const [error, setError] = useState<string | null>(null);
    const [notice, setNotice] = useState<string | null>(null);
    const [pendingDisconnect, setPendingDisconnect] = useState<ShopifyConnection | null>(null);

    const load = useCallback(async () => {
        try {
            setLoading(true);
            setError(null);
            setData(await api.getShopifyConnections());
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setLoading(false);
        }
    }, [api]);

    useEffect(() => {
        load();
    }, [load]);

    useEffect(() => {
        if (activeAgentId) {
            setSelectedAgentId(activeAgentId);
        }
    }, [activeAgentId]);

    useEffect(() => {
        const outcome = callbackOutcome(
            searchParams.get('shopify_error'),
            searchParams.get('shopify'),
        );
        if (outcome.kind === 'error') setError(outcome.message);
        if (outcome.kind === 'notice') setNotice(outcome.message);
    }, [searchParams]);

    useInstallCompletion({ api, setError, setNotice, load });

    const actions = shopifyActions({
        api,
        agentId: installAgentId(selectedAgentId, activeAgentId),
        setConnecting,
        setBusyId,
        setError,
        setNotice,
        load,
    });

    return {
        data,
        loading,
        connecting,
        busyId,
        error,
        notice,
        selectedAgentId: selectedAgentId ?? activeAgentId ?? '',
        setSelectedAgentId,
        setError,
        setNotice,
        load,
        ...actions,
        pendingDisconnect,
        askToDisconnect: setPendingDisconnect,
        cancelDisconnect: () => setPendingDisconnect(null),
        confirmDisconnect: async () => {
            const connection = pendingDisconnect;
            setPendingDisconnect(null);
            if (connection) await actions.disconnect(connection);
        },
    };
}
