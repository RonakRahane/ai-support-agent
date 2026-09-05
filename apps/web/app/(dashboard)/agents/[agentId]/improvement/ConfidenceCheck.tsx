'use client';

import { useId, useState, type ReactNode } from 'react';
import { Card } from '@repo/ui/card';

import { ChevronRight } from '../../../../components/glyphs';
import { calibrationRows, calibrationSummary } from '../../../../features/improvement/measure';
import type { ConfidenceCheck } from '../../../../lib/api';

const HEAD = 'pb-2 text-[12px] font-medium text-muted';
const CELL = 'py-2.5 pl-4 text-right tabular-nums text-foreground';

export function ConfidencePanel({ calibration, children }: { calibration: ConfidenceCheck; children?: ReactNode }) {
    const [open, setOpen] = useState(false);
    const bodyId = useId();
    const summary = calibrationSummary(calibration);

    return (
        <Card padding="none">
            <button
                type="button"
                aria-expanded={open}
                aria-controls={bodyId}
                onClick={() => setOpen((value) => !value)}
                className={`flex w-full flex-wrap items-center justify-between gap-x-4 gap-y-1 px-6 py-5 text-left transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${open || children ? 'rounded-t-xl' : 'rounded-xl'}`}
            >
                <span className="flex items-center gap-2 text-[16px] font-semibold tracking-[-0.01em] text-foreground">
                    <ChevronRight size={14} className={`text-muted transition-transform duration-150 ${open ? 'rotate-90' : ''}`} />
                    Confidence check
                </span>
                <span className="text-[13px] tabular-nums text-muted">
                    {summary.measured ? summary.figure : summary.progress}
                </span>
            </button>

            <div id={bodyId} hidden={!open} className="border-t border-ghost px-6 pb-6 pt-5">
                {summary.measured ? (
                    <>
                        <p className="text-[13px] leading-relaxed text-muted">
                            How far the agent&apos;s confidence is from how often its answers held up.
                        </p>
                        <CalibrationTable calibration={calibration} />
                        <p className="mt-3 text-[12px] text-muted">{summary.window}</p>
                    </>
                ) : (
                    <p className="text-[13px] text-foreground">{summary.message}</p>
                )}
            </div>
            {children}
        </Card>
    );
}

function CalibrationTable({ calibration }: { calibration: ConfidenceCheck }) {
    return (
        <table className="mt-4 w-full max-w-2xl text-[13px]">
            <thead>
                <tr className="border-b border-ghost">
                    <th scope="col" className={`${HEAD} text-left`}>Confidence</th>
                    <th scope="col" className={`${HEAD} pl-4 text-right`}>Answers</th>
                    <th scope="col" className={`${HEAD} pl-4 text-right`}>Followed by a hand-off or thumbs-down</th>
                </tr>
            </thead>
            <tbody className="divide-y divide-ghost">
                {calibrationRows(calibration).map((row) => (
                    <tr key={row.key}>
                        <td className="whitespace-nowrap py-2.5 text-foreground">{row.band}</td>
                        <td className={CELL}>{row.answers}</td>
                        <td className={CELL}>{row.bad}</td>
                    </tr>
                ))}
            </tbody>
        </table>
    );
}
