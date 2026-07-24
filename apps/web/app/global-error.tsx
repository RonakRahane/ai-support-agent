'use client';

// Replaces the root layout when it fails, so it renders its own html and body.
// Sets the dark theme by hand, because the theme provider is what failed.

import { useEffect } from 'react';

import './globals.css';
import { BRAND } from './lib/brand';

export default function GlobalError({
    error,
    retry,
}: {
    error: Error & { digest?: string };
    retry: () => void;
}) {
    useEffect(() => {
        console.error(error);
        let saved: string | null = null;
        try { saved = window.localStorage.getItem('theme'); } catch { /* storage can be blocked, so the system setting decides */}
        const dark = saved === 'dark'
            || ((saved === null || saved === 'system') && window.matchMedia('(prefers-color-scheme: dark)').matches);
        document.documentElement.classList.toggle('dark', dark);
    }, [error]);

    return (
        <html lang="en">
            <body className="min-h-screen bg-base px-4 py-24 font-sans text-foreground antialiased">
                <title>{`Something went wrong · ${BRAND}`}</title>
                <div className="mx-auto max-w-[560px] space-y-3">
                    <h1 className="text-[18px] font-semibold">Something went wrong</h1>
                    <p className="text-[14px] leading-relaxed text-muted">
                        The dashboard failed to start. Try again; if it keeps happening, reload the page.
                    </p>
                    {error.digest ? <p className="text-[12px] text-muted">Reference for support: {error.digest}</p> : null}
                    <div className="flex gap-2 pt-2">
                        <button type="button" onClick={() => retry()} className="h-9 rounded-lg bg-button px-3.5 text-[13px] text-button-text hover:opacity-90">
                            Try again
                        </button>
                        <button type="button" onClick={() => window.location.reload()} className="h-9 rounded-lg border border-ghost px-3.5 text-[13px] hover:bg-surface-hover">
                            Reload the page
                        </button>
                    </div>
                </div>
            </body>
        </html>
    );
}
