// A rate with no asks is null, never 0%, and a fix still collecting data has no verdict.

import type { ImprovementSuggestion, ImpactVerdict } from '../../lib/api';
import { percent } from './measure';
import { usesLine } from './proof';
import { editorLabel, shortDate } from './suggestions';

export const VERDICT_LABELS: Record<Exclude<ImpactVerdict, 'collecting'>, string> = {
    helped: 'Helped',
    no_change: 'No change',
    worse: 'Worse',
};

// The server's default minimum asks, for an impact sent without one.
export const DEFAULT_MIN_ASKS = 5;

const rateOf = (value: unknown): number | null =>
    typeof value === 'number' && Number.isFinite(value) ? value : null;

const whole = (value: unknown): number =>
    typeof value === 'number' && Number.isFinite(value) && value > 0 ? Math.floor(value) : 0;

export function ratesLine(before: unknown, after: unknown): string {
    const was = rateOf(before);
    const now = rateOf(after);
    if (was !== null && now !== null) return `Failed ${percent(was)} of the time before, ${percent(now)} since.`;
    if (was === null && now !== null) return `Not asked before; failed ${percent(now)} of the time since.`;
    if (was !== null) return `Failed ${percent(was)} of the time before; not asked since.`;
    return 'Not asked before or since.';
}

export function verdictLabel(impact: ImprovementSuggestion['impact']): string | null {
    const verdict = impact?.verdict;
    if (verdict === 'collecting') {
        const asked = whole(impact?.new_asks ?? impact?.after?.asked);
        const needed = whole(impact?.min_asks) || DEFAULT_MIN_ASKS;
        return `Collecting data (${Math.min(asked, needed)} of ${needed})`;
    }
    return verdict && verdict in VERDICT_LABELS ? VERDICT_LABELS[verdict] : null;
}

export interface ImpactModel {
    verdict: string | null;
    rates: string | null;
    worse: boolean;
    applied: string | null;
    withoutProof: boolean;
    rolledBack: string | null;
    reason: string | null;
    truncated: boolean;
    // For a live answer: how many customers it answered.
    uses: string | null;
    // Verdict and rates are a nightly snapshot, so they say when it was taken.
    measured: string | null;
}

export function measuredLine(suggestion: ImprovementSuggestion): string | null {
    if (suggestion.status !== 'applied' || !suggestion.impact_measured_at) return null;
    const at = new Date(suggestion.impact_measured_at);
    if (Number.isNaN(at.getTime())) return null;
    const when = at.toLocaleString(undefined, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    return `Before and after last measured ${when}; measured again each night.`;
}

function appliedLine(suggestion: ImprovementSuggestion, viewerId?: string | null): string | null {
    if (!suggestion.applied_at) {
        return suggestion.kind === 'rule' ? 'Approved on the Memory page' : null;
    }
    const who = editorLabel(suggestion.applied_by, viewerId);
    return `Applied${who ? ` by ${who}` : ''} · ${shortDate(suggestion.applied_at)}`;
}

function rolledBackLine(suggestion: ImprovementSuggestion, viewerId?: string | null): string | null {
    if (suggestion.status !== 'rolled_back') return null;
    const record = suggestion.impact?.rolled_back;
    if (!record) return suggestion.kind === 'answer' ? 'Taken out on the Q&A page' : 'Rolled back';
    const who = editorLabel(record.by, viewerId);
    const when = shortDate(record.at);
    return `Rolled back${who ? ` by ${who}` : ''}${when ? ` · ${when}` : ''}`;
}

export function impactModel(suggestion: ImprovementSuggestion, viewerId?: string | null): ImpactModel | null {
    const { status, impact } = suggestion;
    if (status !== 'applied' && status !== 'rolled_back') return null;
    const measured = status === 'applied' || (impact?.verdict !== undefined && impact.verdict !== 'collecting');
    const verdict = measured ? verdictLabel(impact) : null;
    return {
        verdict,
        rates: verdict && impact ? ratesLine(impact.baseline?.rate, impact.after?.rate) : null,
        worse: status === 'applied' && impact?.verdict === 'worse',
        applied: appliedLine(suggestion, viewerId),
        withoutProof: impact?.baseline?.applied_without_proof === true,
        rolledBack: rolledBackLine(suggestion, viewerId),
        reason: impact?.rolled_back?.reason?.trim() || null,
        truncated: impact?.truncated === true,
        uses: status === 'applied' && suggestion.kind === 'answer' ? usesLine(suggestion.uses) : null,
        measured: measuredLine(suggestion),
    };
}

export const APPLY_UNPROVEN_TITLE = 'Apply without a passing test?';

export function applyUnprovenNote(kind: ImprovementSuggestion['kind']): string {
    return kind === 'rule'
        ? 'This rule has not been proven on past questions. The agent starts following it once it is applied.'
        : 'This answer has not been proven on past questions. Customers can get it as soon as it is applied.';
}

export const ROLLBACK_TITLE = 'Roll back this fix?';
export const ROLLBACK_REASON_MAX = 500;

export function rollbackNote(kind: ImprovementSuggestion['kind']): string {
    return kind === 'rule'
        ? 'The agent stops following this rule, and its entry on the Memory page is archived.'
        : 'Customers stop getting this answer. It stays on the Q&A page as rejected.';
}
