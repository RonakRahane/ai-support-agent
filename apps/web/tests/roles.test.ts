import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

import { atLeast, normaliseRole, roleLabel, ROLES } from '../app/lib/roles.ts';
import { ACCOUNT_NAV, accountNavFor } from '../app/components/layout/navConfig.ts';

test('the rungs are ordered weakest first', () => {
    assert.deepEqual([...ROLES], ['user', 'admin', 'super_admin']);
});

test('the top rung reaches every check', () => {
    for (const rung of ROLES) assert.equal(atLeast('super_admin', rung), true);
});

test('a rung reaches itself and everything below it', () => {
    assert.equal(atLeast('admin', 'admin'), true);
    assert.equal(atLeast('admin', 'user'), true);
    assert.equal(atLeast('admin', 'super_admin'), false);
    assert.equal(atLeast('user', 'admin'), false);
});

test('anything unrecognised weakens rather than grants', () => {
    // Matched exactly, as on the server: a near-miss at a permission check is a bug, not a typo to honour.
    for (const junk of [null, undefined, '', 'SUPER_ADMIN', 'administrator', 'root']) {
        assert.equal(normaliseRole(junk), 'user', `${junk} was not weakened`);
        assert.equal(atLeast(junk, 'admin'), false);
    }
});

test('the two old names still mean what they meant', () => {
    assert.equal(normaliseRole('owner'), 'admin');
    assert.equal(normaliseRole('platform_admin'), 'super_admin');
    assert.equal(atLeast('platform_admin', 'super_admin'), true);
});

test('only a super admin is offered the Platform destination', () => {
    const platform = (role: string | null) =>
        accountNavFor(role ?? undefined).some((item) => /platform/i.test(item.label));

    assert.equal(platform('super_admin'), true);
    assert.equal(platform('platform_admin'), true, 'the old name stopped working');
    assert.equal(platform('admin'), false);
    assert.equal(platform('user'), false);
    assert.equal(platform(null), false, 'an unknown role was shown the platform');
});

test('the ordinary account list never contains the console', () => {
    assert.ok(!ACCOUNT_NAV.some((item) => item.href === '/admin'));
});

// Every sign-up is stored as admin (it owns the workspace); the value stays and the screen shows a label.

test('each rung has its own label, and the owner rung never reads "admin"', () => {
    assert.equal(roleLabel('admin'), 'Workspace owner');
    assert.equal(roleLabel('user'), 'Member');
    assert.equal(roleLabel('super_admin'), 'Platform admin');
    assert.doesNotMatch(roleLabel('admin'), /admin/i);
});

test('old and unknown values get a label too, never the raw string', () => {
    assert.equal(roleLabel('owner'), 'Workspace owner');
    assert.equal(roleLabel('platform_admin'), 'Platform admin');
    for (const junk of [null, undefined, '', 'administrator']) assert.equal(roleLabel(junk), 'Member');
});

test('the label is display only: comparisons still run on the stored value', () => {
    assert.equal(atLeast('admin', 'admin'), true);
    assert.equal(normaliseRole('admin'), 'admin');
    assert.equal(atLeast('Workspace owner', 'admin'), false, 'a label was accepted as a role');
});

const APP = fileURLToPath(new URL('../app/', import.meta.url));
function sources(dir: string): string[] {
    return readdirSync(dir).flatMap((name) => {
        const path = join(dir, name);
        if (statSync(path).isDirectory()) return sources(path);
        return name.endsWith('.tsx') ? [path] : [];
    });
}

test('no component renders a role value without roleLabel', () => {
    const raw = /\{\s*[\w?.]*\.role\s*\}|\$\{\s*[\w?.]*\.role\s*\}/;
    const offenders = sources(APP).flatMap((path) =>
        readFileSync(path, 'utf8').split('\n')
            .map((line, i) => (raw.test(line) ? `${relative(APP, path)}:${i + 1}  ${line.trim()}` : null))
            .filter((hit): hit is string => hit !== null));
    assert.deepEqual(offenders, []);
    const settings = readFileSync(join(APP, '(dashboard)/settings/page.tsx'), 'utf8');
    assert.match(settings, /roleLabel\(viewer\.role\)/);
});
