import { useEffect, useState } from 'react';
import type { KnowledgePrices } from '../../lib/api';
import { useApi } from '../../lib/useApi';

// Null while loading, when billing is off, or when the balance cannot be read.
export function useKnowledgePrices(): KnowledgePrices | null {
    const api = useApi();
    const [prices, setPrices] = useState<KnowledgePrices | null>(null);
    useEffect(() => {
        let live = true;
        api.getCreditBalance()
            .then((balance) => { if (live) setPrices(balance.knowledge_prices ?? null); })
            .catch(() => { if (live) setPrices(null); });
        return () => { live = false; };
    }, [api]);
    return prices;
}
