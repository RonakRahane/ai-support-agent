'use client';

import { useState } from 'react';
import { ArrowRight, CheckCircle2, ChevronDown, ChevronRight, Clock, ShieldCheck, XCircle } from '../../../../components/glyphs';
import type { TracePhase, TraceToolCall } from '../../../../lib/api';
import { formatDuration, phaseLabel } from '../../../../features/analytics/traces';
import { JsonBlock } from './JsonBlock';

export function ToolCallRow({ call }: { call: TraceToolCall }) {
    const [open, setOpen] = useState(false);
    const Chevron = open ? ChevronDown : ChevronRight;

    return (
        <li className="rounded-lg border border-ghost overflow-hidden">
            <button
                onClick={() => setOpen((v) => !v)}
                className="w-full flex items-center gap-2 p-3 text-left hover:bg-base transition-colors"
            >
                <Chevron className="w-4 h-4 text-muted shrink-0" />
                <span className="text-[11px] text-muted w-5 shrink-0">{call.iteration}</span>
                <code className="text-xs font-medium">{call.tool_name}</code>

                {call.success ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-success shrink-0" />
                ) : (
                    <XCircle className="w-3.5 h-3.5 text-danger shrink-0" />
                )}

                {call.is_terminal && (
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-base border border-ghost text-muted">
                        terminal
                    </span>
                )}

                <span className="ml-auto inline-flex items-center gap-1 text-[11px] text-muted">
                    <Clock className="w-3 h-3" />
                    {formatDuration(call.duration_ms)}
                </span>
            </button>

            {open && (
                <div className="border-t border-ghost p-3 space-y-3">
                    <JsonBlock label="Arguments" value={call.arguments} />
                    <div className="flex items-center gap-2 text-muted">
                        <ArrowRight className="w-3 h-3" />
                        <span className="text-[11px]">observation</span>
                    </div>
                    {call.error ? (
                        <p className="text-xs text-danger rounded bg-danger/5 border border-danger/20 p-2">
                            {call.error}
                        </p>
                    ) : (
                        <JsonBlock label="Result" value={call.result_summary} />
                    )}
                </div>
            )}
        </li>
    );
}

export function PhaseRow({ phase }: { phase: TracePhase }) {
    const [open, setOpen] = useState(false);
    const Chevron = open ? ChevronDown : ChevronRight;
    const isVerification = phase.action === 'safety_buffer_verification';
    const approved = phase.output_data?.approved;

    return (
        <li className="rounded-lg border border-ghost overflow-hidden">
            <button
                onClick={() => setOpen((v) => !v)}
                className="w-full flex items-center gap-2 p-3 text-left hover:bg-base transition-colors"
            >
                <Chevron className="w-4 h-4 text-muted shrink-0" />
                {isVerification && (
                    <ShieldCheck
                        className={`w-3.5 h-3.5 shrink-0 ${approved ? 'text-success' : 'text-danger'}`}
                    />
                )}
                <span className="text-xs font-medium">{phaseLabel(phase.action)}</span>
                {phase.reasoning && (
                    <span className="text-[11px] text-muted truncate hidden sm:inline">
                        {phase.reasoning}
                    </span>
                )}
                <span className="ml-auto text-[11px] text-muted shrink-0">
                    {formatDuration(phase.duration_ms)}
                </span>
            </button>

            {open && (
                <div className="border-t border-ghost p-3 space-y-3">
                    {phase.reasoning && <p className="text-xs text-muted">{phase.reasoning}</p>}
                    {phase.confidence_score !== null && (
                        <p className="text-xs">
                            Confidence:{' '}
                            <span className="font-medium">{phase.confidence_score.toFixed(2)}</span>
                        </p>
                    )}
                    <JsonBlock label="Input" value={phase.input_data} />
                    <JsonBlock label="Output" value={phase.output_data} />
                </div>
            )}
        </li>
    );
}
