// A rate with nothing to divide by is null and shows as a dash, never 0%.

import type { LearnedProof, LearningSettings, TaughtAnswer } from './learning';

export interface OutcomeCounts {
    handled: number;
    handed_off: number;
    complaint: number;
    other: number;
    rate: number | null;
}

export interface HandledByAi {
    last_7_days: OutcomeCounts;
    last_30_days: OutcomeCounts;
    weekly: (OutcomeCounts & { week_start: string })[];
}

export interface QuestionGroupStat {
    key: string;
    question: string;
    asked: number;
    answered: number;
    failed: number;
    clarified: number;
    success_rate: number | null;
    gap_id: string | null;
    last_asked_at: string | null;
    answer?: TaughtAnswer | null;
}

export interface FailingQuestions {
    window_days: number;
    runs_considered: number;
    truncated: boolean;
    groups: QuestionGroupStat[];
}

export interface ConfidenceBucket {
    low: number;
    high: number;
    answers: number;
    bad: number;
    bad_rate: number | null;
    mean_confidence: number | null;
}

export interface ConfidenceCheck {
    window_days: number;
    labelled: number;
    enough_data: boolean;
    error: number | null;
    buckets: ConfidenceBucket[];
}

export interface ImprovementMeasure {
    // When the server computed these; cached for up to a minute.
    computed_at?: string;
    handled: HandledByAi;
    questions: FailingQuestions;
    calibration: ConfidenceCheck;
    learning?: LearningSettings;
    proof?: LearnedProof;
}
