'use client';

import { Button } from '@repo/ui/button';

import { FormattedMessage } from '../../../../components/FormattedMessage';
import { Check } from '../../../../components/glyphs';
import {
    learnButtonLabel, testButtonLabel, type RunningModel, type TestResultModel,
} from '../../../../features/improvement/replay';
import type { PlanState } from '../../../../features/improvement/useTestPlan';
import type { ImprovementSuggestion } from '../../../../lib/api';

const LABEL = 'text-[11px] font-medium uppercase tracking-[0.08em] text-muted';
const ROW = 'flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1';

export function TestButton({ suggestion, plan, pending, disabled, onStart }: {
    suggestion: ImprovementSuggestion; plan: PlanState; pending: boolean; disabled: boolean; onStart: () => void;
}) {
    const ready = plan.kind === 'ready' ? plan.plan : null;
    return (
        <Button
            size="sm" variant="primary" loading={pending || plan.kind === 'loading'}
            disabled={disabled || !ready || !ready.allowed} onClick={onStart}
        >
            {testButtonLabel(suggestion, ready ? ready.max_credits : null, ready?.charged !== false)}
        </Button>
    );
}

// Learn this runs the same checks as a test, then goes live; with replay off it applies at once.
export function LearnButton({ plan, pending, disabled, onLearn }: {
    plan: PlanState; pending: boolean; disabled: boolean; onLearn: () => void;
}) {
    const ready = plan.kind === 'ready' ? plan.plan : null;
    return (
        <Button
            size="sm" variant="primary" loading={pending || plan.kind === 'loading'}
            disabled={disabled || (ready !== null && !ready.allowed)} onClick={onLearn}
        >
            {learnButtonLabel(ready ? ready.max_credits : null, ready?.charged !== false)}
        </Button>
    );
}

export function PlanNote({ plan }: { plan: PlanState }) {
    if (plan.kind === 'ready' && !plan.plan.allowed && plan.plan.reason) {
        return <p className="mt-3 text-[12px] text-muted">{plan.plan.reason}</p>;
    }
    if (plan.kind === 'failed') {
        return <p className="mt-3 text-[12px] text-muted">Could not check what a test would replay: {plan.message}</p>;
    }
    return null;
}

export function RunningBlock({ model }: { model: RunningModel }) {
    return (
        <div className="mt-4 border-t border-ghost pt-4">
            <p className="text-[13px] font-medium text-foreground">
                {model.headline}
                {model.elapsed && <span className="font-normal tabular-nums text-muted"> · {model.elapsed}</span>}
            </p>
            {!model.stopped && (
                <p className="mt-1 text-[12px] text-muted">Each question is replayed as a real answer, so this takes a few minutes.</p>
            )}
        </div>
    );
}

export function TestResultBlock({ model }: { model: TestResultModel }) {
    return (
        <div className="mt-4 space-y-4 border-t border-ghost pt-4">
            <div>
                <p className={LABEL}>Test</p>
                <p className="mt-1.5 text-[13px] font-medium text-foreground">{model.headline}</p>
            </div>
            {model.targets.length > 0 && (
                <div>
                    <p className={LABEL}>Past questions</p>
                    <ul className="mt-1.5 divide-y divide-ghost">
                        {model.targets.map((row) => (
                            <li key={row.key} className="py-2.5 first:pt-1">
                                <div className={ROW}>
                                    <p className="min-w-0 break-words text-[13px] text-foreground">{row.question}</p>
                                    <p className="flex shrink-0 items-center gap-3 text-[12px] text-muted">
                                        <span>{row.before} → {row.after}</span>
                                        {row.used && <span className="flex items-center gap-1 text-foreground"><Check size={12} />{model.usedLabel}</span>}
                                    </p>
                                </div>
                                {row.note && <p className="mt-1 text-[12px] text-muted">{row.note}</p>}
                                {row.excerpt && (
                                    <div className="mt-2 max-h-24 overflow-hidden border-l-2 border-ghost pl-3">
                                        <FormattedMessage content={row.excerpt} size="sm" />
                                    </div>
                                )}
                            </li>
                        ))}
                    </ul>
                </div>
            )}
            <GuardSummary guards={model.guards} />
            <p className="text-[12px] text-muted">{model.credits}{model.note ? ` · ${model.note}` : ''}</p>
        </div>
    );
}

function GuardSummary({ guards }: { guards: TestResultModel['guards'] }) {
    if (guards.compared === 0 && guards.leftOut.length === 0) return null;
    const leftOut = guards.leftOut.length;
    return (
        <div>
            <p className={LABEL}>Other answers</p>
            <p className="mt-1.5 text-[13px] text-foreground">
                {guards.unchanged} of {guards.compared} unchanged
                {leftOut > 0 && <span className="text-muted"> · {leftOut} left out</span>}
            </p>
            {(guards.changed.length > 0 || leftOut > 0) && (
                <ul className="mt-1 space-y-1">
                    {guards.changed.map((row) => (
                        <li key={row.key} className={`${ROW} text-[12px]`}>
                            <span className="min-w-0 break-words text-foreground">{row.question}</span>
                            <span className="shrink-0 text-muted">Answered → {row.after}{row.note ? ` · ${row.note}` : ''}</span>
                        </li>
                    ))}
                    {guards.leftOut.map((row) => (
                        <li key={row.key} className={`${ROW} text-[12px] text-muted`}>
                            <span className="min-w-0 break-words">{row.question}</span>
                            <span className="shrink-0">{row.note}</span>
                        </li>
                    ))}
                </ul>
            )}
        </div>
    );
}
