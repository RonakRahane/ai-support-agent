import { test } from 'node:test';
import assert from 'node:assert/strict';

import { resolveAgentAccess, type AccessInput } from '../app/features/agents/access.ts';

const MINE = [{ id: 'agt_mine_1' }, { id: 'agt_mine_2' }, { id: 'agt_mine_3' }];

const FOREIGN = 'agt_belongs_to_another_tenant';
const INVENTED = 'agt_no_such_thing_anywhere';

const base: Omit<AccessInput, 'agentId'> = {
    agents: MINE,
    isHydrated: true,
    agentsFromServer: true,
};

test('a foreign id and an invented id get the same verdict', () => {
    const foreign = resolveAgentAccess({ ...base, agentId: FOREIGN });
    const invented = resolveAgentAccess({ ...base, agentId: INVENTED });

    assert.equal(foreign, 'refused');
    assert.equal(invented, 'refused');
    assert.equal(foreign, invented);
});

test('the verdict depends on nothing but membership of the caller’s own list', () => {
    const owner = resolveAgentAccess({ ...base, agents: [{ id: FOREIGN }], agentId: FOREIGN });
    const stranger = resolveAgentAccess({ ...base, agentId: FOREIGN });

    assert.equal(owner, 'granted');
    assert.equal(stranger, 'refused');
    assert.equal(stranger, resolveAgentAccess({ ...base, agentId: INVENTED }));
});

test('both bad ids scan the whole list, so neither is answered sooner', () => {
    // Both refusals scan the whole list; counting comparisons is a timing proxy that does not flake when busy.
    const counted = (target: string) => {
        let comparisons = 0;
        const agents = MINE.map((a) => ({
            get id() {
                comparisons += 1;
                return a.id;
            },
        }));
        const verdict = resolveAgentAccess({ ...base, agents, agentId: target });
        return { verdict, comparisons };
    };

    const foreign = counted(FOREIGN);
    const invented = counted(INVENTED);

    assert.equal(foreign.comparisons, MINE.length);
    assert.deepEqual(foreign, invented);
});

test('an unresolved list is refused rather than guessed at', () => {
    assert.equal(
        resolveAgentAccess({ ...base, agentId: MINE[0]!.id, isHydrated: false }),
        'resolving',
    );

    // A localStorage agent list is per browser, not per account, so it never admits anyone, owners included.
    assert.equal(
        resolveAgentAccess({ ...base, agentId: MINE[0]!.id, agentsFromServer: false }),
        'unverified',
    );
});

test('failing closed is the same failure for both kinds of bad id', () => {
    for (const flags of [{ isHydrated: false }, { agentsFromServer: false }]) {
        assert.equal(
            resolveAgentAccess({ ...base, ...flags, agentId: FOREIGN }),
            resolveAgentAccess({ ...base, ...flags, agentId: INVENTED }),
        );
    }
});

test('an empty account refuses every id, its own included', () => {
    assert.equal(resolveAgentAccess({ ...base, agents: [], agentId: FOREIGN }), 'refused');
    assert.equal(resolveAgentAccess({ ...base, agents: [], agentId: INVENTED }), 'refused');
    assert.equal(resolveAgentAccess({ ...base, agents: [], agentId: '' }), 'refused');
});
