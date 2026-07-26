'use client';

import { useCallback, useState } from 'react';
import { FRESH, type Freshness } from './freshness';

// seeded: the first figures came with the server-rendered page, so they count as read now.
export function useFreshness(seeded = false) {
    const [freshness, setFreshness] = useState<Freshness>(() => (seeded ? { ...FRESH, readAt: Date.now() } : FRESH));
    const read = useCallback(() => setFreshness({ readAt: Date.now(), failedAt: null }), []);
    const failed = useCallback(
        () => setFreshness((current) => (current.readAt === null ? current : { ...current, failedAt: Date.now() })),
        [],
    );
    return { freshness, read, failed };
}
