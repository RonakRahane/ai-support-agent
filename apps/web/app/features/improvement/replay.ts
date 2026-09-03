import type { ImprovementSuggestion, ReplayCaseResult } from '../../lib/api';

// A replay takes 20-60 s a question, so a 5 s poll is frequent enough.
export const TEST_POLL_MS = 5_000;

const count = (value: unknown): number =>
    typeof value === 'number' && Number.isFinite(value) && value > 0 ? Math.floor(value) : 0;

const plural = (n: number, one: string, many: string) => `${n.toLocaleString()} ${n === 1 ? one : many}`;

export function testButtonLabel(suggestion: ImprovementSuggestion, maxCredits: number | null, charged = true): string {
    const verb = suggestion.status === 'draft' ? 'Test this fix' : 'Test again';
    if (maxCredits === null) return verb;
    return charged ? `${verb} · up to ${plural(count(maxCredits), 'credit', 'credits')}` : `${verb} · free`;
}

export function learnButtonLabel(maxCredits: number | null, charged = true): string {
    if (maxCredits === null) return 'Learn this';
    return charged ? `Learn this · up to ${plural(count(maxCredits), 'credit', 'credits')}` : 'Learn this · free check';
}

export function elapsedLabel(fromIso: string | null | undefined, now: number): string | null {
    const started = fromIso ? Date.parse(fromIso) : Number.NaN;
    if (Number.isNaN(started)) return null;
    const seconds = Math.max(0, Math.round((now - started) / 1000));
    if (seconds < 60) return `${seconds} s`;
    const minutes = Math.floor(seconds / 60);
    return minutes < 10 ? `${minutes} min ${seconds % 60} s` : `${minutes} min`;
}

export interface RunningModel {
    headline: string;
    elapsed: string | null;
    stopped: boolean;
}

export function runningModel(suggestion: ImprovementSuggestion, now: number): RunningModel | null {
    if (suggestion.status !== 'testing') return null;
    if (suggestion.test_stale) return { headline: 'The test stopped before finishing.', elapsed: null, stopped: true };
    const result = suggestion.test_result ?? {};
    // A question count, never max_credits, which is the credit ceiling.
    const replays = count(result.max_replays);
    const what = replays > 0 ? plural(replays, 'past question', 'past questions') : 'past questions';
    return {
        headline: result.state === 'queued' ? `Starting the test on ${what}…` : `Testing on ${what}…`,
        elapsed: elapsedLabel(result.started_at, now),
        stopped: false,
    };
}

export const OUTCOME_LABELS: Record<string, string> = {
    failed: 'Failed',
    answered: 'Answered',
    handed_off: 'Handed off',
    clarified: 'Asked to clarify',
    other: 'Not answered',
    error: 'Could not replay',
};

export function outcomeLabel(value: string | undefined): string {
    if (!value) return 'Not recorded';
    return OUTCOME_LABELS[value] ?? value.replace(/_/g, ' ');
}

export interface TargetRow {
    key: string;
    question: string;
    before: string;
    after: string;
    used: boolean;
    fixed: boolean;
    excerpt: string;
    note: string | null;
}

export interface GuardRow {
    key: string;
    question: string;
    after: string;
    note: string | null;
}

export interface TestResultModel {
    passed: boolean;
    headline: string;
    usedLabel: string;
    targets: TargetRow[];
    guards: {
        compared: number;
        unchanged: number;
        changed: GuardRow[];
        leftOut: GuardRow[];
    };
    credits: string;
    note: string | null;
}

export const LEFT_OUT_NOTE = 'Left out — not answered without this fix either';
export const CONTROL_ERROR_NOTE = 'Could not be re-checked without this fix.';

function targetRow(result: ReplayCaseResult, index: number, answer: boolean): TargetRow {
    const used = answer ? result.cites_candidate === true : result.candidate_in_prompt === true;
    const unverified = result.after === 'answered' && result.verified === false;
    return {
        key: `${index}-${result.run_id ?? result.question}`,
        question: result.question?.trim() || 'Question not recorded',
        before: outcomeLabel(result.before),
        after: outcomeLabel(result.after),
        used,
        fixed: result.after === 'answered' && result.verified === true && used,
        excerpt: (result.answer_excerpt ?? '').trim(),
        note: result.error?.trim() || result.note?.trim() || (unverified ? 'Did not pass verification.' : null),
    };
}

export function testResultModel(suggestion: ImprovementSuggestion): TestResultModel | null {
    const result = suggestion.test_result;
    if (suggestion.status !== 'ready' && suggestion.status !== 'failed_test') return null;
    if (!result || typeof result.passed !== 'boolean') return null;
    const answer = suggestion.kind === 'answer';
    return {
        passed: result.passed,
        headline: result.reason?.trim() || (result.passed ? 'The test passed.' : 'The test did not pass.'),
        usedLabel: answer ? 'Used this answer' : 'Rule in its instructions',
        targets: (Array.isArray(result.targets) ? result.targets : []).map((t, i) => targetRow(t, i, answer)),
        guards: guardSummary(Array.isArray(result.guards) ? result.guards : []),
        credits: `${plural(count(result.credits_charged), 'credit', 'credits')} used`,
        note: answer ? null : result.note?.trim() || null,
    };
}

// A guard that fails with and without the fix is 'unrelated': shown apart, never as a failure.
function guardSummary(guards: ReplayCaseResult[]): TestResultModel['guards'] {
    const row = (guard: ReplayCaseResult, index: number, note: string | null): GuardRow => ({
        key: `${index}-${guard.run_id ?? guard.question}`,
        question: guard.question?.trim() || 'Question not recorded',
        after: outcomeLabel(guard.after),
        note,
    });
    const leftOut: GuardRow[] = [];
    const changed: GuardRow[] = [];
    guards.forEach((guard, index) => {
        if (guard.unrelated) leftOut.push(row(guard, index, LEFT_OUT_NOTE));
        else if (guard.after !== guard.before) {
            const note = guard.control_error ? CONTROL_ERROR_NOTE : guard.error?.trim() || guard.note?.trim() || null;
            changed.push(row(guard, index, note));
        }
    });
    const compared = guards.length - leftOut.length;
    return { compared, unchanged: compared - changed.length, changed, leftOut };
}
