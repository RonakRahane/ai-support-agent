'use client';

import {
    ESCALATION_THRESHOLD_BOUNDS,
    TEMPERATURE_BOUNDS,
    formatDial,
    normalise,
    type Bounds,
} from '../../../../features/agentTuning';

interface Props {
    temperature: number;
    escalationThreshold: number;
    onChange: (patch: { temperature?: number; escalation_threshold?: number }) => void;
}

export function AnswerControls({ temperature, escalationThreshold, onChange }: Props) {
    return (
        <>
            <Dial
                label="Temperature"
                value={temperature}
                bounds={TEMPERATURE_BOUNDS}
                onChange={(temperature) => onChange({ temperature })}
                hint={
                    <>
                        How much answers vary. <Num>0.00</Num> is the steadiest, though wording can still differ
                        between runs; higher values make answers, and hand-offs, less predictable.
                    </>
                }
            />
            <Dial
                label="Refuse below this confidence"
                value={escalationThreshold}
                bounds={ESCALATION_THRESHOLD_BOUNDS}
                onChange={(escalation_threshold) => onChange({ escalation_threshold })}
                hint={
                    <>
                        The agent rates each answer from <Num>0.00</Num> (guessing) to <Num>1.00</Num>{' '}
                        (certain). Below this line the customer is handed to a person instead. Higher
                        means more hand-offs.
                    </>
                }
            />
        </>
    );
}

function Dial({ label, value, bounds, hint, onChange }: {
    label: string; value: number; bounds: Bounds;
    hint: React.ReactNode; onChange: (value: number) => void;
}) {
    return (
        <label className="block space-y-1.5 border-t border-ghost pt-4">
            <span className="flex items-baseline justify-between gap-3">
                <span className="text-[13px] font-medium text-foreground">{label}</span>
                <span className="text-[13px] font-mono text-foreground tabular-nums">
                    {formatDial(value)}
                </span>
            </span>
            <span className="block text-[11px] text-muted leading-relaxed max-w-xl">{hint}</span>
            <div className="pt-1 space-y-1">
                <input
                    type="range"
                    min={bounds.min}
                    max={bounds.max}
                    step={bounds.step}
                    value={value}
                    aria-label={label}
                    onChange={(e) => onChange(normalise(Number(e.target.value), bounds))}
                    className="w-full accent-foreground cursor-pointer"
                />
                <span className="flex justify-between text-[10px] font-mono text-muted tabular-nums">
                    <span>{formatDial(bounds.min)}</span>
                    <span>{formatDial(bounds.max)}</span>
                </span>
            </div>
        </label>
    );
}

function Num({ children }: { children: React.ReactNode }) {
    return <span className="font-mono text-foreground">{children}</span>;
}
