import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import {
    canAutosaveDesign,
    canWriteDesign,
    designStatusLine,
} from '../app/(dashboard)/agents/[agentId]/playground/designRules.ts';

const HOOK = readFileSync(
    new URL('../app/(dashboard)/agents/[agentId]/playground/useWidgetConfig.ts', import.meta.url),
    'utf8',
);
const PAGE = readFileSync(
    new URL('../app/(dashboard)/agents/[agentId]/playground/page.tsx', import.meta.url),
    'utf8',
);

test('after a failed load, an edit is never autosaved over the real draft', () => {
    assert.equal(canAutosaveDesign(false, 'error', true), false);
});

test('after a failed save, the next edit is still autosaved', () => {
    // A failed save leaves status error on a loaded design; gating on ready alone would stop every later save.
    assert.equal(canAutosaveDesign(true, 'error', true), true);
});

test('an ordinary edit on a loaded design autosaves', () => {
    assert.equal(canAutosaveDesign(true, 'ready', true), true);
});

test('nothing autosaves while loading, or when nothing changed', () => {
    assert.equal(canAutosaveDesign(false, 'loading', true), false);
    assert.equal(canAutosaveDesign(true, 'loading', true), false);
    assert.equal(canAutosaveDesign(true, 'ready', false), false);
});

test('no write of any kind is allowed before the saved design has loaded', () => {
    for (const status of ['loading', 'ready', 'saving', 'error'] as const) {
        assert.equal(canWriteDesign(false, status), false, `wrote while unloaded (${status})`);
    }
});

test('a loaded design can be written, including to retry a failed save', () => {
    assert.equal(canWriteDesign(true, 'ready'), true);
    assert.equal(canWriteDesign(true, 'error'), true);
});

test('a failed load says so, and says nothing will be saved', () => {
    const line = designStatusLine(false, 'error', 'Service unavailable', false);
    assert.match(line, /could not load/i);
    assert.match(line, /nothing .* saved/i);
});

test('a failed save still shows the server’s own reason', () => {
    assert.equal(designStatusLine(true, 'error', 'color1 is not a hex colour', true), 'color1 is not a hex colour');
});

test('the ordinary states read as they did', () => {
    assert.equal(designStatusLine(false, 'loading', null, false), 'Loading…');
    assert.equal(designStatusLine(true, 'saving', null, true), 'Saving draft…');
    assert.equal(designStatusLine(true, 'ready', null, true), 'Draft saved — not published yet');
    assert.equal(designStatusLine(true, 'ready', null, false), 'Draft matches what is live');
});

// Source checks: the rules above only protect if the one write function and the autosave arm use them.

test('the shared write function refuses until the design has loaded', () => {
    assert.match(HOOK, /canWriteDesign\(\s*loaded/, 'run() must consult canWriteDesign(loaded, …)');
});

test('autosave is armed through the rule, not a bare status check', () => {
    assert.match(HOOK, /canAutosaveDesign\(\s*loaded/);
    assert.doesNotMatch(HOOK, /status !== 'loading' && !sameDesign/, 'the old arming condition is back');
});

test('Publish and Discard are disabled until the design has loaded', () => {
    assert.match(PAGE, /disabled=\{!loaded \|\| !isDirty\}/, 'Discard draft must wait for the load');
    assert.match(PAGE, /disabled=\{!loaded \|\| !isDirty \|\| status === 'saving'\}/, 'Publish must wait for the load');
});
