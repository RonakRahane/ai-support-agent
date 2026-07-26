import { sentryDsn, sentryOptions } from './app/lib/sentry';

if (sentryDsn) {
    void import('@sentry/nextjs').then((Sentry) => Sentry.init(sentryOptions()));
}
