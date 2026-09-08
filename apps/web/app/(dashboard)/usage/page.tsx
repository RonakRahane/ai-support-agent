// The subscription is read in the browser because it answers 503 when billing is off.

import { Suspense } from 'react';
import type { Metadata } from 'next';

import { Loading } from '@repo/ui/spinner';

import type { AnalyticsSnapshot } from '../../lib/api';
import { serverApi } from '../../lib/api/server';
import UsageClient from './UsageClient';

export const metadata: Metadata = { title: 'Usage' };
export const dynamic = 'force-dynamic';

// Must equal USAGE_DEFAULT_DAYS; not imported, since a client module's export is a proxy on the server.
const SEED_DAYS = 30;

async function SeededUsage() {
    let initial: AnalyticsSnapshot | null = null;
    try {
        initial = await serverApi().then((api) => api.getAnalytics(SEED_DAYS, null));
    } catch (err) {
        console.error('usage seed failed:', err);
    }
    return <UsageClient initial={initial} />;
}

export default function UsagePage() {
    return (
        <Suspense fallback={<Loading size={22} pad="py-24" />}>
            <SeededUsage />
        </Suspense>
    );
}
