'use client';

import { useEffect, useState } from 'react';
import {
    DotMatrix, ThinkingStep, ThinkingSteps, ThinkingStepsContent, ThinkingStepsHeader,
} from '../../../../components/thinking-steps';
import {
    formatElapsed, stepDuration, stepIcon, type Message,
} from '../../../../features/testing/conversation';
import { runStepAside, runStepIcon, runStepsHeader } from '../../../../features/testing/runSteps';

export function ReplySteps({ msg }: { msg: Message }) {
    const steps = msg.steps ?? [];
    const milestones = msg.activity ?? [];
    const streaming = Boolean(msg.isStreaming);
    const [open, setOpen] = useState(streaming);
    useEffect(() => { if (!streaming) setOpen(false); }, [streaming]);

    if (steps.length === 0 && milestones.length === 0 && !streaming) return null;

    const writing = streaming && Boolean(msg.isDraft);
    const outcome = !streaming ? outcomeLabel(msg) : null;
    const total = msg.runMs ?? msg.elapsedMs;
    const settled = !streaming && milestones.length > 0;
    const activeLabel = steps[steps.length - 1]?.label.replace(/…$/, '') || 'Looking into this for you';
    const header = streaming
        ? <span className="inline-flex items-center gap-2"><DotMatrix />{activeLabel}</span>
        : settled
            ? runStepsHeader(milestones, total)
            : `Thought for ${total != null ? formatElapsed(total) : '—'} · ${steps.length} step${steps.length === 1 ? '' : 's'}`;

    return (
        <ThinkingSteps open={open} onOpenChange={setOpen} className="mb-2 max-w-xl" size="compact">
            <ThinkingStepsHeader>{header}</ThinkingStepsHeader>
            <ThinkingStepsContent>
                {settled
                    ? milestones.map((step, i) => (
                        <ThinkingStep
                            key={`${step.label}-${i}`}
                            icon={runStepIcon(step.kind)}
                            label={step.label}
                            aside={runStepAside(step)}
                            isLast={i === milestones.length - 1 && !outcome}
                        />
                    ))
                    : steps.map((step, i) => {
                        const last = i === steps.length - 1;
                        const active = streaming && last && !writing;
                        return (
                            <ThinkingStep
                                key={`${step.phase}-${i}`}
                                icon={stepIcon(step.phase)}
                                label={step.label.replace(/…$/, '')}
                                status={active ? 'active' : 'complete'}
                                aside={active ? undefined : stepDuration(steps, i, msg.runMs)}
                                isLast={last && !writing && !outcome}
                            />
                        );
                    })}
                {writing && <ThinkingStep icon="pencil" label="Writing the answer" status="active" isLast />}
                {outcome && <ThinkingStep icon={outcome.icon} label={outcome.label} isLast />}
            </ThinkingStepsContent>
        </ThinkingSteps>
    );
}

function outcomeLabel(msg: Message): { icon: 'check' | 'user' | 'brain' | 'shield'; label: string } | null {
    if (msg.failure) return null;
    if (msg.confidenceAction === 'blocked') return { icon: 'shield', label: 'Refused by a guardrail' };
    if (msg.handoff) return { icon: 'user', label: 'Handed off to a person' };
    if (msg.confidenceAction === 'clarify') return { icon: 'brain', label: 'Asked a clarifying question' };
    return { icon: 'check', label: 'Answered' };
}
