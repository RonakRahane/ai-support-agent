'use client';

import { Badge } from '@repo/ui/badge';
import { toneText } from '@repo/ui/tone';
import { Bot, Info, User, UserCheck, Wrench } from '../../../../components/glyphs';
import { FormattedMessage } from '../../../../components/FormattedMessage';
import type { AnswerSource, TraceToolCall, TranscriptTurn } from '../../../../lib/api';
import {
    conversationEntries, describeToolRun, describeVerdict,
    type AnswerInsight, type TimelineEntry,
} from '../../../../features/inbox/timeline';
import { describeTurnSentiment } from '../../../../features/inbox/sentiment';
import { timeAgo } from '../../../../features/inbox/format';

const ROLES: Record<string, { label: string; icon: typeof User }> = {
    user: { label: 'Customer', icon: User },
    assistant: { label: 'AI agent', icon: Bot },
    agent: { label: 'Support', icon: UserCheck },
    system: { label: 'System instruction — the customer never saw this', icon: Info },
};

function TurnHeader({ turn }: { turn: TranscriptTurn }) {
    const role = ROLES[turn.role] ?? { label: turn.role, icon: Info };
    const Icon = role.icon;
    const sentiment = describeTurnSentiment(turn);
    const human = turn.role === 'agent';

    return (
        <div className="mb-2 flex flex-wrap items-center gap-2 text-[12px] text-muted">
            <Icon size={14} className="shrink-0" />
            <span className="font-medium text-foreground">{role.label}</span>
            {human && turn.author_id && <span>· {turn.author_id}</span>}
            {human && (
                <Badge tone={turn.delivered_at ? 'success' : 'neutral'}>
                    {turn.delivered_at ? 'Delivered' : 'Queued for their return'}
                </Badge>
            )}
            {sentiment && (
                <span className={toneText[sentiment.tone]} title={sentiment.title}>
                    {sentiment.label}
                </span>
            )}
            {turn.created_at && <span className="ml-auto">{timeAgo(turn.created_at)}</span>}
        </div>
    );
}

function SourceRow({ source, index }: { source: AnswerSource; index: number }) {
    const score = typeof source.relevance_score === 'number'
        ? `${Math.round(source.relevance_score * 100)}%`
        : null;
    return (
        <li className="rounded-lg border bg-surface p-2.5">
            <div className="flex items-baseline gap-2">
                <span className="font-mono text-[11px] text-muted">[{index + 1}]</span>
                <span className="min-w-0 flex-1 truncate font-medium text-foreground">
                    {typeof source.title === 'string' && source.title ? source.title : 'Untitled document'}
                </span>
                {score && <span className="shrink-0 text-muted">{score}</span>}
            </div>
            {typeof source.content_preview === 'string' && source.content_preview && (
                <p className="mt-1 line-clamp-3 text-muted">{source.content_preview}</p>
            )}
        </li>
    );
}

function AnswerFooter({ insight, mode }: { insight: AnswerInsight; mode: TimelineMode }) {
    const verdict = describeVerdict(insight.verdict);
    const count = insight.sources.length;
    const sources = count === 0 ? (
        <p className="text-muted">No documents were cited for this answer.</p>
    ) : (
        <ul className="space-y-1.5">
            {insight.sources.map((source, index) => (
                <SourceRow key={index} source={source} index={index} />
            ))}
        </ul>
    );

    return (
        <div className="mt-3 space-y-2 border-t pt-2.5 text-[12px]">
            <div className="flex flex-wrap items-center gap-2">
                <Badge tone={verdict.tone}>{verdict.label}</Badge>
                <span className="text-muted">
                    {insight.confidence === null ? 'No confidence recorded' : `Confidence ${Math.round(insight.confidence * 100)}%`}
                </span>
                {mode === 'conversation' && (
                    <span className="text-muted">· {count === 0 ? 'no sources cited' : `${count} ${count === 1 ? 'source' : 'sources'} cited`}</span>
                )}
            </div>
            {mode === 'trace' ? (
                <>
                    <p className="text-muted">{verdict.note}</p>
                    {sources}
                </>
            ) : count > 0 ? (
                <details className="group">
                    <summary className="cursor-pointer select-none text-muted transition-colors hover:text-foreground">
                        <span className="group-open:hidden">Show the sources</span>
                        <span className="hidden group-open:inline">Hide the sources</span>
                    </summary>
                    <div className="mt-2">{sources}</div>
                </details>
            ) : null}
        </div>
    );
}

