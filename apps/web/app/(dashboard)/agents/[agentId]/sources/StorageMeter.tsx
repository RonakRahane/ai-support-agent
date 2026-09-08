'use client';

// The total covers every agent on the account, so it can be near full on an agent with few sources.

import { Meter } from '@repo/ui/meter';
import { STORAGE_COUNTED, formatBytes, meterState, quotaNote } from '../../../../features/billing/plan';
import { useKnowledgeStorage } from '../../../../features/knowledge/useKnowledgeStorage';

export function StorageMeter() {
    const usage = useKnowledgeStorage();
    if (!usage) return null;

    const state = meterState(usage, formatBytes);
    const note = usage.unlimited
        ? `${formatBytes(usage.used)} stored across every agent.`
        : `${quotaNote('storage', usage)} Shared by every agent.`;

    return (
        <div className="w-full sm:w-80" title={STORAGE_COUNTED}>
            <div className="flex items-baseline justify-between gap-3 text-[13px]">
                <span className="text-foreground">Knowledge storage</span>
                <span className="text-muted text-xs tabular-nums">{state.countLabel}</span>
            </div>
            {!usage.unlimited && (
                <Meter
                    percent={state.percent}
                    tone={state.tone}
                    height={6}
                    label="Knowledge storage used"
                    className="mt-1.5 border border-ghost"
                />
            )}
            <p className={`text-xs mt-1.5 ${
                state.exhausted ? 'text-danger' : state.warning ? 'text-warning' : 'text-muted'
            }`}>
                {note}
            </p>
        </div>
    );
}
