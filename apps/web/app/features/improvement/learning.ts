import type { Tone } from '@repo/ui/tone';

import type { ImprovementSuggestion, LearningSettings, TaughtAnswer, TicketTaught } from '../../lib/api';
import { shortDate } from './suggestions';

export const MAX_QUESTION_CHARS = 500;
export const MAX_ANSWER_CHARS = 4000;

export interface LearningLine {
    tone: Tone;
    title: string;
    detail: string | null;
}

export const TEACH_ACTION = 'Teach the answer';
export const TEACH_AGAIN = 'Teach again';
export const TEACH_SUBMIT = 'Teach the agent';
export const LEARN_ACTION = 'Learn this';
export const UPDATE_ACTION = 'Update answer';

export const UPDATE_SENT: LearningLine = {
    tone: 'info', title: 'Update being checked', detail: 'It replaces this answer for customers once it passes.',
};

export function teachProblem(question: string, answer: string): string | null {
    if (!question.trim()) return 'Say which question this answers.';
    if (!answer.trim()) return 'Write the answer the agent should give.';
    if (question.trim().length > MAX_QUESTION_CHARS) return `Keep the question under ${MAX_QUESTION_CHARS} characters.`;
    if (answer.trim().length > MAX_ANSWER_CHARS) return `Keep the answer under ${MAX_ANSWER_CHARS} characters.`;
    return null;
}

export function checkNote(learning: LearningSettings | null | undefined): string {
    if (learning && !learning.checks_enabled) return 'The agent uses it from the next customer on.';
    const base = 'It goes live by itself once it passes a check on your past customer questions.';
    if (!learning) return base;
    if (!learning.checks_charged) return `${base} The check is free.`;
    const { max_check_replays: replays, credits_per_check: each, max_check_credits: most } = learning;
    const credits = (n: number) => `${n.toLocaleString()} ${n === 1 ? 'credit' : 'credits'}`;
    // max_check_credits is replays times the price of an answer, so it is never a count of questions.
    if (typeof replays !== 'number' || typeof each !== 'number') {
        return `${base} The check uses up to ${credits(most)}, charged only for the past questions it answers.`;
    }
    return `${base} The check replays up to ${replays.toLocaleString()} past questions; each one it answers uses ${credits(each)}, ${credits(most)} at most.`;
}

const CHECKING: LearningLine = {
    tone: 'info', title: 'Checking it on past questions', detail: 'It goes live by itself if it passes.',
};

function waitingOrLook(state: string | null | undefined, reason: string | null | undefined): LearningLine | null {
    if (state === 'waiting') return { tone: 'warning', title: 'Not checked yet', detail: reason?.trim() || null };
    if (state === 'needs_look') {
        return { tone: 'danger', title: 'Needs a look before it goes live', detail: reason?.trim() || null };
    }
    return null;
}

export function answerLine(answer: TaughtAnswer | null | undefined): LearningLine | null {
    if (!answer) return null;
    if (answer.status === 'applied') {
        const since = shortDate(answer.applied_at);
        return { tone: 'success', title: 'Learned', detail: since ? `Live for customers since ${since}.` : null };
    }
    if (answer.status === 'testing' || answer.auto === 'checking') return CHECKING;
    const held = waitingOrLook(answer.auto, answer.reason);
    if (held) return held;
    if (answer.status === 'draft' || answer.status === 'ready' || answer.status === 'failed_test') {
        return { tone: 'neutral', title: 'Answer drafted', detail: 'Open Improvement to learn it.' };
    }
    return null;
}

// Only answers that went through Learn or Teach get a line.
export function suggestionLine(suggestion: ImprovementSuggestion): LearningLine | null {
    const auto = suggestion.auto;
    if (suggestion.kind !== 'answer' || !auto) return null;
    if (suggestion.status === 'applied') return null;
    if ((suggestion.status === 'testing' && !suggestion.test_stale) || auto.state === 'checking') return CHECKING;
    return waitingOrLook(auto.state, auto.reason);
}

export function teachKey(groupKey: string | null | undefined): string | undefined {
    const key = (groupKey ?? '').trim();
    return key ? key : undefined;
}

export function lastTeamReply(transcript: { role: string; author_id: string | null; content: string }[] | null | undefined): string {
    const turns = Array.isArray(transcript) ? transcript : [];
    for (let i = turns.length - 1; i >= 0; i -= 1) {
        const turn = turns[i]!;
        if (turn.role === 'agent' && turn.author_id && turn.content.trim()) return turn.content.trim();
    }
    return '';
}

export function teachAction(answer: TaughtAnswer | null | undefined): string | null {
    if (!answer) return TEACH_ACTION;
    if (answer.status === 'applied' || answer.status === 'testing' || answer.auto === 'checking') return null;
    return TEACH_AGAIN;
}

// Lets a row show a just-taught answer before the next read.
export function taughtFromSuggestion(suggestion: ImprovementSuggestion): TaughtAnswer {
    return {
        id: suggestion.id,
        status: suggestion.status,
        answer: suggestion.proposed_answer,
        auto: suggestion.auto?.state ?? null,
        reason: suggestion.auto?.reason ?? null,
        applied_at: suggestion.applied_at,
    };
}

export function ticketTaughtFromSuggestion(suggestion: ImprovementSuggestion): TicketTaught {
    return { ...taughtFromSuggestion(suggestion), question: suggestion.question, key: suggestion.cluster_key };
}
