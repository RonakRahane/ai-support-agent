'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { Button } from '@repo/ui/button';
import { ErrorState } from '@repo/ui/error-state';

import { AlertTriangle } from './components/glyphs';

export default function RootError({
    error,
    retry,
}: {
    error: Error & { digest?: string };
    retry: () => void;
}) {
    useEffect(() => { console.error(error); }, [error]);

    return (
        <main className="min-h-screen bg-base px-4 py-24">
            <div className="mx-auto max-w-[640px]">
                <ErrorState
                    variant="block"
                    icon={<AlertTriangle size={15} />}
                    title="Something went wrong"
                    message="This page failed while it was being drawn. Try it again, or start from your agents."
                    detail={error.digest ? `Reference for support: ${error.digest}` : undefined}
                    onRetry={retry}
                />
                <div className="mt-4">
                    <Link href="/agents"><Button variant="ghost">All agents</Button></Link>
                </div>
            </div>
        </main>
    );
}
