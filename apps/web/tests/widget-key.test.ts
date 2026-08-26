import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';

import { snippetCredential } from '../app/features/integrations/widgetKey.ts';

const APP = new URL('../app/', import.meta.url);
const read = (path: string) => readFileSync(new URL(path, APP), 'utf8');
const A = '(dashboard)/agents/[agentId]';

// Each file that builds an install snippet, and the file that picks its credential.
const SNIPPET_BUILDERS: Record<string, string> = {
    [`${A}/playground/EmbedPanel.tsx`]: `${A}/playground/EmbedPanel.tsx`,
    [`${A}/settings/deploy/InstallSnippets.tsx`]: `${A}/settings/deploy/page.tsx`,
    ['(dashboard)/onboarding/InstallStep.tsx']: '(dashboard)/onboarding/InstallStep.tsx',
};

test('every install snippet takes its credential from snippetCredential', () => {
    const callers = (readdirSync(APP, { recursive: true, encoding: 'utf8' }) as string[])
        .filter((file) => /\.tsx?$/.test(file) && !file.endsWith('embedSnippet.ts'))
        .filter((file) => read(file).includes('embedSnippet('))
        .sort();
    // A new snippet surface belongs in the map above, with the file that picks its credential.
    assert.deepEqual(callers, Object.keys(SNIPPET_BUILDERS).sort());
    for (const [builder, chooser] of Object.entries(SNIPPET_BUILDERS)) {
        assert.match(read(chooser), /snippetCredential\(/, `${builder} is built without the widget key`);
    }
});

const state = (over: Record<string, unknown> = {}) =>
    ({ public_key: 'wk_live', rotated_at: null, legacy_agent_id_accepted: true, ...over }) as never;

test('the snippet carries the key whenever there is one', () => {
    assert.equal(snippetCredential(state(), 'agent_1'), 'wk_live');
});

test('a rotated key replaces the previous one in the snippet', () => {
    assert.equal(
        snippetCredential(state({ public_key: 'wk_rotated', rotated_at: '2026-08-23T00:00:00Z' }), 'agent_1'),
        'wk_rotated',
    );
});

test('before the first read there is no credential to show yet', () => {
    // Until the first read nobody knows if the key rotated, so null makes callers wait, not show a dead credential.
    assert.equal(snippetCredential(null, 'agent_1'), null);
});

test('a read that found no key falls back to the agent id', () => {
    // The fallback is safe only after a read found no key: an agent that never rotated still accepts its id.
    assert.equal(snippetCredential(state({ public_key: null }), 'agent_1'), 'agent_1');
});

test('an empty key is treated as no key, not as a credential', () => {
    assert.equal(snippetCredential(state({ public_key: '' }), 'agent_1'), 'agent_1');
});
