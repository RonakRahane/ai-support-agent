'use client';

// Charges come from the ledger and owed credits from runs, so unbilled answers still show.

import { Panel } from '@repo/ui/card';
import type { CreditUsageResponse } from '../../lib/api';
import { burnSeries } from '../../features/billing/credits';
import { TimeSeries } from '../../components/charts/TimeSeries';
import { MONEY } from '../../lib/chartColors';

export function BurnDown({ usage, unlimited }: { usage: CreditUsageResponse; unlimited: boolean }) {
    const points = burnSeries(usage.credits_per_day, usage.messages_per_day, unlimited);
    const unbilled = points.filter((point) => point.unbilled).length;

    return (
        <Panel
            title={`Credits per day · last ${usage.days} days`}
            hint={`${unlimited
                ? 'This plan is not metered, so answers are not charged credits.'
                : 'A bar is every credit charged that day: answers at their model’s price, plus any crawling and indexing.'} Hover a bar to compare credits charged with messages answered. Days are in ${usage.timezone}.`}
        >
            <TimeSeries
                title="Credits per day"
                points={points}
                unit="credits"
                total={(p) => p.credits}
                series={[{ key: 'credits', label: 'Credits charged', color: MONEY, value: (p) => p.credits }]}
                extra={(p) => [
                    { label: 'Messages answered', value: p.messages.toLocaleString() },
                    ...(p.unbilled ? [{ label: 'Credits not billed', value: p.unbilledCredits.toLocaleString() }] : []),
                ]}
                height={180}
            />
            {unbilled > 0 && (
                <p className="mt-2 text-[11px] text-warning">
                    {unbilled} {unbilled === 1 ? 'day' : 'days'} charged fewer credits than the answers
                    owed — those answers are not on this bill.
                </p>
            )}
        </Panel>
    );
}
