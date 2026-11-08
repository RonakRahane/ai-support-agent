'use client';

import * as Sentry from '@sentry/nextjs';
import { sentryDsn, sentryOptions } from '@/lib/sentry';

if (typeof window !== 'undefined' && sentryDsn) {
    Sentry.init(sentryOptions());
}

export function SentryClientInit() {
    return null;
}
