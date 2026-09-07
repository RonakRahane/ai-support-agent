'use client';

import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import { X } from '../glyphs';

import { type CreditBalance } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { staleNote } from '../../lib/freshness';
import { useFreshness } from '../../lib/useFreshness';
import { useLiveRefresh } from '../../lib/useLiveRefresh';
import { resetLabel, statementSentence } from '../../features/billing/credits';

const LOW_CREDIT: Record<string, { tone: string; note: string }> = {
    warning: { tone: 'text-warning', note: 'Most of this month’s credits are spent.' },
    critical: { tone: 'text-warning', note: 'Almost out — top up to avoid a gap.' },
    depleted: { tone: 'text-danger', note: 'Out of credits. The agent has stopped answering.' },
};

function dismissalKey(balance: CreditBalance): string {
    return `sa.credits.dismissed:${balance.period}:${balance.unlimited ? 'unlimited' : balance.level}`;
}

function wasDismissed(key: string): boolean {
    try {
        return window.localStorage.getItem(key) === '1';
    } catch {
        // Storage blocked: show the tag, the safe default for a warning.
        return false;
    }
}

export function CreditsCard() {
    const api = useApi();

    const [balance, setBalance] = useState<CreditBalance | null>(null);
    const [failed, setFailed] = useState(false);
    const { freshness, read, failed: refreshFailed } = useFreshness();
    const [dismissed, setDismissed] = useState(false);

    const alive = useRef(true);
    useEffect(() => {
        alive.current = true;
        return () => { alive.current = false; };
    }, []);
    const shown = useRef<CreditBalance | null>(null);
    shown.current = balance;
    const load = useCallback(async (fresh: boolean) => {
        try {
            const data = await api.getCreditBalance({ fresh });
            if (!alive.current) return;
            setBalance(data);
            setFailed(false);
            read();
            setDismissed(wasDismissed(dismissalKey(data)));
        } catch {
            if (!alive.current) return;
            if (shown.current === null) setFailed(true);
            else refreshFailed();
        }
    }, [api, read, refreshFailed]);

    useEffect(() => { void load(false); }, [load]);
    useLiveRefresh(() => { void load(true); }, { watch: ['/api/v1/credits'], poll: true });

    const dismiss = useCallback(() => {
        if (!balance) return;
        setDismissed(true);
        try {
            window.localStorage.setItem(dismissalKey(balance), '1');
        } catch {
            // Storage blocked: hidden for this session only.
        }
    }, [balance]);

    if (failed) {
        return (
            <p className="mb-3 shrink-0 px-3 py-2 text-[11px] text-muted">Credits unavailable</p>
        );
    }

    if (!balance) return null;

    if (!balance.billing_enabled) return null;
    if (dismissed) return null;

    const reset = resetLabel(balance.period);
    const low = balance.unlimited ? undefined : LOW_CREDIT[balance.level];

    // The balance as the sum of its parts, so the tag's figures add up to the number shown.
    const stale = staleNote(freshness);
    const parts = balance.unlimited
        ? 'This plan has no monthly credit limit.'
        : [
            statementSentence(balance) ?? `${balance.balance.toLocaleString()} left`,
            reset ? `plan credits renew ${reset}` : '',
        ].filter(Boolean).join(' · ');
    const detail = stale ? `${stale} ${parts}` : parts;

    const figure = balance.unlimited
        ? 'Unlimited credits'
        : `${balance.balance.toLocaleString('en-US')} credits left`;

    // A hollow dot means the last refresh failed and the figure is from an earlier read.
    const dot = stale
        ? 'border border-warning'
        : low
            ? (balance.level === 'depleted' ? 'bg-danger' : 'bg-warning')
            : 'bg-success/70';

    return (
        <div className="mb-3 shrink-0 px-1">
            <div
                className="group flex items-center gap-2 rounded-lg border border-ghost bg-card py-1.5 pl-2.5 pr-1 transition-colors hover:border-subtle"
                title={detail}
            >
                <span aria-hidden="true" className={`size-1.5 shrink-0 rounded-full ${dot}`} />

                {balance.unlimited ? (
                    <span className="min-w-0 flex-1 truncate text-[12px] text-foreground">{figure}</span>
                ) : (
                    <Link
                        href="/billing"
                        className="flex min-w-0 flex-1 items-center justify-between gap-2 text-[12px]"
                        title={`${figure} — upgrade or top up`}
                    >
                        <span className={`min-w-0 truncate font-medium ${low ? low.tone : 'text-foreground'}`}>
                            {balance.balance.toLocaleString('en-US')}{' '}
                            <span className="font-normal text-muted">credits</span>
                        </span>
                        <span className="shrink-0 text-muted transition-colors group-hover:text-foreground">Top up</span>
                    </Link>
                )}

                <button
                    type="button"
                    onClick={dismiss}
                    aria-label="Hide the credits tag"
                    title="Hide until this changes"
                    className="invisible shrink-0 rounded-md p-1 text-muted transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:visible group-hover:visible"
                >
                    <X size={11} />
                </button>
            </div>

            {low && <p className={`mt-1 px-2 text-[11px] leading-tight ${low.tone}`}>{low.note}</p>}
        </div>
    );
}
