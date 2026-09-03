import type { AnswerUses, LearnedProof, LearningSettings } from '../../lib/api';
import { shortDate } from './suggestions';

export interface ProofFigure {
    label: string;
    value: number;
    note: string;
}

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

// Shown where teaching is on the plan, and to anyone who still has answers live after a downgrade.
export function showProof(proof: LearnedProof | null | undefined, learning: LearningSettings | null | undefined): boolean {
    return !!proof && (learning?.enabled === true || proof.learned > 0);
}

export function proofNote(proof: LearnedProof): string {
    return `Counted from customer conversations since each answer went live, up to the last ${proof.window_days} days. `
        + 'Your Testing tab is not counted.';
}

export const PROOF_EMPTY = 'Nothing learned yet. Teach an answer to a question below, and this shows how many customers it answered.';

export function proofFigures(proof: LearnedProof): Record<'learned' | 'answered' | 'repeats', ProofFigure> {
    return {
        learned: { label: 'Answers learned', value: proof.learned, note: 'Taught by your team and live for customers now.' },
        answered: { label: 'Customers answered', value: proof.customers, note: 'Got one of these answers from the agent.' },
        repeats: {
            label: 'Repeat hand-offs', value: proof.handed_off,
            note: 'Customers who asked a question the team had already answered, and still went to a person.',
        },
    };
}

export function outdatedNote(proof: LearnedProof): string | null {
    const n = proof.outdated ?? 0;
    if (n <= 0) return null;
    return `${count(n, 'learned answer', 'learned answers')} may be outdated: your knowledge base now says something different. `
        + 'Review them under Applied below.';
}

// handed_off counts distinct customers, not hand-offs.
export function repeatLine(repeat: LearnedProof['repeats'][number]): string {
    return `${repeat.question} · ${count(repeat.handed_off, 'customer', 'customers')}`;
}

export function usesLine(uses: AnswerUses | null | undefined): string | null {
    if (!uses) return null;
    const period = uses.whole_life ? 'since it went live' : `since ${shortDate(uses.since) ?? 'the window began'}`;
    const handed = uses.handed_off > 0
        ? `${count(uses.handed_off, 'customer', 'customers')} asking it still went to a person`
        : null;
    if (uses.customers > 0) {
        const answered = `Answered ${count(uses.customers, 'customer', 'customers')} ${period}`;
        return handed ? `${answered}; ${handed}.` : `${answered}.`;
    }
    return handed ? `Not used yet: ${handed} ${period}.` : 'Not used by a customer yet.';
}
