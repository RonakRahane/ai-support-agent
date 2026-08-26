import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const HERE = dirname(fileURLToPath(import.meta.url));
const SOURCE = readFileSync(
    join(HERE, '..', 'app', '(dashboard)', 'agents', '[agentId]', 'settings', 'deploy', 'SitePreview.tsx'),
    'utf8',
);

test('the proxied page renders in an EMPTY sandbox', () => {
    assert.match(SOURCE, /sandbox=""/,
        'the merchant-page iframe lost its empty sandbox attribute');
    assert.doesNotMatch(SOURCE, /sandbox="[^"]*allow-scripts/,
        'allow-scripts hands the proxied page a script engine');
    assert.doesNotMatch(SOURCE, /sandbox="[^"]*allow-same-origin/,
        'allow-same-origin hands the proxied page this app\'s origin');
});

test('the proxied page arrives via srcdoc, never a navigable src', () => {
    // A src= would serve the page on this app's origin; lastIndexOf skips comments that name the attribute.
    const siteFrame = SOURCE.slice(SOURCE.lastIndexOf('sandbox=""'));
    const opening = siteFrame.slice(0, siteFrame.indexOf('/>'));
    assert.match(opening, /srcDoc=/);
    assert.doesNotMatch(opening, /\ssrc=/);
});

test('the widget frame is ours and is not the sandboxed one', () => {
    // Two iframes by design: one frame would either script the proxied page or disable the widget's scripts.
    const frames = SOURCE.match(/<iframe/g) || [];
    assert.equal(frames.length, 2, 'the two-frame design collapsed');
    assert.match(SOURCE, /previewDocument\(design/,
        'the widget layer must come from our own previewDocument, not the proxied page');
});
