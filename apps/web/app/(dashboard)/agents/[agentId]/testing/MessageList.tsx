'use client';

import { useEffect, useRef } from 'react';
import { AlertTriangle, RotateCw, Sparkles } from '../../../../components/glyphs';
import { Loading } from '@repo/ui/spinner';
import { ErrorState } from '@repo/ui/error-state';
import type { Message, MessageFailure } from '../../../../features/testing/conversation';
import { FormattedMessage } from '../../../../components/FormattedMessage';
import { ThinkingProcessAccordion } from './ThinkingProcess';
import { ReplySteps } from './ReplySteps';
import { useReveal } from '../../../../features/testing/useReveal';
import { Citations } from '../../../../components/citations';
import { citationItems } from '../../../../features/testing/conversation';

export function MessageList({
    messages,
    loading,
    agentName,
    streamStatus,
    transcriptError,
    onRetryTranscript,
    onRetry,
    busy,
}: {
    messages: Message[];
    loading: boolean;
    agentName: string | null;
    streamStatus: string;
    transcriptError: string | null;
    onRetryTranscript: () => void;
    onRetry: (assistantId: string) => void;
    busy: boolean;
}) {
    const bottomRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages, streamStatus]);

    return (
        <div className="min-h-0 flex-1 overflow-y-auto px-6 py-6 hide-scrollbar">
            <div className="max-w-3xl mx-auto space-y-4 sm:space-y-6">
                {loading ? (
                    <Loading label="Loading conversation..." size={16} pad="py-20" className="text-xs" />
                ) : transcriptError ? (
                    <div className="pt-16 space-y-3">
                        <ErrorState
                            icon={<AlertTriangle size={15} />}
                            message={`This conversation could not be loaded. ${transcriptError}`}
                        />
                        <div className="flex justify-center">
                            <RetryButton onClick={onRetryTranscript} disabled={false} label="Try loading it again" />
                        </div>
                    </div>
                ) : messages.length === 0 ? (
                    <EmptyTranscript agentName={agentName} />
                ) : (
                    messages.map((msg) => (
                        <MessageBubble key={msg.id} msg={msg} onRetry={onRetry} busy={busy} />
                    ))
                )}
                <div ref={bottomRef} className="h-4" />
            </div>
        </div>
    );
}

function EmptyTranscript({ agentName }: { agentName: string | null }) {
    return (
        <div className="flex flex-col items-center justify-center pt-20 pb-10 text-center animate-in fade-in duration-500 ease-out fill-mode-forwards">
            <div className="w-12 h-12 rounded-xl flex items-center justify-center mb-5 shrink-0 animate-pulse">
                <Sparkles size={32} className="text-foreground opacity-90" strokeWidth={1} />
            </div>
            <h2 className="text-xl md:text-2xl font-medium text-foreground tracking-tight mb-2">
                {agentName ? `Chat with ${agentName}` : 'Test your RAG pipeline'}
            </h2>
            <p className="text-[13px] text-muted max-w-sm leading-relaxed">
                Ask questions here. You&apos;ll see confidence scores, source citations, and decision traces for each reply.
            </p>
        </div>
    );
}

function RetryButton({ onClick, disabled, label }: {
    onClick: () => void; disabled: boolean; label: string;
}) {
    return (
        <button
            type="button"
            onClick={onClick}
            disabled={disabled}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-ghost bg-card text-[12px] font-medium text-foreground hover:bg-surface-hover transition-colors disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-subtle"
        >
            <RotateCw size={13} />{label}
        </button>
    );
}

function FailureNotice({ failure, onRetry, busy }: {
    failure: MessageFailure; onRetry: () => void; busy: boolean;
}) {
    return (
        <div className="mt-2 rounded-xl border border-danger/25 bg-danger/5 px-4 py-3 space-y-2">
            <p className="flex items-start gap-2 text-[13px] text-danger">
                <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                <span>
                    {failure.kind === 'server'
                        ? 'The agent could not finish this reply.'
                        : 'The reply never reached this page.'}{' '}
                    <span className="text-foreground">{failure.message}</span>
                </span>
            </p>
            <RetryButton onClick={onRetry} disabled={busy} label="Ask again" />
        </div>
    );
}

function MessageBubble({ msg, onRetry, busy }: {
    msg: Message; onRetry: (assistantId: string) => void; busy: boolean;
}) {
    // Only replies streamed in this tab reveal gradually; a reloaded transcript has no steps.
    const live = msg.role === 'assistant' && (Boolean(msg.isStreaming) || msg.steps !== undefined);
    const revealed = useReveal(msg.content, live);
    const content = msg.role === 'assistant' ? revealed : msg.content;
    const revealing = msg.role === 'assistant' && revealed !== msg.content;
    return (
        <div className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className="max-w-2xl px-1">
                {msg.role === 'assistant' && <ReplySteps msg={msg} />}

                {msg.role === 'assistant' && !msg.isStreaming && <ThinkingProcessAccordion msg={msg} />}

                {(content || (!msg.isStreaming && !msg.failure && !msg.stopped)) && (
                    <div
                        className={`px-5 py-3.5 rounded-2xl text-[14px] leading-relaxed shadow-sm ${msg.role === 'user'
                            ? 'bg-foreground text-base rounded-br-sm border border-transparent whitespace-pre-wrap'
                            : 'bg-card text-foreground border border-ghost rounded-bl-sm'
                            } ${msg.isDraft ? 'border-dashed text-foreground/70' : ''}`}
                        aria-live={msg.isDraft ? 'off' : undefined}
                        title={msg.isDraft ? 'Draft — being checked' : undefined}
                    >
                        {msg.role === 'assistant' ? <FormattedMessage content={content} /> : msg.content}
                        {(msg.isStreaming || revealing) && content && (
                            <span className="inline-block w-1.5 h-4 bg-muted ml-1 duration-800 animate-pulse align-text-bottom" />
                        )}
                    </div>
                )}

                {msg.role === 'assistant' && !msg.isStreaming && msg.citations && msg.citations.length > 0 && (
                    <div className="mt-1.5 px-1">
                        <Citations citations={citationItems(msg.citations)} />
                    </div>
                )}

                {msg.failure && (
                    <FailureNotice failure={msg.failure} onRetry={() => onRetry(msg.id)} busy={busy} />
                )}

                {msg.stopped && (
                    <div className="mt-2 flex flex-wrap items-center gap-3 px-1">
                        <span className="text-[12px] text-muted">
                            {content ? `You stopped this reply${msg.isDraft ? ' before it was checked' : ''}.` : 'You stopped this reply before it began.'}
                        </span>
                        <RetryButton onClick={() => onRetry(msg.id)} disabled={busy} label="Ask again" />
                    </div>
                )}
            </div>
        </div>
    );
}
