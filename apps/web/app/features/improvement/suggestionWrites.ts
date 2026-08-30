// Every save resets the test result, so the server returns the fix as a draft.

import type {
    ImprovementSuggestion, SuggestionCounts, SuggestionEdit, SuggestionFilter, SuggestionList,
} from '../../lib/api';
import { isOpen, whole } from './suggestions';

export const QUESTION_MAX = 500;
export const ANSWER_MAX = 4000;

export interface EditDraft {
    question: string;
    answer: string;
}

export function editDraft(suggestion: ImprovementSuggestion): EditDraft {
    return { question: suggestion.question ?? '', answer: suggestion.proposed_answer ?? '' };
}

// Limits mirror the server's; lengths are checked after trimming.
export function editProblems(draft: EditDraft): { question: string | null; answer: string | null } {
    const question = draft.question.trim();
    const answer = draft.answer.trim();
    return {
        question: !question ? 'Enter the question.'
            : question.length > QUESTION_MAX ? `Keep the question to ${QUESTION_MAX} characters.` : null,
        answer: !answer ? 'Enter the answer.'
            : answer.length > ANSWER_MAX ? `Keep the answer to ${ANSWER_MAX.toLocaleString()} characters.` : null,
    };
}

export function editBody(suggestion: ImprovementSuggestion, draft: EditDraft): SuggestionEdit | null {
    const problems = editProblems(draft);
    if (problems.question || problems.answer) return null;
    const body: SuggestionEdit = {};
    const question = draft.question.trim();
    const answer = draft.answer.trim();
    if (question !== (suggestion.question ?? '').trim()) body.question = question;
    if (answer !== (suggestion.proposed_answer ?? '').trim()) body.proposed_answer = answer;
    return Object.keys(body).length > 0 ? body : null;
}

export type SuggestionView = SuggestionList & { filter: SuggestionFilter };

type Bucket = keyof SuggestionCounts;

// Mirrors the server's filters: a rolled-back fix stays under Applied as its history.
function bucketOf(status: string): Bucket | null {
    if (isOpen(status)) return 'open';
    if (status === 'applied' || status === 'rolled_back') return 'applied';
    if (status === 'dismissed') return 'dismissed';
    return null;
}

export function belongsTo(status: string, filter: SuggestionFilter): boolean {
    return filter === 'all' || bucketOf(status) === filter;
}

export function applyUpdate(view: SuggestionView, updated: ImprovementSuggestion): SuggestionView {
    const before = view.suggestions.find((s) => s.id === updated.id);
    if (!before) return view;
    const from = bucketOf(before.status);
    const to = bucketOf(updated.status);
    const counts = { ...view.counts };
    if (from !== to) {
        if (from) counts[from] = Math.max(0, (whole(counts[from]) ?? 0) - 1);
        if (to) counts[to] = (whole(counts[to]) ?? 0) + 1;
    }
    const suggestions = belongsTo(updated.status, view.filter)
        ? view.suggestions.map((s) => (s.id === updated.id ? updated : s))
        : view.suggestions.filter((s) => s.id !== updated.id);
    return { ...view, counts, suggestions };
}

export function patchSuggestion(view: SuggestionView, id: string, patch: Partial<ImprovementSuggestion>): SuggestionView {
    const before = view.suggestions.find((s) => s.id === id);
    return before ? applyUpdate(view, { ...before, ...patch }) : view;
}
