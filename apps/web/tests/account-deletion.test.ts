import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
    accountSummary,
    conversationSummary,
    knowledgeSummary,
} from '../app/(dashboard)/settings/purgeSummary.ts';
import { runToCompletion } from '../app/lib/api/account.ts';
import type { AccountPurge, PurgePage } from '../app/lib/api/account.ts';

const page = (over: Partial<PurgePage> = {}): PurgePage => ({
    deleted: 0,
    remaining: 0,
    complete: true,
    originals_removed: 0,
    buffers_cleared: 0,
    orphan_chunks_removed: 0,
    ...over,
});

const accountPage = (over: Partial<AccountPurge> = {}): AccountPurge => ({
    knowledge: page(),
    conversations: page(),
    agents: page(),
    remaining: 0,
    complete: true,
    credit_entries_retained: 0,
    ...over,
});

test('a purge that needs three pages is driven to the end, not reported after one', async () => {
    const responses = [
        page({ deleted: 200, remaining: 450, complete: false }),
        page({ deleted: 200, remaining: 250, complete: false }),
        page({ deleted: 250, remaining: 0, complete: true }),
    ];
    let calls = 0;
    const seen: number[] = [];

    const last = await runToCompletion(
        async () => responses[calls++]!,
        (result) => seen.push(result.remaining),
    );

    assert.equal(calls, 3, 'the loop stopped before the server said it was finished');
    assert.deepEqual(seen, [450, 250, 0], 'progress skipped a page');
    assert.equal(last.complete, true);
});

test('progress is reported for every page, so a long delete is not a bare spinner', async () => {
    const rounds: number[] = [];
    await runToCompletion(
        async () => page({ deleted: 1, remaining: 0, complete: true }),
        (_result, round) => rounds.push(round),
    );
    assert.deepEqual(rounds, [1]);
});

test('a delete that will not finish throws rather than looking like one that did', async () => {
    await assert.rejects(
        () => runToCompletion(async () => page({ deleted: 1, remaining: 9, complete: false }), undefined, 3),
        /did not finish/,
        'an unfinished purge resolved, which would render as success over remaining data',
    );
});

test('deleting conversations says the knowledge base and the billing history survived', () => {
    const summary = conversationSummary(1204);

    assert.match(summary, /1,204 conversations removed/);
    assert.match(summary, /knowledge base/, 'the merchant is not told what was kept');
    assert.match(summary, /billing history are untouched/);
});

test('deleting knowledge says the agents are still on and now answer from nothing', () => {
    const summary = knowledgeSummary(3, page({ originals_removed: 3 }));

    assert.match(summary, /3 sources removed/);
    assert.match(summary, /3 stored original files/);
    assert.match(summary, /answer from nothing/,
        'an agent left live over an empty corpus is a state the merchant must be told about');
    assert.match(summary, /Conversations are untouched/);
});

test('account deletion never claims the sign-in login or the ledger went with it', () => {
    const summary = accountSummary(
        { agents: 2, conversations: 900, knowledge: 41 },
        accountPage({ credit_entries_retained: 7 }),
    );

    assert.match(summary, /2 agents/);
    assert.match(summary, /900 conversations/);
    assert.match(summary, /41 knowledge sources/);
    assert.match(summary, /7 credit ledger entries kept/,
        'the one thing the endpoint deliberately keeps is not named, so the page implies a total erasure');
    assert.match(summary, /Your sign-in login is not deleted by this/,
        'the page claims to have closed an account the API cannot close');
});

test('a count of one is not printed as a plural', () => {
    const summary = accountSummary(
        { agents: 1, conversations: 1, knowledge: 1 },
        accountPage({ credit_entries_retained: 1 }),
    );

    assert.match(summary, /1 agent,/);
    assert.match(summary, /1 conversation /);
    assert.match(summary, /1 knowledge source,/);
    assert.match(summary, /1 credit ledger entry kept/);
});
