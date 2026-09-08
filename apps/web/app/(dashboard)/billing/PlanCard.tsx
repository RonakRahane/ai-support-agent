'use client';

import { ArrowUpRight, Check } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import type { Plan } from '../../lib/api';
import { planFeatures } from '../../features/billing/plan';

export function PlanCard({
    plan,
    isCurrent,
    busy,
    disabled,
    purchasable,
    onSelect,
}: {
    plan: Plan;
    isCurrent: boolean;
    busy: boolean;
    disabled: boolean;
    purchasable: boolean;
    onSelect: () => void;
}) {
    const isFree = plan.slug === 'free';

    return (
        <div
            className={`rounded-xl border p-4 flex flex-col ${
                isCurrent ? 'border-current/30 bg-base' : 'border-ghost'
            }`}
        >
            <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold">{plan.name}</h3>
                {isCurrent && (
                    <span className="inline-flex items-center gap-1 text-[11px] text-success">
                        <Check className="w-3 h-3" />
                        Current
                    </span>
                )}
            </div>

            <p className="text-[20px] sm:text-2xl font-semibold mt-2">
                {plan.price_usd_month > 0 ? `$${plan.price_usd_month}` : 'Free'}
                {plan.price_usd_month > 0 && (
                    <span className="text-xs font-normal text-muted">/mo</span>
                )}
            </p>

            <ul className="mt-3 space-y-1.5 text-xs text-muted flex-1">
                {planFeatures(plan).map((line) => (
                    <li key={line}>{line}</li>
                ))}
            </ul>

            {purchasable && !isCurrent && !isFree && (
                <Button
                    onClick={onSelect}
                    disabled={disabled}
                    loading={busy}
                    className="mt-4 w-full"
                >
                    {busy ? null : (
                        <>
                            Upgrade
                            <ArrowUpRight className="w-3.5 h-3.5" />
                        </>
                    )}
                </Button>
            )}
        </div>
    );
}
