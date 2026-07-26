'use client';

// Clerk's getToken changes on every render, so the client reads it through a ref.

import { useMemo, useRef } from 'react';
import { useAuth } from '@clerk/nextjs';

import { createApiClient, type ApiClient } from './api';

export function useApi(): ApiClient {
    const { getToken } = useAuth();

    const latest = useRef(getToken);
    latest.current = getToken;

    return useMemo(() => createApiClient(() => latest.current()), []);
}
