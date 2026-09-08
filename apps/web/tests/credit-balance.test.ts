import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
    balanceMeter,
    burnSeries,
    creditMonth,
    depletionNotice,
    entryLabel,
    projectionLabel,
    resetLabel,
    signed,
    statementRows,
    statementSentence,
} from '../app/features/billing/credits.ts';
import type { CreditBalance, CreditSummary } from '../app/lib/api.ts';

const summary = (over: Partial<CreditSummary> = {}): CreditSummary => ({
    plan: 'free',
    period: '2026-08',
    balance: 40,
    allocated: 50,
    consumed: 10,
    purchased: 0,
    unlimited: false,
    percent_used: 20,
    level: 'ok',
    unit: 'message',
    movements: { allocation: 50, consumption: -10 },
    ...over,
});

const balance = (over: Partial<CreditBalance> = {}): CreditBalance => ({
    ...summary(),
    billing_enabled: true,
    projection: { window_days: 7, days_remaining: 12 },
    top_up_packs: [],
    ...over,
});

test('a healthy balance says nothing at all', () => {
    assert.equal(depletionNotice(summary({ level: 'ok' })), null);
});

test('an unlimited plan is never warned, whatever the level says', () => {
    assert.equal(depletionNotice(summary({ unlimited: true, level: 'critical' })), null);
});

test('depletion says the agent has stopped, not that credits are low', () => {
    const notice = depletionNotice(summary({ level: 'depleted', balance: 0 }));

    assert.equal(notice?.tone, 'danger');
    assert.match(notice!.headline, /stopped answering/i);
    assert.match(notice!.detail, /top-up restores service/i);
});

test('the two warning levels are different sentences', () => {
    const warning = depletionNotice(summary({ level: 'warning' }));
    const critical = depletionNotice(summary({ level: 'critical' }));

    assert.equal(warning?.tone, 'warning');
    assert.equal(critical?.tone, 'danger');
    assert.notEqual(warning?.headline, critical?.headline);
});

test('an unavailable projection says why, and never prints a zero', () => {
    const label = projectionLabel(balance({ projection: { window_days: 7, days_remaining: null, message_credits: 0 } }));

    assert.match(label, /nothing to project/i);
    assert.match(label, /on answers/, 'a week of crawling alone is not a rate to project from');
    assert.doesNotMatch(label, /\b0\b/);
});

test('a projection names the window it is an average of', () => {
    const label = projectionLabel(balance({ projection: { window_days: 7, days_remaining: 12 } }));

    assert.match(label, /12 days/);
    assert.match(label, /last 7 days/);
});

test('a projection says which spend it divides by, so the merchant can check it', () => {
    const label = projectionLabel(balance({ projection: { window_days: 7, days_remaining: 30, message_credits: 84 } }));

    assert.equal(label, 'About 30 days left, at the 84 credits answers used in the last 7 days.');
});

test('a projection is never rendered as a calendar date', () => {
    // A day count from a seven-day mean cannot support a date, which a merchant reads as a commitment.
    for (const days of [1, 3, 12, 400]) {
        const label = projectionLabel(balance({ projection: { window_days: 7, days_remaining: days } }));
        assert.doesNotMatch(label, /\d{4}-\d{2}-\d{2}|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec/);
    }
});

test('a projection that outlasts the renewal on the 1st says so instead of a day count', () => {
    const now = Date.UTC(2026, 9, 25);
    const current = (days: number) => balance({ period: '2026-10', projection: { window_days: 7, days_remaining: days, message_credits: 70 } });

    assert.equal(projectionLabel(current(40), now), 'Enough to last until plan credits renew, at the 70 credits answers used in the last 7 days.');
    assert.equal(projectionLabel(current(3), now), 'About 3 days left, at the 70 credits answers used in the last 7 days.');
});

test('one day is singular', () => {
    assert.match(projectionLabel(balance({ projection: { window_days: 7, days_remaining: 1 } })), /1 day\b/);
});

test('the meter is drawn against what could be spent, not against the plan', () => {
    const meter = balanceMeter(summary({ balance: 250, consumed: 50, allocated: 50, purchased: 250 }));

    assert.ok(meter.percent > 80 && meter.percent <= 100, `percent was ${meter.percent}`);
    assert.equal(meter.tone, 'success');
});

test('an unlimited balance draws full and neutral, not empty', () => {
    assert.deepEqual(balanceMeter(summary({ unlimited: true })), { percent: 100, tone: 'neutral' });
});

test('a brand-new account with nothing in it does not divide by zero', () => {
    const meter = balanceMeter(summary({ balance: 0, consumed: 0, level: 'depleted' }));

    assert.equal(meter.percent, 0);
    assert.equal(meter.tone, 'danger');
});

// A month that started from 1,000 purchased credits, refunded half of a new pack, answered and crawled.
const STATEMENT = [
    { line: 'carried_over', amount: 1000 }, { line: 'allocation', amount: 75 }, { line: 'topup', amount: 500 },
    { line: 'refund_withdrawal', amount: -250 }, { line: 'messages', amount: -8 }, { line: 'knowledge', amount: -3 },
];

test('the movements are the server’s statement, in its order, with every label exact', () => {
    const rows = statementRows(summary({ balance: 1314, statement: STATEMENT }));

    assert.deepEqual(rows.map((row) => [row.label, row.amount]), [
        ['Carried over from earlier months', 1000], ['Plan allocation', 75], ['Purchased', 500],
        ['Taken back for a refunded purchase', -250], ['Answers', -8], ['Crawling and indexing', -3],
    ]);
});

