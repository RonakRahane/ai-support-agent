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
    const hasFactors = Boolean(msg.confidenceFactors && Object.keys(msg.confidenceFactors).length > 0);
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
                className="flex items-center gap-2 px-1 py-1 text-xs text-muted hover:text-foreground transition-all duration-200 cursor-pointer group w-full text-left"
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
                <ChevronDown
                    size={13}
                    className={`text-muted transition-transform duration-200 shrink-0 ${isOpen ? 'rotate-180' : ''}`}
                />
            </button>

            {isOpen && (
                <div className="mt-2.5 p-4 rounded-xl border border-ghost bg-card/30 space-y-4 text-[12px] animate-in fade-in duration-200 relative overflow-hidden">
                    <div className="absolute left-3 top-4 bottom-4 w-0.5 bg-ghost/60 rounded-full" />

                    {hasReasoning && (
                        <Step tone="info" title="Synthesized Reasoning">
                            <p className="text-[12px] text-muted leading-relaxed font-sans bg-base/40 p-2.5 rounded-lg border border-ghost/40 whitespace-pre-wrap">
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
                            <div className="grid grid-cols-2 gap-2 pt-1 border-t border-ghost/40">
                                {Object.entries(msg.confidenceFactors!).map(([key, value]) => (
                                    <div key={key} className="flex justify-between items-center text-[11px] bg-base/40 px-2.5 py-1.5 rounded-md border border-ghost/30">
                                        <span className="text-muted capitalize">{key.replace(/_/g, ' ')}</span>
                                        <span className="font-mono text-foreground font-medium">{formatFactor(key, value)}</span>
                                    </div>
                                ))}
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
    const ring = tone === 'success' ? 'border-success' : tone === 'warning' ? 'border-warning' : 'border-info';
    const dot = tone === 'success' ? 'bg-success' : tone === 'warning' ? 'bg-warning' : 'bg-info';

    return (
        <div className="pl-6 relative">
            <div className={`absolute -left-[5px] top-0.5 w-3 h-3 rounded-full bg-surface border-2 ${ring} flex items-center justify-center`}>
                <div className={`w-1 h-1 rounded-full ${dot}`} />
            </div>
            <div className="flex items-center justify-between mb-2">
                <span className="text-[11px] font-medium text-foreground uppercase tracking-wider">{title}</span>
                {aside && <span className="text-[10px] text-muted font-mono">{aside}</span>}
            </div>
            {children}
        </div>
    );
}
