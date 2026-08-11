'use client';

import { Badge } from '@repo/ui/badge';
import { Panel } from '@repo/ui/card';
import { Chip } from '@repo/ui/chip';
import { toneText } from '@repo/ui/tone';
import type { InboxTicketDetail, SentimentLabel } from '../../../../lib/api';
import { describeSentiment, describeTrend, describeTurnSentiment } from '../../../../features/inbox/sentiment';
import { describeState } from '../../../../features/inbox/state';
import { describeSla, timeAgo } from '../../../../features/inbox/format';

const OVERRIDES: SentimentLabel[] = ['positive', 'neutral', 'negative', 'frustrated', 'unknown'];

export function SentimentPanel({ detail, busy, onOverride }: {
    detail: InboxTicketDetail;
    busy: boolean;
    onOverride: (label: SentimentLabel) => void;
}) {
    const current = describeSentiment(detail.sentiment);
    const trend = describeTrend(detail.sentiment?.trend);
    const readings = detail.transcript
        .filter((turn) => turn.role === 'user' && turn.sentiment)
        .map((turn) => ({ at: turn.created_at, mood: describeTurnSentiment(turn) }));

    return (
        <Panel
            title="Sentiment"
            hint="An automatic estimate. Correct it if it is wrong."
        >
            <div className="flex flex-wrap items-center gap-1.5">
                <Badge tone={current.tone}>{current.label}</Badge>
                <Badge tone={trend.tone}>{trend.label}</Badge>
                {current.overridden && <Badge tone="info">Set by a person</Badge>}
            </div>
            <p className="mt-3 text-[13px] leading-relaxed text-muted">{current.note} {trend.note}</p>

            <div className="mt-4">
                <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted">Trajectory · scored customer messages</p>
                {readings.length === 0 ? (
                    <p className="mt-1.5 text-[13px] text-muted">
                        Nothing on this thread has been scored yet.
                    </p>
                ) : (
                    <ol className="mt-2 flex flex-wrap items-center gap-2 text-[13px]">
                        {readings.map((reading, index) => (
                            <li key={index} className="flex items-center gap-1.5">
                                {index > 0 && <span className="text-muted" aria-hidden>→</span>}
                                <span
                                    className={toneText[reading.mood?.tone ?? 'neutral']}
                                    title={`${reading.mood?.title ?? ''} · ${timeAgo(reading.at)}`}
                                >
                                    {reading.mood?.label}
                                </span>
                            </li>
                        ))}
                    </ol>
                )}
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-1">
                <span className="mr-1 text-[12px] text-muted">Override</span>
                {OVERRIDES.map((label) => (
                    <Chip
                        key={label}
                        disabled={busy}
                        active={detail.sentiment?.override === label}
                        className="capitalize"
                        title={label === 'unknown'
                            ? 'The model is wrong and you are not replacing it with a reading of your own.'
                            : undefined}
                        onClick={() => onOverride(label)}
                    >
                        {label}
                    </Chip>
                ))}
            </div>
        </Panel>
    );
}

export function SlaPanel({ detail }: { detail: InboxTicketDetail }) {
    return (
        <Panel
            title="SLA"
            hint="As of when this page loaded."
        >
            <dl className="divide-y">
                {describeSla(detail).map((line) => (
                    <div key={line.label} className="flex items-baseline justify-between gap-3 py-2 text-[13px] first:pt-0 last:pb-0">
                        <dt className="text-muted">{line.label}</dt>
                        <dd className={`text-right font-medium ${toneText[line.tone]}`}>{line.value}</dd>
                    </div>
                ))}
            </dl>
        </Panel>
    );
}

export function ReviewPanel({ detail }: { detail: InboxTicketDetail }) {
    const reviews = detail.feedback ?? [];
    if (reviews.length === 0) return null;

    return (
        <Panel
            title="Customer feedback"
            hint="Left from the widget on a specific answer, not on the ticket."
        >
            <ul className="divide-y">
                {reviews.map((review) => (
                    <li key={`${review.trace_id}-${review.created_at}`} className="py-2.5 first:pt-0 last:pb-0">
                        <div className="flex items-center gap-2">
                            <Badge tone={review.rating === 'up' ? 'success' : 'danger'} className="normal-case tracking-normal">
                                {review.rating === 'up' ? 'Helpful' : 'Not helpful'}
                            </Badge>
                            {review.source !== 'widget' && <Chip>{review.source}</Chip>}
                            <span className="ml-auto text-[11px] text-muted">{timeAgo(review.created_at)}</span>
                        </div>
                        {review.comment && (
                            <p className="mt-1.5 text-[13px] leading-relaxed text-foreground">“{review.comment}”</p>
                        )}
                    </li>
                ))}
            </ul>
        </Panel>
    );
}

export function HistoryList({ detail }: { detail: InboxTicketDetail }) {
    return (
        <div>
            <div className="mb-4 flex items-baseline justify-between gap-4">
                <p className="text-[13px] text-muted">Who moved this thread, when, and from what.</p>
                <p className="shrink-0 text-[12px] tabular-nums text-muted">
                    {detail.history.length} {detail.history.length === 1 ? 'change' : 'changes'}
                </p>
            </div>
            {detail.resolution_notes && (
                <div className="mb-5 rounded-lg border bg-surface px-4 py-3">
                    <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted">Resolution notes</p>
                    <p className="mt-1.5 whitespace-pre-wrap text-[13px] leading-relaxed text-foreground">
                        {detail.resolution_notes}
                    </p>
                </div>
            )}
            {detail.history.length === 0 ? (
                <p className="text-[13px] text-muted">No transitions are recorded for this thread.</p>
            ) : (
                <ol className="divide-y">
                    {detail.history.map((event, index) => (
                        <li key={index} className="py-3 text-[13px] leading-relaxed first:pt-0 last:pb-0">
                            <div className="flex flex-wrap items-baseline gap-2">
                                <span className="font-medium text-foreground">
                                    {event.from_state
                                        ? `${describeState(event.from_state).label} → ${describeState(event.to_state).label}`
                                        : describeState(event.to_state).label}
                                </span>
                                <span className="text-muted">
                                    {event.actor_kind === 'system' ? 'by the agent' : `by ${event.actor ?? 'someone'}`}
                                </span>
                                <span className="ml-auto text-[12px] tabular-nums text-muted">{timeAgo(event.created_at)}</span>
                            </div>
                            {event.reason && <p className="mt-0.5 text-[12px] text-muted">{event.reason}</p>}
                        </li>
                    ))}
                </ol>
            )}
        </div>
    );
}
