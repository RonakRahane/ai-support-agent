'use client';

import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Input, Textarea } from '@repo/ui/field';

import {
    MAX_ANSWER_CHARS, MAX_QUESTION_CHARS, TEACH_SUBMIT, checkNote, teachKey, teachProblem,
} from '../features/improvement/learning';
import { errorMessage, type ImprovementSuggestion, type LearningSettings } from '../lib/api';
import { useApi } from '../lib/useApi';

export interface TeachAnswerProps {
    agentId: string;
    question: string;
    gapId?: string | null;
    groupKey?: string | null;
    learning?: LearningSettings | null;
    initialAnswer?: string | null;
    onTaught: (suggestion: ImprovementSuggestion) => void;
    onCancel: () => void;
}

export function TeachAnswer({
    agentId, question, gapId, groupKey, learning, initialAnswer, onTaught, onCancel,
}: TeachAnswerProps) {
    const api = useApi();
    const [asked, setAsked] = useState(question);
    const [answer, setAnswer] = useState(initialAnswer ?? '');
    const [pending, setPending] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const submit = async () => {
        const problem = teachProblem(asked, answer);
        if (problem) {
            setError(problem);
            return;
        }
        setPending(true);
        setError(null);
        try {
            const taught = await api.teachAnswer(agentId, {
                question: asked.trim(),
                answer: answer.trim(),
                ...(gapId ? { gap_id: gapId } : {}),
                ...(teachKey(groupKey) ? { key: teachKey(groupKey) } : {}),
            });
            onTaught(taught);
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setPending(false);
        }
    };

    return (
        <form
            className="space-y-3 rounded-lg border border-ghost bg-surface-hover/40 p-4"
            onSubmit={(event) => { event.preventDefault(); void submit(); }}
        >
            <Input
                label="Customers asked" value={asked} maxLength={MAX_QUESTION_CHARS} disabled={pending}
                onChange={(event) => setAsked(event.target.value)}
            />
            <Textarea
                label="Your answer" rows={4} value={answer} maxLength={MAX_ANSWER_CHARS} disabled={pending}
                placeholder="Write it the way you would reply to a customer."
                hint={checkNote(learning)} error={error ?? undefined}
                onChange={(event) => setAnswer(event.target.value)}
            />
            <div className="flex flex-wrap gap-2">
                <Button type="submit" variant="primary" size="sm" loading={pending}>{TEACH_SUBMIT}</Button>
                <Button type="button" variant="ghost" size="sm" disabled={pending} onClick={onCancel}>Cancel</Button>
            </div>
        </form>
    );
}
