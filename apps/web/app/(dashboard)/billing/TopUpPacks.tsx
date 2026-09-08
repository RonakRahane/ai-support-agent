'use client';

import { Button } from '@repo/ui/button';
import { Panel } from '@repo/ui/card';
import type { TopUpPack } from '../../lib/api';

export function TopUpPacks({
    packs,
    busy,
    disabled,
    onBuy,
}: {
    packs: TopUpPack[];
    busy: string | null;
    disabled: boolean;
    onBuy: (slug: string) => void;
}) {
    if (packs.length === 0) return null;

    return (
        <Panel
            title="Top up"
            hint="A one-off block of credits, spent on answers and on crawling and indexing like the plan’s, and added as soon as the payment settles. Purchased credits do not expire when the month renews."
        >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {packs.map((pack) => (
                    <div
                        key={pack.slug}
                        className="flex flex-col rounded-xl border border-ghost p-4"
                    >
                        <div className="flex items-baseline justify-between gap-2">
                            <p className="text-[13px] font-medium text-foreground">{pack.name}</p>
                            {pack.price_usd ? <p className="text-[13px] font-semibold text-foreground tabular-nums">${pack.price_usd}</p> : null}
                        </div>
                        <p className="mt-1 flex-1 text-[11px] text-muted">
                            {pack.credits.toLocaleString()} credits.
                        </p>
                        <Button
                            className="mt-4 w-full"
                            onClick={() => onBuy(pack.slug)}
                            disabled={disabled}
                            loading={busy === pack.slug}
                        >
                            {busy === pack.slug ? null : 'Buy'}
                        </Button>
                    </div>
                ))}
            </div>
        </Panel>
    );
}
