'use client';

// The one-time install code leaves the address bar before the request, so a reload or a repeated effect cannot reuse it.

import { useEffect, useRef } from 'react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { ApiError, errorMessage, type ApiClient } from '../../lib/api';
import { COMPLETE_PARAM, CONNECTED_NOTICE, completionFailure, withoutParam } from './shopify';

export interface InstallCompletionDeps {
    api: ApiClient;
    setError: (message: string | null) => void;
    setNotice: (message: string | null) => void;
    load: () => Promise<void>;
}

export function useInstallCompletion({ api, setError, setNotice, load }: InstallCompletionDeps) {
    const searchParams = useSearchParams();
    const router = useRouter();
    const pathname = usePathname();
    const posted = useRef<string | null>(null);

    useEffect(() => {
        const code = searchParams.get(COMPLETE_PARAM);
        if (!code || posted.current === code) return;
        posted.current = code;

        router.replace(`${pathname}${withoutParam(searchParams.toString(), COMPLETE_PARAM)}`, {
            scroll: false,
        });

        void (async () => {
            try {
                await api.completeShopifyInstall(code);
                setNotice(CONNECTED_NOTICE);
                await load();
            } catch (err) {
                const refused = err instanceof ApiError ? completionFailure(err.status) : null;
                setError(refused ?? errorMessage(err));
            }
        })();
    }, [searchParams, router, pathname, api, setError, setNotice, load]);
}
