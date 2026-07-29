import type { Metadata } from 'next';
import { cookies } from 'next/headers';
import { unstable_rethrow } from 'next/navigation';

import type { ApiAgent } from '../lib/api';
import { serverAgents } from '../lib/api/server';
import { readSizeCookie, SIDEBAR_COOKIE } from '../components/layout/sidebarSize';
import { BRAND } from '../lib/brand';
import Providers from './Providers';

export const metadata: Metadata = {
    title: { template: `%s · ${BRAND}`, default: BRAND },
};

export default async function DashboardLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    // null on failure makes the provider fetch the list itself.
    let agents: ApiAgent[] | null = null;
    try {
        agents = await serverAgents();
    } catch (err) {
        // Lets Next's redirect, notFound and dynamic-render signals pass through instead of being logged.
        unstable_rethrow(err);
        console.error('dashboard shell: server-side agent list failed:', err);
    }

    // Read on the server so the remembered sidebar size draws in the first frame, without a jump.
    const sidebar = readSizeCookie((await cookies()).get(SIDEBAR_COOKIE)?.value);

    return <Providers initialAgents={agents} sidebar={sidebar}>{children}</Providers>;
}
