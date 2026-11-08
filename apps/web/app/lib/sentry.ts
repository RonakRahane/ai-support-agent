// Errors only, no customer data; there is no session replay, which would record customers' messages.

import type { Breadcrumb, ErrorEvent } from '@sentry/nextjs';

export const sentryDsn = process.env.NEXT_PUBLIC_SENTRY_DSN || process.env.SENTRY_DSN || '';

const KEPT_HEADERS = new Set(['user-agent', 'content-type', 'x-request-id']);

export function scrubEvent(event: ErrorEvent): ErrorEvent {
    if (event.request) {
        delete event.request.data;
        delete event.request.cookies;
        delete event.request.query_string;
        const headers = event.request.headers ?? {};
        event.request.headers = Object.fromEntries(
            Object.entries(headers).filter(([name]) => KEPT_HEADERS.has(name.toLowerCase())),
        );
    }
    delete event.user;
    return event;
}

// Console lines and request URLs can hold an email or a customer's message, so neither is kept.
export function scrubBreadcrumb(crumb: Breadcrumb): Breadcrumb | null {
    if (crumb.category === 'console') return null;
    delete crumb.data;
    return crumb;
}

export function sentryOptions() {
    return {
        dsn: sentryDsn,
        // Vercel sets this to production or preview; anything else is a local run.
        environment: process.env.NEXT_PUBLIC_VERCEL_ENV ?? 'development',
        sendDefaultPii: false,
        tracesSampleRate: 0,
        beforeSend: scrubEvent,
        beforeBreadcrumb: scrubBreadcrumb,
    };
}
