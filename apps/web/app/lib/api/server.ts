import 'server-only';

import { cache } from 'react';
import { auth } from '@clerk/nextjs/server';

import { createApiClient, type ApiClient, type ApiAgent } from '../api';

// Built per call: Next shares module state across requests, so a cached client could leak another merchant's data.
export async function serverApi(): Promise<ApiClient> {
    const { getToken } = await auth();
    return createApiClient(getToken);
}

// cache() is per render, so merchants never share a result; it also joins the two layouts' fetches.
export const serverAgents = cache(async (): Promise<ApiAgent[]> => {
    return (await serverApi()).listAgents();
});
