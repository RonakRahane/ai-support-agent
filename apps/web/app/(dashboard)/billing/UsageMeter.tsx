import { Meter } from '@repo/ui/meter';
import type { UsageBlock } from '../../lib/api';
import { meterState, quotaNote, type QuotaKind } from '../../features/billing/plan';

export function UsageMeter({
    label,
    usage,
    kind,
    format,
}: {
    label: string;
    usage: UsageBlock;
    kind: QuotaKind;
    format?: (n: number) => string;
}) {
    const state = meterState(usage, format);

    return (
        <div>
            <div className="flex items-baseline justify-between text-sm">
                <span>{label}</span>
                <span className="text-muted text-xs tabular-nums">{state.countLabel}</span>
            </div>

            <Meter
                percent={state.percent}
                tone={state.tone}
                height={6}
                label={label}
                className="mt-1.5 border border-ghost"
            />

            {(state.exhausted || state.warning) && (
                <p className={`text-xs mt-1.5 ${state.exhausted ? 'text-danger' : 'text-warning'}`}>
                    {quotaNote(kind, usage)}
                </p>
            )}
        </div>
    );
}
