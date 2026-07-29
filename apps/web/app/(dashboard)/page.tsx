import { Suspense } from 'react';
import type { Metadata } from 'next';

import { Loading } from '@repo/ui/spinner';

import type { AnalyticsSnapshot } from '../lib/api';
import { serverApi } from '../lib/api/server';
import { DEFAULT_DAYS } from '../features/analytics/scope';
import DashboardClient from './DashboardClient';

export const metadata: Metadata = { title: 'Dashboard' };

// Per-caller data, so this page must never be statically cached.
export const dynamic = 'force-dynamic';

// Behind Suspense so the shell streams at once instead of waiting on the analytics query.
async function SeededDashboard() {
    let initial: AnalyticsSnapshot | null = null;
    try {
        initial = await serverApi().then((api) => api.getAnalytics(DEFAULT_DAYS, null));
    } catch (err) {
        console.error('dashboard seed failed:', err);
    }
    return <DashboardClient initial={initial} />;
}

export default function DashboardPage() {
    return (
        <Suspense fallback={<Loading size={22} pad="py-24" />}>
            <SeededDashboard />
        </Suspense>
    );
}
