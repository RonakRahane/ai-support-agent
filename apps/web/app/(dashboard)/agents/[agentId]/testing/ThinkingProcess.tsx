'use client';

import { useState } from 'react';
import { Brain, ChevronDown } from '../../../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { cleanMessageContent } from '../../../../features/testing/markdown';
import {
    confidenceBand, formatElapsed, formatFactor, handoffLabel, reasoningTitle, type Message,
} from '../../../../features/testing/conversation';

export function ThinkingProcessAccordion({ msg }: { msg: Message }) {
    const [isOpen, setIsOpen] = useState(false);

    const { thoughtText } = cleanMessageContent(msg.content);
    const reasoningText = thoughtText || msg.confidenceReasoning;

    const hasReasoning = Boolean(reasoningText);
    const rawFactors = Object.entries(msg.confidenceFactors || {});
    // Filter out redundant "reason" if it matches synthesized reasoning
    const factors = rawFactors.filter(([key, val]) => {
        if (key === 'reason') {
            if (hasReasoning) return false;
            if (typeof val !== 'string' || !val.trim()) return false;
        }
        return true;
    });
    const hasFactors = factors.length > 0;
    const handoff = msg.handoff;

    if (!hasReasoning && !hasFactors
        && msg.confidence === undefined && msg.elapsedMs === undefined) {
        return null;
    }

    const band = confidenceBand(msg.confidence, msg.confidenceAction);

    return (
        <div className="mb-2.5 max-w-xl">
            <button
                onClick={() => setIsOpen(!isOpen)}
                className="flex items-center gap-2 px-1 py-1 text-xs text-muted hover:text-foreground transition-all duration-200 cursor-pointer group w-full text-left select-none"
            >
                <Brain size={14} className="text-muted group-hover:text-info transition-colors shrink-0" />
                <span className="text-[13px] font-medium tracking-tight text-muted/90 group-hover:text-foreground flex-1 truncate">
                    {reasoningTitle(reasoningText)}
                </span>
                {msg.elapsedMs !== undefined && (
                    <span
                        className="text-[11px] font-mono tabular-nums text-muted shrink-0"
                        title="How long this reply took, measured in the browser from send to the final frame"
                    >
                        {formatElapsed(msg.elapsedMs)}
                    </span>
                )}
                {band && (
                    <Badge tone={band.tone} className="rounded-full normal-case tracking-normal">
                        {band.actionLabel ? `${band.actionLabel} • ` : ''}{band.percent} confidence
                    </Badge>
                )}
                <span className="w-4 h-4 inline-flex items-center justify-center shrink-0">
                    <ChevronDown
                        size={13}
                        className={`text-muted transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`}
                    />
                </span>
            </button>

            {isOpen && (
                <div className="mt-2.5 p-3.5 rounded-xl border border-ghost/60 bg-card/60 space-y-3.5 text-[12px] animate-in fade-in duration-200">
                    {hasReasoning && (
                        <Step tone="info" title="Synthesized Reasoning">
                            <p className="text-[12px] text-foreground/90 leading-relaxed font-sans bg-base/60 p-3 rounded-lg border border-ghost/50 whitespace-pre-wrap">
                                {reasoningText}
                            </p>
                        </Step>
                    )}

                    {handoff && (
                        <Step tone="warning" title="Handed off">
                            <p className="text-[12px] text-foreground leading-relaxed">
                                {handoffLabel(handoff.reasonCode)}
                                {handoff.ticketId ? <> · ticket <span className="font-mono">{handoff.ticketId}</span></> : ' · no ticket was created'}
                                {handoff.priority ? <> · {handoff.priority} priority</> : null}
                            </p>
                            {handoff.reason && (
                                <p className="mt-1 text-[11px] text-muted leading-relaxed whitespace-pre-wrap">
                                    {handoff.reason}
                                </p>
                            )}
                        </Step>
                    )}

                    {hasFactors && (
                        <Step tone="success" title="Decision Factors">
                            <div className="grid grid-cols-2 gap-2">
                                {factors.map(([key, value]) => {
                                    const str = formatFactor(key, value);
                                    const isLong = str.length > 28;
                                    if (isLong) {
                                        return (
                                            <div
                                                key={key}
                                                className="col-span-full flex flex-col gap-1 text-[11px] bg-base/60 p-2.5 rounded-lg border border-ghost/40"
                                            >
                                                <span className="text-muted capitalize text-[10px] font-medium tracking-tight">
                                                    {key.replace(/_/g, ' ')}
                                                </span>
                                                <span className="text-foreground leading-relaxed whitespace-pre-wrap">
                                                    {str}
                                                </span>
                                            </div>
                                        );
                                    }
                                    return (
                                        <div
                                            key={key}
                                            className="flex justify-between items-center text-[11px] bg-base/60 px-2.5 py-1.5 rounded-lg border border-ghost/40 min-w-0"
                                        >
                                            <span className="text-muted capitalize truncate mr-2">
                                                {key.replace(/_/g, ' ')}
                                            </span>
                                            <span className="font-mono text-foreground font-medium shrink-0">
                                                {str}
                                            </span>
                                        </div>
                                    );
                                })}
                            </div>
                        </Step>
                    )}
                </div>
            )}
        </div>
    );
}

function Step({
    tone,
    title,
    aside,
    children,
}: {
    tone: 'info' | 'success' | 'warning';
    title: string;
    aside?: string;
    children: React.ReactNode;
}) {
    const dot = tone === 'success' ? 'bg-success' : tone === 'warning' ? 'bg-warning' : 'bg-info';

    return (
        <div className="space-y-1.5">
            <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                    <span className={`w-1.5 h-1.5 rounded-full ${dot} shrink-0`} />
                    <span className="text-[11px] font-medium text-foreground tracking-tight">{title}</span>
                </div>
                {aside && <span className="text-[10px] text-muted font-mono">{aside}</span>}
            </div>
            {children}
        </div>
    );
}
