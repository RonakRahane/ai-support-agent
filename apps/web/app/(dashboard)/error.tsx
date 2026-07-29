'use client';

// Try again clears the read cache first, or a cached bad answer would crash it again.

import { useEffect } from 'react';
import { ErrorState } from '@repo/ui/error-state';

import { clearCache } from '../lib/api/cache';
import { AlertTriangle } from '../components/glyphs';

export default function DashboardError({
    error,
    retry,
}: {
    error: Error & { digest?: string };
    retry: () => void;
}) {
    useEffect(() => { console.error(error); }, [error]);

    return (
        <div className="px-4 md:px-8 py-16 max-w-[720px] mx-auto">
            <ErrorState
                variant="block"
                icon={<AlertTriangle size={15} />}
                title="This page stopped working"
                message="Something failed while the page was being drawn. The rest of the dashboard still works — use the menu, or try this page again."
                detail={error.digest ? `Reference for support: ${error.digest}` : undefined}
                onRetry={() => { clearCache(); retry(); }}
            />
        </div>
    );
}
