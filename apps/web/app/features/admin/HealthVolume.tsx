// Totals only, never per account; an empty window shows a dash, not a zero.

import { Card } from '@repo/ui/card';
import { Stat, StatGrid } from '@repo/ui/stat';
import { outcomeColor } from '../../lib/chartColors';
import { usd } from '../../lib/money';
import { Section } from './SignalCards';
import { formatSignalValue } from './signals';

type Runs = Record<string, number | null>;

const count = (value: number | null | undefined) => Number(value ?? 0);

export function HealthVolume({ runs }: { runs: Runs }) {
    if (Object.keys(runs).length === 0) {
        return (
            <Section title="Across every account">
                <Card className="text-[13px] text-muted">
                    Volume could not be read for this window. The signals below are still current.
                </Card>
            </Section>
        );
    }

    const total = count(runs.runs);
    const answered = count(runs.answered);
    const escalated = count(runs.escalated);
    const refused = count(runs.refused);
    const split = [
        { label: 'Answered', value: answered, color: outcomeColor('answered') },
        { label: 'Escalated', value: escalated, color: outcomeColor('escalated') },
        { label: 'Refused', value: refused, color: outcomeColor('blocked') },
    ];
    const rest = Math.max(0, total - split.reduce((sum, s) => sum + s.value, 0));
    const parts = [...split, { label: 'Clarified, greeted or unrecorded', value: rest, color: outcomeColor('other') }];

    return (
        <Section title="Across every account" meta="Totals only: no account is broken out">
            <StatGrid columns={4}>
                <Stat
                    label="Runs"
                    value={total.toLocaleString('en-US')}
                    note={`${count(runs.customer_runs).toLocaleString('en-US')} from customers · ${count(runs.test_runs).toLocaleString('en-US')} merchant tests and re-checks`}
                />
                <Stat label="Conversations" value={count(runs.conversations).toLocaleString('en-US')} />
                <Stat label="Answered" value={answered.toLocaleString('en-US')} />
                <Stat label="Escalated" value={escalated.toLocaleString('en-US')} />
                <Stat label="Refused" value={refused.toLocaleString('en-US')} note="Guardrail blocks, and accounts out of credits or at their daily limit." />
                <Stat label="p95 latency" value={formatSignalValue('latency_p95_ms', runs.p95_ms, 'milliseconds')} note="Question to final answer." />
                <Stat label="Model spend" value={usd(count(runs.cost_usd))} note="Answer-loop tokens at each model's registry price; an estimate." />
            </StatGrid>
            {total > 0 && (
                <div className="mt-3 space-y-2">
                    <div className="flex h-2 w-full gap-[2px] overflow-hidden rounded-full" aria-label="Runs by outcome">
                        {parts.filter((s) => s.value > 0).map((s) => (
                            <div key={s.label} title={`${s.label}: ${s.value}`} className="h-full"
                                style={{ flexGrow: s.value, flexBasis: 0, background: s.color }} />
                        ))}
                    </div>
                    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-muted">
                        {parts.map((s) => (
                            <li key={s.label} className="flex items-center gap-1.5">
                                <span className="h-2 w-2 rounded-[2px]" style={{ background: s.color }} aria-hidden />
                                {s.label} <span className="tabular-nums text-foreground">{s.value}</span>
                            </li>
                        ))}
                    </ul>
                </div>
            )}
        </Section>
    );
}
