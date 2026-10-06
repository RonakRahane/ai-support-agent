import test from 'node:test';
import assert from 'node:assert/strict';

import { isTicked, onlyTicked, planChoices, toggled } from '../app/features/admin/planAccess.ts';
import { modelOptionLabel, planDefaultModel } from '../app/features/agents/models.ts';

const CHOICES = [
    { slug: 'free', name: 'Free' },
    { slug: 'starter', name: 'Starter' },
    { slug: 'growth', name: 'Growth' },
    { slug: 'pro', name: 'Pro' },
];

test('null means every plan, and unticking one turns it into the explicit rest', () => {
    assert.ok(CHOICES.every((c) => isTicked(null, c.slug)));
    assert.deepEqual(toggled(null, 'free', CHOICES), ['starter', 'growth', 'pro']);
});

test('ticking the last missing plan goes back to every plan', () => {
    assert.equal(toggled(['free', 'starter', 'growth'], 'pro', CHOICES), null);
});

test('a list keeps the catalogue order whatever order the plans were ticked in', () => {
    assert.deepEqual(toggled(['pro'], 'growth', CHOICES), ['growth', 'pro']);
});

test('a retired plan in the list survives a tick on the plans on sale', () => {
    assert.deepEqual(toggled(['legacy', 'pro'], 'growth', CHOICES), ['growth', 'pro', 'legacy']);
});

test('the only ticked plan is the one the checklist will not let go', () => {
    assert.equal(onlyTicked(['pro'], 'pro', CHOICES), true);
    assert.equal(onlyTicked(['growth', 'pro'], 'pro', CHOICES), false);
    assert.equal(onlyTicked(null, 'pro', CHOICES), false);
});

test('packs and plans off sale are not choices', () => {
    const plan = (slug: string, kind: 'plan' | 'topup', is_active: boolean) => ({ slug, name: slug, kind, is_active }) as never;
    assert.deepEqual(planChoices([plan('free', 'plan', true), plan('pack_s', 'topup', true), plan('old', 'plan', false)]), [{ slug: 'free', name: 'free' }]);
});

const model = (id: string, extra: Partial<{ is_default: boolean; locked: boolean; available_on: string[] }> = {}) => ({
    model_id: id, display_name: id, tier: 'basic', credits_per_message: 2, ...extra,
});

test('a new agent starts on the default only when the plan may use it', () => {
    const flash = model('flash');
    const opus = model('opus', { is_default: true, locked: true });
    assert.equal(planDefaultModel([opus, flash])?.model_id, 'flash');
    assert.equal(planDefaultModel([flash, model('mini', { is_default: true })])?.model_id, 'mini');
});

test('a locked model says which plans unlock it', () => {
    assert.equal(
        modelOptionLabel(model('Opus', { locked: true, available_on: ['Pro'] })),
        'Opus · Basic · 2 credits / message · upgrade to Pro',
    );
    assert.equal(modelOptionLabel(model('Flash')), 'Flash · Basic · 2 credits / message');
});
