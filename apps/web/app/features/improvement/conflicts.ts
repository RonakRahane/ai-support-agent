import type { ImprovementSuggestion } from '../../lib/api';
import { isOpen } from './suggestions';

// How long after an edit Checking is believable; past it the check is presumed to have failed.
export const CHECKING_WINDOW_MS = 2 * 60_000;
export const CONFLICT_RECHECK_MS = 5_000;

export const CONFLICT_ADVICE = 'Edit the answer or update the document before applying.';
export const OUTDATED_TITLE = 'May be outdated';
export const OUTDATED_ADVICE = 'Customers still get this answer until you update it or roll it back.';
export const CHECKING_LINE = 'Checking against your documents…';

export interface ConflictRow {
    key: string;
    heading: string;
    explanation: string;
    excerpt: string;
}

export interface ConflictsModel {
    conflicts: ConflictRow[];
    checking: boolean;
}

export function conflictsModel(suggestion: ImprovementSuggestion, now: number): ConflictsModel | null {
    if (suggestion.kind !== 'answer' || !isOpen(suggestion.status)) return null;
    const evidence = suggestion.evidence ?? { replies: [], customer_questions: [], feedback: [] };
    const conflicts = (Array.isArray(evidence.conflicts) ? evidence.conflicts : []).map((conflict, index) => ({
        key: `${index}-${conflict.chunk_id}`,
        heading: `Contradicts your document “${(conflict.title ?? '').trim() || 'Untitled'}”`,
        explanation: (conflict.explanation ?? '').trim(),
        excerpt: (conflict.excerpt ?? '').trim(),
    }));
    const edited = suggestion.edited_at ? Date.parse(suggestion.edited_at) : Number.NaN;
    const checking = conflicts.length === 0
        && evidence.conflicts_checked_at === null
        && !Number.isNaN(edited)
        && now - edited < CHECKING_WINDOW_MS;
    return conflicts.length > 0 || checking ? { conflicts, checking } : null;
}

// A live answer that the nightly re-check found out of date with the documents.
export function outdatedModel(suggestion: ImprovementSuggestion): ConflictsModel | null {
    if (suggestion.kind !== 'answer' || suggestion.status !== 'applied') return null;
    const found = Array.isArray(suggestion.outdated?.conflicts) ? suggestion.outdated.conflicts : [];
    if (found.length === 0) return null;
    return {
        checking: false,
        conflicts: found.map((conflict, index) => ({
            key: `${index}-${conflict.chunk_id}`,
            heading: `Your document “${(conflict.title ?? '').trim() || 'Untitled'}” now says something different`,
            explanation: (conflict.explanation ?? '').trim(),
            excerpt: (conflict.excerpt ?? '').trim(),
        })),
    };
}
