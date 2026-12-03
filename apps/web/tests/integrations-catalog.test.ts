import assert from 'node:assert/strict';
import test from 'node:test';

import {
    INTEGRATIONS,
    filterIntegrations,
    integrationBadgeLabel,
} from '../app/features/integrations/catalog.ts';

test('integrations catalog includes Shopify and coming-soon communication apps without duplicate IDs', () => {
    const ids = INTEGRATIONS.map((item) => item.id);
    assert.equal(new Set(ids).size, ids.length);

    for (const id of ['shopify', 'slack', 'gmail', 'outlook', 'whatsapp']) {
        assert.ok(ids.includes(id), `Expected integration '${id}' to exist`);
    }

    const shopify = INTEGRATIONS.find((item) => item.id === 'shopify');
    assert.equal(shopify?.built, true);
    assert.equal(integrationBadgeLabel(shopify!), undefined);

    for (const id of ['slack', 'gmail', 'outlook', 'whatsapp']) {
        const item = INTEGRATIONS.find((entry) => entry.id === id);
        assert.ok(item);
        assert.equal(item.built, false);
        assert.equal(integrationBadgeLabel(item), 'Coming soon');
    }
});

test('filterIntegrations matches by name, description, and category', () => {
    assert.equal(filterIntegrations(INTEGRATIONS, '').length, INTEGRATIONS.length);
    assert.deepEqual(
        filterIntegrations(INTEGRATIONS, 'gmail').map((item) => item.id),
        ['gmail'],
    );
    assert.deepEqual(
        filterIntegrations(INTEGRATIONS, 'Communication').map((item) => item.id),
        ['slack', 'gmail', 'outlook', 'whatsapp'],
    );
});

