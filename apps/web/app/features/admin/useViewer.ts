'use client';

// The role only hides UI; the server enforces admin access on every admin route.

import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '@clerk/nextjs';
import { errorMessage, type Viewer } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { atLeast } from '../../lib/roles';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

export interface ViewerState {
    viewer: Viewer | null;
    isPlatformAdmin: boolean;
    loading: boolean;
    failure: string | null;
    reload: () => void;
}

export function useViewer(): ViewerState {
    const { isLoaded, isSignedIn } = useAuth();
    const api = useApi();

    const [viewer, setViewer] = useState<Viewer | null>(null);
    const [loading, setLoading] = useState(true);
    const [failure, setFailure] = useState<string | null>(null);

    const load = useCallback(async (background = false) => {
        if (!isLoaded) return;
        if (!isSignedIn) { setLoading(false); return; }
        if (!background) setLoading(true);
        try {
            // Re-reads on return skip the cache, so a role changed in another tab shows at once.
            setViewer(await api.getViewer({ fresh: background }));
            setFailure(null);
        } catch (err) {
            if (background) return;
            // Fail closed: an error means not an admin.
            setViewer(null);
            setFailure(errorMessage(err));
        } finally {
            if (!background) setLoading(false);
        }
    }, [api, isLoaded, isSignedIn]);

    useEffect(() => { void load(); }, [load]);
    useLiveRefresh(() => { void load(true); }, { watch: ['/api/v1/account'], onReturn: true });

    return {
        viewer,
        isPlatformAdmin: atLeast(viewer?.role, 'super_admin'),
        loading: loading || !isLoaded,
        failure,
        reload: () => { void load(); },
    };
}
