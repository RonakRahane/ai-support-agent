'use client';

import { useEffect, useState } from 'react';
import { API_URL } from '../../lib/api';

const INTERVAL_MS = 60_000;
let known: boolean | null = null;
let checkedAt = 0;

async function check(): Promise<boolean> {
    try {
        // 10 s limit: a hung check counts as offline instead of stacking stuck requests.
        const res = await fetch(`${API_URL}/health`, { cache: 'no-store', signal: AbortSignal.timeout(10_000) });
        return res.ok;
    } catch {
        return false;
    }
}

export function useApiOnline(): boolean | null {
    const [online, setOnline] = useState<boolean | null>(known);
    useEffect(() => {
        let cancelled = false;
        const run = async () => {
            if (Date.now() - checkedAt < INTERVAL_MS && known !== null) { setOnline(known); return; }
            const result = await check();
            known = result; checkedAt = Date.now();
            if (!cancelled) setOnline(result);
        };
        void run();
        const timer = setInterval(run, INTERVAL_MS);
        return () => { cancelled = true; clearInterval(timer); };
    }, []);
    return online;
}
