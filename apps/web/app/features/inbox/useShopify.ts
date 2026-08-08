'use client';

import { useEffect, useState } from 'react';
import { errorMessage, type ShopifyConnection } from '../../lib/api';
import { useApi } from '../../lib/useApi';

export interface ShopifyContext {
    configured: boolean;
    connections: ShopifyConnection[];
    loaded: boolean;
    error: string | null;
}

export function useShopify(): ShopifyContext {
    const api = useApi();
    const [state, setState] = useState<ShopifyContext>({
        configured: false, connections: [], loaded: false, error: null,
    });

    useEffect(() => {
        let cancelled = false;
        (async () => {
            try {
                const res = await api.getShopifyConnections();
                if (cancelled) return;
                setState({
                    configured: res.configured,
                    connections: res.connections.filter((c) => c.status === 'active'),
                    loaded: true,
                    error: null,
                });
            } catch (err) {
                if (cancelled) return;
                setState({ configured: false, connections: [], loaded: true, error: errorMessage(err) });
            }
        })();
        return () => { cancelled = true; };
    }, [api]);

    return state;
}
