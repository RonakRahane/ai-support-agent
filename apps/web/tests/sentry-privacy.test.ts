import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import { scrubBreadcrumb, scrubEvent, sentryOptions } from '../app/lib/sentry.ts';

const read = (path: string) => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8');

test('a report keeps no body, cookies, query string, user or auth header', () => {
    const event = scrubEvent({
        type: undefined,
        request: {
            url: 'https://app.example.com/agents/a1/activity',
            data: { reply: 'Hi Sam, order #1003 ships today' },
            cookies: { __session: 'secret' },
            query_string: 'email=sam@example.com',
            headers: { Authorization: 'Bearer abc', 'User-Agent': 'Mozilla' },
        },
        user: { email: 'sam@example.com' },
    } as Parameters<typeof scrubEvent>[0]);

    assert.equal(event.request?.data, undefined);
    assert.equal(event.request?.cookies, undefined);
    assert.equal(event.request?.query_string, undefined);
    assert.deepEqual(event.request?.headers, { 'User-Agent': 'Mozilla' });
    assert.equal(event.user, undefined);
    assert.doesNotMatch(JSON.stringify(event), /sam@example\.com|#1003|Bearer/);
});

test('console lines are dropped and breadcrumbs lose their URLs', () => {
    assert.equal(scrubBreadcrumb({ category: 'console', message: 'reply to sam@example.com' }), null);
    const fetched = scrubBreadcrumb({ category: 'fetch', data: { url: 'https://api/x?email=sam@example.com' } });
    assert.equal(fetched?.data, undefined);
});

test('personal data and tracing stay off, and no session replay is configured', () => {
    const options = sentryOptions();
    assert.equal(options.sendDefaultPii, false);
    assert.equal(options.tracesSampleRate, 0);
    for (const file of ['app/lib/sentry.ts', 'instrumentation.ts', 'instrumentation-client.ts']) {
        assert.doesNotMatch(read(file), /replayIntegration|Replay\(/, `${file} turns on session replay`);
    }
});
