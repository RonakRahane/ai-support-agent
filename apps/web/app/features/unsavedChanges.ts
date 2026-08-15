'use client';

// Covers tab close and in-app links only; router.push calls from buttons are not covered.

import { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';

export interface UnsavedGuard {
    pending: string | null;
    discard: () => void;
    keep: () => void;
}

export function useUnsavedChanges(dirty: boolean): UnsavedGuard {
    const router = useRouter();
    const [pending, setPending] = useState<string | null>(null);

    useEffect(() => {
        if (!dirty) return;

        const onBeforeUnload = (event: BeforeUnloadEvent) => {
            // Browsers ignore the text; returning any value is what shows the prompt.
            event.preventDefault();
            event.returnValue = '';
        };

        const onClick = (event: MouseEvent) => {
            if (event.defaultPrevented || event.button !== 0) return;
            if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

            const anchor = (event.target as HTMLElement | null)?.closest?.('a[href]');
            if (!(anchor instanceof HTMLAnchorElement)) return;
            if (anchor.target && anchor.target !== '_self') return;
            if (anchor.hasAttribute('download')) return;

            const href = anchor.getAttribute('href') ?? '';
            if (!href.startsWith('/')) return;
            if (href === window.location.pathname) return;

            event.preventDefault();
            setPending(href);
        };

        window.addEventListener('beforeunload', onBeforeUnload);
        // Capture phase: Next's Link has already navigated by the bubble phase.
        document.addEventListener('click', onClick, true);
        return () => {
            window.removeEventListener('beforeunload', onBeforeUnload);
            document.removeEventListener('click', onClick, true);
        };
    }, [dirty]);

    useEffect(() => {
        if (!dirty && pending) {
            const href = pending;
            setPending(null);
            router.push(href);
        }
    }, [dirty, pending, router]);

    const discard = useCallback(() => {
        const href = pending;
        setPending(null);
        if (href) router.push(href);
    }, [pending, router]);

    const keep = useCallback(() => setPending(null), []);

    return { pending, discard, keep };
}