function ToolEntry({ call }: { call: TraceToolCall }) {
    return (
        <li className="rounded-xl border bg-surface p-3.5 text-[12px]">
            <div className="flex flex-wrap items-center gap-2 text-muted">
                <Wrench size={14} className="shrink-0" />
                <span className="font-mono font-medium text-foreground">{call.tool_name}</span>
                <Badge tone={call.success ? 'success' : 'danger'}>
                    {call.success ? 'ok' : 'failed'}
                </Badge>
                <span>iteration {call.iteration}</span>
                <span className="ml-auto tabular-nums">{call.duration_ms} ms</span>
            </div>
            {call.error && <p className="mt-2 text-danger">{call.error}</p>}
            {call.arguments && (
                <pre className="mt-2 max-h-40 overflow-auto rounded-lg border bg-card p-2.5 text-[11px] leading-relaxed">
                    {JSON.stringify(call.arguments, null, 2)}
                </pre>
            )}
            {call.result_summary && (
                <pre className="mt-2 max-h-40 overflow-auto rounded-lg border bg-card p-2.5 text-[11px] leading-relaxed">
                    {JSON.stringify(call.result_summary, null, 2)}
                </pre>
            )}
        </li>
    );
}

function ToolRun({ calls, onOpen }: { calls: TraceToolCall[]; onOpen?: () => void }) {
    const failed = calls.some((call) => !call.success);
    const body = (
        <>
            <Wrench size={13} className="shrink-0" />
            <span className={failed ? 'text-danger' : ''}>{describeToolRun(calls)}</span>
        </>
    );
    return (
        <li className="flex items-center gap-3 px-1 text-[12px] text-muted">
            <span className="h-px flex-1 bg-ghost" aria-hidden />
            {onOpen ? (
                <button
                    type="button"
                    onClick={onOpen}
                    title="Open the agent trace"
                    className="inline-flex items-center gap-2 rounded-md px-1 transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                >
                    {body}
                </button>
            ) : (
                <span className="inline-flex items-center gap-2">{body}</span>
            )}
            <span className="h-px flex-1 bg-ghost" aria-hidden />
        </li>
    );
}

function TurnBody({ turn }: { turn: TranscriptTurn }) {
    if (turn.role === 'assistant' || turn.role === 'agent') {
        return (
            <div className="wrap-break-word">
                <FormattedMessage content={turn.content} size="sm" />
            </div>
        );
    }
    return (
        <p className="wrap-break-word whitespace-pre-wrap text-[13px] leading-relaxed text-foreground">
            {turn.content}
        </p>
    );
}

export type TimelineMode = 'conversation' | 'trace';

export function Timeline({ entries, traceError, mode, onOpenTrace }: {
    entries: TimelineEntry[];
    traceError: string | null;
    mode: TimelineMode;
    onOpenTrace?: () => void;
}) {
    if (entries.length === 0) {
        return <p className="py-8 text-center text-[13px] text-muted">No messages were recorded for this conversation.</p>;
    }

    const rows = mode === 'conversation' ? conversationEntries(entries) : entries;

    return (
        <div className="space-y-3">
            {traceError && (
                <p className="rounded-lg border border-warning/30 bg-warning/5 px-3.5 py-2.5 text-[12px] leading-relaxed text-foreground">
                    Tool calls, citations and confidence could not be loaded ({traceError}). The
                    conversation below is complete.
                </p>
            )}
            <ol className="space-y-3">
                {rows.map((entry) => {
                    if (entry.kind === 'tool') return <ToolEntry key={entry.key} call={entry.call} />;
                    if (entry.kind === 'tools') return <ToolRun key={entry.key} calls={entry.calls} onOpen={onOpenTrace} />;
                    const customer = entry.turn.role === 'user';
                    return (
                        <li
                            key={entry.key}
                            className={`rounded-xl border p-4 ${customer ? 'bg-surface' : 'bg-card'}`}
                        >
                            <TurnHeader turn={entry.turn} />
                            <TurnBody turn={entry.turn} />
                            {entry.insight && <AnswerFooter insight={entry.insight} mode={mode} />}
                        </li>
                    );
                })}
            </ol>
        </div>
    );
}
