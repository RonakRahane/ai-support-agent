import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import {
    MAX_ORIGINS,
    admits,
    canWriteOrigins,
    describeProblem,
    matches,
    nextOriginsAfterAdd,
    nextOriginsAfterRemove,
    normaliseEntry,
    normaliseOrigin,
} from '../app/(dashboard)/agents/[agentId]/settings/deploy/originRules.ts';

test('a bare hostname becomes an https origin', () => {
    assert.equal(normaliseOrigin('shop.example.com'), 'https://shop.example.com');
});

test('the path, the query and the trailing slash are not part of an origin', () => {
    for (const typed of [
        'https://shop.example.com/',
        'https://shop.example.com/checkout',
        'https://shop.example.com/?utm=1',
    ]) {
        assert.equal(normaliseOrigin(typed), 'https://shop.example.com', typed);
    }
});

test('case is not part of an origin', () => {
    assert.equal(normaliseOrigin('HTTPS://Shop.Example.COM'), 'https://shop.example.com');
});

test('a default port is dropped and a real one is kept', () => {
    assert.equal(normaliseOrigin('https://shop.example.com:443'), 'https://shop.example.com');
    assert.equal(normaliseOrigin('http://shop.example.com:80'), 'http://shop.example.com');
    assert.equal(normaliseOrigin('http://localhost:3000'), 'http://localhost:3000');
});

test('anything a browser could not send as an Origin is refused', () => {
    // null is what a sandboxed iframe sends; treating it as a wildcard would make the check no check.
    for (const bad of ['', '   ', 'null', 'NULL', 'ftp://shop.example.com', 'file:///etc/passwd', 'not a url', 'shop .com']) {
        assert.equal(normaliseOrigin(bad), null, JSON.stringify(bad));
    }
});

test('an entry with a scheme admits only that exact origin', () => {
    assert.ok(matches('https://shop.example.com', 'https://shop.example.com'));
    assert.ok(!matches('https://shop.example.com', 'http://shop.example.com'), 'a typed scheme must match');
    assert.ok(!matches('https://shop.example.com', 'https://shop.example.com:8443'), 'port must match');
    assert.ok(!matches('https://shop.example.com', 'https://other.example.com'));
});

test('a wildcard admits subdomains and stops at the label boundary', () => {
    assert.ok(matches('*.example.com', 'https://shop.example.com'));
    assert.ok(matches('*.example.com', 'https://a.b.example.com'));

    assert.ok(
        !matches('*.example.com', 'https://evilexample.com'),
        'a wildcard matched a domain that merely ends with the same letters',
    );

    assert.ok(!matches('*.example.com', 'https://example.com'));
});

test('a wildcard survives being normalised for storage', () => {
    assert.equal(normaliseEntry('*.example.com'), '*.example.com');
    assert.equal(normaliseEntry('http://*.example.com'), 'http://*.example.com');
    assert.ok(matches(normaliseEntry('*.example.com') ?? '', 'https://shop.example.com'));
    assert.ok(matches(normaliseEntry('*.example.com') ?? '', 'http://shop.example.com'));
});

test('an entry typed without a scheme is stored without one', () => {
    assert.equal(normaliseEntry('localhost:3001'), 'localhost:3001');
    assert.equal(normaliseEntry('Shop.Example.com/checkout'), 'shop.example.com');
    assert.equal(normaliseEntry('shop.example.com:443'), 'shop.example.com', 'a default port is no port');
    assert.equal(normaliseEntry('shop.example.com:8443'), 'shop.example.com:8443');
});

test('a bare entry admits the host on either scheme', () => {
    assert.ok(matches('localhost:3001', 'http://localhost:3001'));
    assert.ok(matches('localhost:3001', 'https://localhost:3001'));
    assert.ok(!matches('localhost:3001', 'http://localhost:3002'));
    assert.ok(matches('shop.example.com', 'http://shop.example.com'));
});

