import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import {
    COMPLETE_PARAM,
    CONNECTED_NOTICE,
    callbackOutcome,
    carriesShopifyOutcome,
    completionFailure,
    withoutParam,
} from '../app/features/integrations/shopify.ts';

const read = (path: string) => readFileSync(new URL(`../app/${path}`, import.meta.url), 'utf8');

test('a claim refused for another account says so in one sentence', () => {
    assert.equal(completionFailure(403), 'This install was started from a different account.');
});

test('a used or expired code tells the merchant to connect again', () => {
    assert.equal(completionFailure(404), 'This install link expired — connect again.');
});

test('any other failure is left to the server’s own words', () => {
    assert.equal(completionFailure(500), null);
    assert.equal(completionFailure(0), null);
});

test('stripping the code keeps everything else on the URL', () => {
    assert.equal(withoutParam(`${COMPLETE_PARAM}=abc&tab=stores`, COMPLETE_PARAM), '?tab=stores');
    assert.equal(withoutParam(`${COMPLETE_PARAM}=abc`, COMPLETE_PARAM), '');
    assert.equal(withoutParam('', COMPLETE_PARAM), '');
});

test('a Shopify outcome is recognised wherever it lands, and nothing else is', () => {
    assert.equal(carriesShopifyOutcome(`?${COMPLETE_PARAM}=abc`), true);
    assert.equal(carriesShopifyOutcome('?shopify_error=authorization_failed'), true);
    assert.equal(carriesShopifyOutcome('?shopify=connected'), true);
    assert.equal(carriesShopifyOutcome('?tab=stores'), false);
    assert.equal(carriesShopifyOutcome(''), false);
});

test('a finished install reads the same however it finished', () => {
    assert.deepEqual(callbackOutcome(null, 'connected'), { kind: 'notice', message: CONNECTED_NOTICE });
});

test('the claim goes out with the session, not a cookie', () => {
    const api = read('lib/api/shopify.ts');
    const claim = api.slice(api.indexOf('completeShopifyInstall:'));

    assert.match(claim, /request<ShopifyInstallCompleted>\(getToken, '\/api\/v1\/shopify\/install\/complete'/);
    assert.match(claim, /method: 'POST',\s*body: \{ code \}/);
    assert.doesNotMatch(api, /credentials/, 'the Shopify client asked the browser for cookies');
});

test('the code leaves the address bar before it is posted, and is posted once', () => {
    const hook = read('features/integrations/useInstallCompletion.ts');

    const stripped = hook.indexOf('router.replace(');
    const posted = hook.indexOf('api.completeShopifyInstall(code)');
    assert.ok(stripped > 0 && posted > 0, 'the hook no longer strips or posts the code');
    assert.ok(stripped < posted, 'the code is posted before it leaves the URL, so a reload re-posts it');
    // React may run an effect twice (Strict Mode); the second run must not post the code again.
    assert.match(hook, /if \(!code \|\| posted\.current === code\) return;/);
    assert.match(hook, /setNotice\(CONNECTED_NOTICE\);\s*await load\(\);/);

    assert.match(read('features/integrations/useShopifyConnections.ts'), /useInstallCompletion\(\{ api, setError, setNotice, load \}\)/);
});

test('the old addresses keep the query string, so the code reaches the Shopify page', () => {
    // SHOPIFY_APP_URL points at forwarders; dropping the query string there strands an approved install.
    const legacy = read('components/layout/LegacyAgentRedirect.tsx');
    assert.match(legacy, /const search = window\.location\.search;/);
    assert.match(
        legacy,
        /router\.replace\(target \? `\$\{agentPath\(target\.id, section, sub\)\}\$\{search\}` : `\/agents\$\{search\}`\)/,
        'the fallback to the agent list dropped the query string (2026-10-05)',
    );
    const integrations = read('(dashboard)/agents/[agentId]/integrations/page.tsx');
    assert.match(integrations, /if \(carriesShopifyOutcome\(window\.location\.search\)\)/);
    assert.match(integrations, /agentPath\(agentId, 'integrations', 'shopify'\)\}\$\{window\.location\.search\}/);
});
