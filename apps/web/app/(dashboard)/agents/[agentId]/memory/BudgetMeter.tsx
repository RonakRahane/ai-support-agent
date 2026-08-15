'use client';

// Past the cap, lower-priority entries are dropped silently, so it warns before then.

import { Card } from '@repo/ui/card';
import { Meter } from '@repo/ui/meter';
import { budgetState } from '../../../../features/memory/entries';

export function BudgetMeter({ used, max }: { used: number; max: number }) {
    const { percent, tight } = budgetState(used, max);

    return (
        <Card className="space-y-2.5">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-[13px] font-medium text-foreground">Prompt budget</h2>
                <span className="text-xs font-mono text-muted">
                    {used.toLocaleString()} / {max.toLocaleString()} tokens ({percent}%)
                </span>
            </div>
            <Meter percent={percent} tone={tight ? 'warning' : 'success'} label="Prompt budget used" />
            <p className="text-xs text-muted max-w-3xl">
                Active guidance is included in every conversation. The more there is, the slower
                answers get and the less room is left for your documents.
            </p>
            {tight && (
                <p className="text-xs text-warning max-w-3xl">
                    Close to the limit. At the limit, lower-priority entries are left out — archive
                    what you no longer need.
                </p>
            )}
        </Card>
    );
}
