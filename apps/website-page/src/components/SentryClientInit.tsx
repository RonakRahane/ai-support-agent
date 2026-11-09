'use client';

import * as Sentry from '@sentry/nextjs';
import { sentryDsn, sentryOptions } from '@/lib/sentry';

declare global {
    interface Window {
        Sentry?: typeof Sentry;
    }
}

if (typeof window !== 'undefined' && sentryDsn) {
    Sentry.init(sentryOptions());
    window.Sentry = Sentry;
}

export function SentryClientInit() {
    return null;
}
