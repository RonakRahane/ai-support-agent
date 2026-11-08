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

export function scrubBreadcrumb(crumb: Breadcrumb): Breadcrumb | null {
    if (crumb.category === 'console') return null;
    delete crumb.data;
    return crumb;
}

export function sentryOptions() {
    return {
        dsn: sentryDsn,
        environment: process.env.NEXT_PUBLIC_VERCEL_ENV ?? 'development',
        sendDefaultPii: false,
        tracesSampleRate: 0,
        beforeSend: scrubEvent,
        beforeBreadcrumb: scrubBreadcrumb,
    };
}
