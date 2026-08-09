'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';

import { FormattedMessage } from '../../../../components/FormattedMessage';
import { errorMessage, type AnswerReview } from '../../../../lib/api';
import { useApi } from '../../../../lib/useApi';
import { createLatestGuard } from '../../../../features/testing/latest';

interface Turn {
    id?: string;
    role: 'user' | 'assistant';
    content?: string;
    confidence_score?: number;
    faithfulness_verdict?: string | null;
}

function useTranscript(conversationId: string, revision?: string) {
    const api = useApi();
    const [turns, setTurns] = useState<Turn[] | null>(null);
    const [reviews, setReviews] = useState<AnswerReview[]>([]);
    const [error, setError] = useState<string | null>(null);

    // Only the latest read may land: a slow answer for conversation A must not draw under B.
    const guard = useRef(createLatestGuard()).current;
    const load = useCallback(async (background = false) => {
        const current = guard.begin();
        if (!background) {
            setTurns(null);
            setError(null);
        }
        try {
            const data = await api.getConversationTrace(conversationId, { fresh: true });
            if (!current()) return;
            setTurns((data.messages ?? []) as Turn[]);
            setReviews(
                ((data.traces ?? []) as { feedback?: AnswerReview | null }[])
                    .map((block) => block.feedback)
                    .filter((review): review is AnswerReview => Boolean(review)),
            );
        } catch (err) {
            if (!current()) return;
            if (background) return;
            setError(errorMessage(err));
        }
    }, [api, conversationId, guard]);

    useEffect(() => {
        void load();
        return () => guard.abandon();
    }, [load, guard]);

    // Re-read in place when the open conversation gets new messages.
    const seen = useRef({ conversationId, revision });
    useEffect(() => {
        const last = seen.current;
        seen.current = { conversationId, revision };
        if (last.conversationId !== conversationId || last.revision === revision) return;
        void load(true);
    }, [conversationId, revision, load]);

    return { turns, reviews, error, load };
}

export function Transcript({ conversationId, revision }: {
    conversationId: string;
    revision?: string;
}) {
    const { turns, reviews, error, load } = useTranscript(conversationId, revision);

    if (error) return <ErrorState message={error} onRetry={() => void load()} />;
    if (turns === null) return <Loading label="Reading the conversation" />;
    if (turns.length === 0) {
        return <p className="p-6 text-[13px] text-muted">This conversation has no messages stored.</p>;
    }

    return (
        <div className="space-y-3 p-5 lg:min-h-0 lg:flex-1 lg:overflow-y-auto hide-scrollbar">
            {turns.map((turn, index) => (
                <div key={turn.id ?? index} className={turn.role === 'user' ? 'text-right' : ''}>
                    <div className={`inline-block max-w-[85%] px-3.5 py-2 rounded-2xl text-[13px] text-left wrap-break-word ${
                        turn.role === 'user'
                            ? 'bg-button text-button-text whitespace-pre-wrap'
                            : 'bg-surface-hover text-foreground'
                    }`}>
                        {turn.role === 'user'
                            ? turn.content
                            : <FormattedMessage content={turn.content ?? ''} size="sm" />}
                    </div>
                    {turn.role === 'assistant' && turn.confidence_score !== undefined && turn.confidence_score !== null && (
                        <p className="text-[11px] text-muted mt-1">
                            {(turn.confidence_score * 100).toFixed(0)}% confidence
                            {turn.faithfulness_verdict ? ` · ${turn.faithfulness_verdict.toLowerCase()}` : ''}
                        </p>
                    )}
                </div>
            ))}
            {reviews.length > 0 && (
                <div className="mt-5 border-t border-ghost pt-4">
                    <p className="text-[11px] font-medium uppercase tracking-wider text-muted">Customer feedback</p>
                    <ul className="mt-2 space-y-2">
                        {reviews.map((review, index) => (
                            <li key={`${review.trace_id ?? index}`} className="text-[13px] leading-relaxed">
                                <span className={review.rating === 'up' ? 'text-success' : 'text-danger'}>
                                    {review.rating === 'up' ? 'Helpful' : 'Not helpful'}
                                </span>
                                {review.comment && <span className="text-foreground"> — “{review.comment}”</span>}
                            </li>
                        ))}
                    </ul>
                </div>
            )}
        </div>
    );
}
