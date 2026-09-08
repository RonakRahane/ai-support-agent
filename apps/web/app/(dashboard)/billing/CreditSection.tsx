'use client';

// A failed balance read is shown as an error, not as billing switched off.

import { Card } from '@repo/ui/card';
import { AlertTriangle, Info } from '../../components/glyphs';
import { ErrorState } from '@repo/ui/error-state';
import type { CreditBalance } from '../../lib/api';
import { useCreditHistory } from '../../features/billing/useCreditHistory';
import { BurnDown } from './BurnDown';
import { CreditBalanceCard } from './CreditBalanceCard';
import { CreditMovements } from './CreditMovements';
import { TopUpPacks } from './TopUpPacks';
import { StaleNotice } from '../../components/StaleNotice';

export function CreditSection({
    balance,
    error,
    busyPlan,
    onBuy,
    onRetry,
}: {
    balance: CreditBalance | null;
    error: string | null;
    busyPlan: string | null;
    onBuy: (slug: string) => void;
    onRetry: () => void;
}) {
    const metered = Boolean(balance?.billing_enabled);
    const history = useCreditHistory(metered);

    if (error) {
        return (
            <ErrorState
                icon={<AlertTriangle className="h-4 w-4" />}
                message={`Credit balance unavailable — ${error}`}
                onRetry={onRetry}
            />
        );
    }

    if (!balance || !metered) return <UnmeteredNotice />;

    return (
        <>
            <CreditBalanceCard balance={balance} />
            <StaleNotice freshness={history.freshness} />
            {history.error && (
                <ErrorState
                    icon={<AlertTriangle className="h-4 w-4" />}
                    message={history.error}
                    onRetry={() => void history.reload()}
                />
            )}
            {history.usage && <BurnDown usage={history.usage} unlimited={balance.unlimited} />}
            <CreditMovements summary={balance} entries={history.entries} />
            <TopUpPacks
                packs={balance.top_up_packs}
                busy={busyPlan}
                disabled={busyPlan !== null}
                onBuy={onBuy}
            />
        </>
    );
}

function UnmeteredNotice() {
    return (
        <Card className="flex items-start gap-2 p-3.5 text-[13px] text-muted">
            <Info size={15} className="mt-0.5 shrink-0" />
            <span>
                Billing is turned off, so nothing is metered or charged and there is no balance to
                show. The plan below is the one this account is on.
            </span>
        </Card>
    );
}
