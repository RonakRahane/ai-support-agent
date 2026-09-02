'use client';

import { useEffect, useRef, useState } from 'react';
import { Button } from '@repo/ui/button';
import { Textarea } from '@repo/ui/field';

import {
    ANSWER_MAX, QUESTION_MAX, editBody, editDraft, editProblems,
} from '../../../../features/improvement/suggestionWrites';
import type { ImprovementSuggestion, SuggestionEdit } from '../../../../lib/api';

export function SuggestionEditor({ suggestion, saving, error, onSave, onCancel }: {
    suggestion: ImprovementSuggestion;
    saving: boolean;
    error: string | null;
    onSave: (body: SuggestionEdit) => void;
    onCancel: () => void;
}) {
    const [draft, setDraft] = useState(() => editDraft(suggestion));
    const problems = editProblems(draft);
    const body = editBody(suggestion, draft);
    const frame = useRef<HTMLDivElement>(null);

    useEffect(() => { frame.current?.querySelector('textarea')?.focus(); }, []);

    return (
        <div ref={frame} className="mt-3 space-y-3">
            <Textarea
                label="Question"
                value={draft.question}
                rows={2}
                maxLength={QUESTION_MAX}
                error={problems.question}
                disabled={saving}
                onChange={(event) => setDraft((current) => ({ ...current, question: event.target.value }))}
            />
            <Textarea
                label="Answer"
                value={draft.answer}
                rows={8}
                maxLength={ANSWER_MAX}
                error={problems.answer}
                disabled={saving}
                onChange={(event) => setDraft((current) => ({ ...current, answer: event.target.value }))}
            />
            {(suggestion.test_result || suggestion.tested_at) && (
                <p className="text-[12px] text-muted">Saving clears its test result.</p>
            )}
            <div className="flex flex-wrap items-center gap-2">
                <Button size="sm" variant="primary" loading={saving} disabled={!body} onClick={() => { if (body) onSave(body); }}>
                    Save
                </Button>
                <Button size="sm" variant="ghost" disabled={saving} onClick={onCancel}>
                    Cancel
                </Button>
            </div>
            <CardError error={error} />
        </div>
    );
}

export function CardError({ error }: { error: string | null }) {
    if (!error) return null;
    return <p role="alert" className="mt-3 text-[12px] text-danger">{error}</p>;
}
