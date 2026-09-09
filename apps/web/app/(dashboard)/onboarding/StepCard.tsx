'use client';

import type { ReactNode } from 'react';
import { AlertCircle, AlertTriangle, Check, Loader2 } from '../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { Card } from '@repo/ui/card';
import { toneText } from '@repo/ui/tone';

import { statusTone, type ResolvedStep, type StepStatus } from '../../features/onboarding/status';

const SPINS: StepStatus[] = ['checking', 'working'];

export const SPOKEN: Record<StepStatus, string> = {
    checking: 'Checking',
    done: 'Done',
    attention: 'Done, with a warning',
    working: 'In progress',
    todo: 'Not done',
    unknown: 'Could not be checked',
};

export const SHORT: Record<StepStatus, string> = {
    checking: 'Checking', done: 'Done', attention: 'Warning', working: 'Working', todo: 'To do', unknown: 'Unread',
};

export function StepMark({ index, status, size = 28 }: { index: number; status: StepStatus; size?: number }) {
    const tone = statusTone[status];
    const ring =
        status === 'done' ? 'bg-success text-base border-success'
            : status === 'attention' ? 'bg-warning/15 text-warning border-warning/40'
                : status === 'unknown' ? 'bg-danger/10 text-danger border-danger/40'
                    : status === 'working' || status === 'checking' ? 'bg-info/10 text-info border-info/30'
                        : 'bg-card text-muted border-subtle';
    const glyph = size <= 22 ? 12 : 14;
    return (
        <span
            aria-hidden="true"
            className={`inline-flex shrink-0 items-center justify-center rounded-full border font-mono text-[11px] font-semibold tabular-nums ${ring} ${toneText[tone] && ''}`}
            style={{ width: size, height: size }}
        >
            {status === 'done' ? <Check size={glyph} strokeWidth={2.5} />
                : status === 'attention' ? <AlertTriangle size={glyph} strokeWidth={2} />
                    : status === 'unknown' ? <AlertCircle size={glyph} strokeWidth={2} />
                            : SPINS.includes(status) ? <Loader2 size={glyph} className="animate-spin" />
                                : index}
        </span>
    );
}

export function StepCard({ index, step, children }: { index: number; step: ResolvedStep; children?: ReactNode }) {
    const tone = statusTone[step.status];
    return (
        <Card as="section" id={`step-${step.id}`} className="scroll-mt-6 p-0 overflow-hidden" padding="none">
            <div className="flex items-start gap-4 px-5 pt-5 pb-4">
                <StepMark index={index} status={step.status} />
                <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
                        <h2 className="text-[14px] font-semibold tracking-tight text-foreground">
                            <span className="sr-only">{`Step ${index}, ${SPOKEN[step.status]}: `}</span>
                            {step.title}
                        </h2>
                        <Badge tone={tone} className="rounded-full normal-case tracking-normal">{SPOKEN[step.status]}</Badge>
                    </div>
                    <p className={`mt-1 text-[13px] leading-relaxed ${toneText[tone]}`}>{step.detail}</p>
                </div>
            </div>
            {children && (
                <div className="px-5 pb-5 md:pl-[4.25rem]">
                    {children}
                </div>
            )}
        </Card>
    );
}
