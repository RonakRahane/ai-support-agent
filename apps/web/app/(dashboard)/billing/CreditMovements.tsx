'use client';

import { Panel } from '@repo/ui/card';
import { EmptyState } from '@repo/ui/empty-state';
import type { CreditLedgerEntry, CreditSummary } from '../../lib/api';
import { creditMonth, entryLabel, signed, statementRows } from '../../features/billing/credits';

export function CreditMovements({
    summary,
    entries,
}: {
    summary: CreditSummary;
    entries: CreditLedgerEntry[] | null;
}) {
    const rows = statementRows(summary);
    // Only the server's statement includes earlier months' leftovers, so only it adds up to the balance.
    const addsUp = summary.statement !== undefined;

    return (
        <Panel
            title={`Movements · ${creditMonth(summary.period)}`}
            hint={addsUp
                ? 'What earlier months left, then every credit added or used this month (UTC). The lines add up to the balance.'
                : 'Every credit added to or used from this account this month (UTC).'}
        >
            {rows.length === 0 ? (
                <EmptyState
                    title="No movements this month"
                    description="Nothing has been granted, spent or purchased since the month began, and nothing was carried over."
                />
            ) : (
                <dl className="divide-y divide-ghost">
                    {rows.map((row) => (
                        <div key={row.key} className="flex items-baseline justify-between py-2">
                            <dt className="text-[13px] text-foreground">{row.label}</dt>
                            <dd
                                className={`font-mono text-[13px] tabular-nums ${
                                    row.amount < 0 ? 'text-muted' : 'text-success'
                                }`}
                            >
                                {signed(row.amount)}
                            </dd>
                        </div>
                    ))}
                    {addsUp && (
                        <div className="flex items-baseline justify-between py-2">
                            <dt className="text-[13px] font-medium text-foreground">Balance</dt>
                            <dd className="font-mono text-[13px] font-medium tabular-nums text-foreground">
                                {summary.balance.toLocaleString()}
                            </dd>
                        </div>
                    )}
                </dl>
            )}

            {entries && entries.length > 0 && <RecentEntries entries={entries} />}
        </Panel>
    );
}

function RecentEntries({ entries }: { entries: CreditLedgerEntry[] }) {
    return (
        <div className="mt-5 border-t border-ghost pt-4">
            <p className="mb-2 text-[11px] font-medium uppercase tracking-wider text-muted">
                Recent entries
            </p>
            <ul className="divide-y divide-ghost">
                {entries.map((entry) => (
                    <li
                        key={entry.id}
                        className="flex flex-wrap items-baseline justify-between gap-2 py-2"
                    >
                        <span className="min-w-0">
                            <span className="text-[13px] text-foreground">
                                {entryLabel(entry)}
                            </span>
                            <span className="ml-2 text-[11px] text-muted">
                                {entry.reason}
                            </span>
                        </span>
                        <span className="shrink-0 font-mono text-[12px] tabular-nums text-muted">
                            {signed(entry.amount)} · balance{' '}
                            {entry.balance_after.toLocaleString()}
                            {entry.created_at
                                ? ` · ${new Date(entry.created_at).toLocaleDateString()}`
                                : ''}
                        </span>
                    </li>
                ))}
            </ul>
        </div>
    );
}