test('a space is refused with the fix spelled out', () => {
    assert.equal(normaliseEntry('localhost 3001'), null);
    assert.match(describeProblem('localhost 3001', [])?.reason ?? '', /localhost:3001/);
});

test('an empty allowlist admits nobody', () => {
    assert.equal(admits([], 'https://shop.example.com', null), null);
});

test('only the dashboard itself is admitted without being registered', () => {
    // Only the dashboard's own origin is exempt; any other, even a local test page, must be registered.
    assert.equal(admits([], 'http://localhost:3000', 'http://localhost:3000'), 'this dashboard (always admitted)');
    assert.equal(admits([], 'http://localhost:3001', 'http://localhost:3000'), null);
    assert.equal(admits(['localhost:3001'], 'http://localhost:3001', 'http://localhost:3000'), 'localhost:3001');
});

test('admits names the entry that let the origin through', () => {
    const entries = ['https://other.example.net', 'https://*.example.com'];
    assert.equal(admits(entries, 'shop.example.com', null), 'https://*.example.com');
});

test('a typed entry is refused with a reason, not silently dropped', () => {
    assert.match(describeProblem('', [])?.reason ?? '', /Enter a domain/);
    assert.match(describeProblem('not a domain!!', [])?.reason ?? '', /not a domain the browser/);
    assert.match(
        describeProblem('shop.example.com', ['shop.example.com'])?.reason ?? '',
        /Already registered/,
    );
    assert.equal(describeProblem('shop.example.com', []), null, 'a good entry has no problem');
});

test('a duplicate is caught after normalising, not before', () => {
    const existing = ['shop.example.com'];
    assert.match(describeProblem('SHOP.example.com/', existing)?.reason ?? '', /Already registered/);
    assert.equal(describeProblem('https://shop.example.com', existing), null);
});

test('the list is capped where the API caps it', () => {
    const full = Array.from({ length: MAX_ORIGINS }, (_, i) => `https://shop${i}.example.com`);
    assert.match(describeProblem('new.example.com', full)?.reason ?? '', /at most 50/);
});

test('a failed read blocks every write, and a retry-able failed save does not', () => {
    assert.equal(canWriteOrigins(false, 'error'), false, 'the list is not on screen');
    assert.equal(canWriteOrigins(false, 'loading'), false);
    assert.equal(canWriteOrigins(true, 'saving'), false, 'two saves would race');
    assert.equal(canWriteOrigins(true, 'ready'), true);
    assert.equal(canWriteOrigins(true, 'error'), true);
});

test('add refuses to send a list built from an unloaded one', () => {
    assert.equal(nextOriginsAfterAdd([], 'shop.example.com', false, 'error'), null);
    assert.deepEqual(
        nextOriginsAfterAdd(['a.example.com'], 'shop.example.com', true, 'ready'),
        ['a.example.com', 'shop.example.com'],
    );
    assert.equal(nextOriginsAfterAdd(['shop.example.com'], 'SHOP.example.com/', true, 'ready'), null, 'duplicate');
    assert.equal(nextOriginsAfterRemove(['a.example.com'], 'a.example.com', false, 'error'), null);
    assert.deepEqual(nextOriginsAfterRemove(['a.example.com', 'b.example.com'], 'a.example.com', true, 'ready'), ['b.example.com']);
});

test('the pages say what an empty list does, and say the same thing', () => {
    const domainStep = readFileSync('app/(dashboard)/onboarding/DomainStep.tsx', 'utf8');
    const rendered = domainStep.split('<p ').slice(1).join(' ');
    assert.doesNotMatch(rendered, /empty list means every domain/);
    assert.match(rendered, /empty list means\s+nobody/);

    const allowlist = readFileSync('app/(dashboard)/agents/[agentId]/settings/deploy/OriginAllowlist.tsx', 'utf8');
    assert.match(allowlist, /!loaded\s*\?\s*null/, 'the badge claims "serving nobody" on a list it never read');
    assert.match(domainStep, /if \(!origins\.loaded\)/, 'the form renders over a list it never read');
});
