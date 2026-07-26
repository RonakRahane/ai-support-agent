import * as Sentry from '@sentry/nextjs';

import { sentryDsn, sentryOptions } from './app/lib/sentry';

export function register() {
    if (sentryDsn) Sentry.init(sentryOptions());
}

export const onRequestError = Sentry.captureRequestError;