test('the balance is written as the sum of its parts, and the parts add up to it', () => {
    const sum = statementSentence(summary({ balance: 1314, statement: STATEMENT }))!;

    assert.equal(sum, '1,000 carried over from earlier months + 75 plan allocation + 500 purchased '
        + '− 250 taken back for a refunded purchase − 8 answers − 3 crawling and indexing = 1,314 left');
    assert.equal(STATEMENT.reduce((total, line) => total + line.amount, 0), 1314);
});

test('an older server’s totals are listed without claiming to add up, and no spend is called a message', () => {
    const old = summary({ movements: { consumption: -30, topup: 250, allocation: 50, adjustment: -20, refund: 0 } });

    assert.deepEqual(statementRows(old).map((row) => [row.label, row.amount]), [
        ['Plan allocation', 50], ['Purchased', 250], ['Credits used', -30],
        ['Adjusted: refunds, plan changes, support', -20],
    ]);
    assert.equal(statementSentence(old), null);
});

test('an account with no movements yields an empty list, not a row of zeroes', () => {
    assert.deepEqual(statementRows(summary({ movements: {}, statement: [] })), []);
    assert.equal(statementSentence(summary({ balance: 0, statement: [] })), '0 left');
});

test('each ledger entry is named by its line, so a crawl is never called an answer', () => {
    assert.equal(entryLabel({ entry_type: 'consumption', line: 'knowledge' }), 'Crawling and indexing');
    assert.equal(entryLabel({ entry_type: 'consumption', line: 'messages' }), 'Answers');
    assert.equal(entryLabel({ entry_type: 'adjustment', line: 'plan_change' }), 'Plan change');
    assert.equal(entryLabel({ entry_type: 'consumption' }), 'Credits used', 'an older server sends no line');
    assert.equal(entryLabel({ entry_type: 'clawback' }), 'clawback');
});

test('the credit month is a UTC calendar month that renews on the 1st', () => {
    assert.match(creditMonth('2026-10'), /October/);
    assert.match(creditMonth('2026-10'), /2026/);
    assert.match(resetLabel('2026-12')!, /Jan.*1.*\(UTC\)/, 'December renews on January 1st, UTC');
    assert.equal(resetLabel('not-a-month'), null);
});

test('signed amounts show the direction the credits moved', () => {
    assert.equal(signed(250), '+250');
    assert.equal(signed(-1), '-1');
});

test('credits and messages stay two numbers', () => {
    const points = burnSeries(
        [{ date: '2026-08-01', credits: 3 }, { date: '2026-08-02', credits: 0 }],
        [{ date: '2026-08-01', messages: 3 }, { date: '2026-08-02', messages: 4 }],
    );

    assert.deepEqual(points.map((point) => point.credits), [3, 0]);
    assert.deepEqual(points.map((point) => point.messages), [3, 4]);
});

test('a day that answered more messages than it charged is flagged', () => {
    // Both series are drawn, so a message answered but never billed (a metering defect) stays visible.
    const points = burnSeries(
        [{ date: '2026-08-02', credits: 0 }],
        [{ date: '2026-08-02', messages: 4 }],
    );

    assert.equal(points[0]!.unbilled, true);
});

test('a day with no message data is not a defect', () => {
    const points = burnSeries([{ date: '2026-08-03', credits: 0 }], []);

    assert.equal(points[0]!.messages, 0);
    assert.equal(points[0]!.unbilled, false);
});

test('a day charged less than its answers owed at their models\' prices is flagged', () => {
    // Four answers on a 2- and 3-credit model mix owed 10; only 8 were charged.
    const points = burnSeries(
        [{ date: '2026-10-12', credits: 8 }],
        [{ date: '2026-10-12', messages: 4, credits_owed: 10 }],
    );

    assert.equal(points[0]!.unbilled, true);
    assert.equal(points[0]!.unbilledCredits, 2);
});

test('a day charged in full at several credits a message is not a defect', () => {
    // More credits than messages is the normal case once a message costs more than one credit.
    const points = burnSeries(
        [{ date: '2026-10-12', credits: 10 }],
        [{ date: '2026-10-12', messages: 4, credits_owed: 10 }],
    );

    assert.equal(points[0]!.unbilled, false);
    assert.equal(points[0]!.owed, 10);
});

test('an unlimited plan is not metered, so no day is flagged as unbilled', () => {
    const points = burnSeries(
        [{ date: '2026-10-12', credits: 0, message_credits: 0 }],
        [{ date: '2026-10-12', messages: 5, credits_owed: 16 }],
        true,
    );

    assert.equal(points[0]!.unbilled, false);
    assert.equal(points[0]!.unbilledCredits, 0);
    assert.equal(points[0]!.messages, 5, 'the answers are still counted');
});

test('a knowledge charge on the same day cannot hide an answer left unbilled', () => {
    // 15 credits charged: 1 for indexing and 14 for answers that owed 16.
    const points = burnSeries(
        [{ date: '2026-10-12', credits: 15, message_credits: 14 }],
        [{ date: '2026-10-12', messages: 5, credits_owed: 16 }],
    );

    assert.equal(points[0]!.unbilledCredits, 2);
    assert.equal(points[0]!.credits, 15, 'the bar still shows every credit spent that day');
});
