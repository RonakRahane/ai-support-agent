import type { SuggestionConflict, SuggestionStatus } from './suggestions';

export type LearningState = 'checking' | 'learned' | 'needs_look' | 'waiting';

export interface TaughtAnswer {
    id: string;
    status: SuggestionStatus;
    answer?: string | null;
    auto: LearningState | null;
    reason: string | null;
    applied_at: string | null;
}

export interface TicketTaught extends TaughtAnswer {
    question: string;
    key: string | null;
}

export interface TicketTeaching {
    learning: LearningSettings;
    taught: TicketTaught | null;
}

export interface LearningSettings {
    enabled: boolean;
    checks_enabled: boolean;
    checks_charged: boolean;
    // A ceiling: only answered replays are charged.
    max_check_credits: number;
    max_check_replays?: number;
    credits_per_check?: number;
}

export interface TeachRequest {
    question: string;
    answer: string;
    gap_id?: string;
    ticket_id?: string;
    key?: string;
    customer_question?: string;
}

export interface TeachDraft {
    reusable: boolean;
    question: string;
    answer: string;
    why_not: string;
    customer_question: string;
    group_key: string;
}

export interface AnswerUses {
    customers: number;
    last_used_at: string | null;
    handed_off: number;
    since: string;
    // False when the answer predates the window, so `since` is the window's start.
    whole_life: boolean;
}

export interface LearnedProof {
    window_days: number;
    learned: number;
    customers: number;
    handed_off: number;
    answers: Record<string, AnswerUses>;
    repeats: { id: string; question: string; handed_off: number }[];
    outdated?: number;
    truncated: boolean;
}

export interface OutdatedMark {
    at: string;
    conflicts: SuggestionConflict[];
}

export interface LatestTicket {
    ticket_id: string;
    critical: boolean;
}

export interface NavCounts {
    ready: number;
    waiting?: number;
    open_tickets?: number;
    critical_tickets?: number;
    latest_tickets?: LatestTicket[];
}
