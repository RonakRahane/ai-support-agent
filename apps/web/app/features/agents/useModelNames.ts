'use client';

// Until the catalogue loads, or if it fails, names fall back to the tidied id.

import { useEffect, useState } from 'react';
import { useApi } from '../../lib/useApi';

export function useModelNames(): Record<string, string> {
    const api = useApi();
    const [names, setNames] = useState<Record<string, string>>({});
    useEffect(() => {
        let cancelled = false;
        api.listAvailableModels()
            .then((models) => {
                if (!cancelled) setNames(Object.fromEntries(models.map((m) => [m.model_id, m.display_name])));
            })
            .catch(() => {});
        return () => { cancelled = true; };
    }, [api]);
    return names;
}
