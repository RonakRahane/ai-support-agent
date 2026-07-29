'use client';

// A token the API rejects while Clerk accepts it gets a notice, not a redirect, to avoid a sign-in loop.

import { useEffect, useState } from 'react';
import { useAuth, useClerk } from '@clerk/nextjs';

import { onUnauthorized } from '../../lib/api';

export function SessionGuard() {
    const { isLoaded, isSignedIn } = useAuth();
    const clerk = useClerk();
    const [refused, setRefused] = useState(false);

    useEffect(() => onUnauthorized((reason) => {
        if (reason === 'rejected') setRefused(true);
    }), []);

    useEffect(() => {
        if (isLoaded && !isSignedIn) {
            void clerk.redirectToSignIn({ redirectUrl: window.location.href });
        }
    }, [isLoaded, isSignedIn, clerk]);

    if (!refused) return null;
    return (
        <div role="alert" className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-ghost bg-danger/5 px-5 py-2.5 text-[13px] text-danger">
            <span>The server stopped accepting your sign-in, so this page cannot load or save anything.</span>
            <button
                type="button"
                onClick={() => void clerk.redirectToSignIn({ redirectUrl: window.location.href })}
                className="font-medium underline underline-offset-2"
            >
                Sign in again
            </button>
        </div>
    );
}
