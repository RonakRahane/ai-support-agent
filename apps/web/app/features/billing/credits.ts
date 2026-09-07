// The server measures spend; nothing here invents a date or a balance part, or shows a missing figure as zero.

import type { Tone } from '@repo/ui/tone';
import type { CreditBalance, CreditLedgerEntry, CreditSummary } from '../../lib/api';

// The 80% and 95% warnings come from the server and are measured on the balance, not the share spent.
export type CreditLevel = 'ok' | 'warning' | 'critical' | 'depleted';

export interface CreditNotice {
    level: Exclude<CreditLevel, 'ok'>;
    tone: Tone;
    headline: string;
    detail: string;
}

const NOTICES: Record<Exclude<CreditLevel, 'ok'>, Omit<CreditNotice, 'level'>> = {
    warning: {
        tone: 'warning',
        headline: 'Most of this month’s credits are spent',
        detail:
            'Nothing has changed for your customers yet. A top-up or an upgrade now avoids the gap; both take effect immediately.',
    },
    critical: {
        tone: 'danger',
        headline: 'Almost out of credits',
        detail:
            'When the balance reaches zero the agent stops answering new messages and customers are asked to contact you directly.',
    },
    depleted: {
        tone: 'danger',
        headline: 'Out of credits — the agent has stopped answering',
        detail:
            'New customer messages are being turned away with a notice asking them to contact you directly. A top-up restores service on the next message; nothing needs to be restarted.',
    },
};

export function depletionNotice(summary: CreditSummary): CreditNotice | null {
    if (summary.unlimited) return null;
    const level = summary.level as CreditLevel;
    const notice = level === 'ok' ? undefined : NOTICES[level as Exclude<CreditLevel, 'ok'>];
    return notice ? { level: level as Exclude<CreditLevel, 'ok'>, ...notice } : null;
}

export function balanceMeter(summary: CreditSummary): { percent: number; tone: Tone } {
    if (summary.unlimited) return { percent: 100, tone: 'neutral' };
    const spendable = summary.consumed + summary.balance;
    const percent = spendable > 0 ? (summary.balance / spendable) * 100 : 0;
    const tone: Tone =
        summary.level === 'depleted' || summary.level === 'critical'
            ? 'danger'
            : summary.level === 'warning'
              ? 'warning'
              : 'success';
    return { percent, tone };
}

// Projects from answer spend only; plan credits renew on the 1st, so a projection past then says so.
export function projectionLabel(balance: CreditBalance, now: number = Date.now()): string {
    if (balance.unlimited) return 'No limit on this plan.';
    const { days_remaining: days, window_days: window, message_credits: spent } = balance.projection;
    if (days === 0) return 'No credits left.';
    if (days === null) {
        return `No credits were used on answers in the last ${window} days, so there is nothing to project from.`;
    }
    const rate = typeof spent === 'number'
        ? `the ${spent.toLocaleString()} ${spent === 1 ? 'credit' : 'credits'} answers used in the last ${window} days`
        : `the last ${window} days’ rate`;
    const renewal = resetsAt(balance.period);
    const untilRenewal = renewal ? Math.ceil((renewal.getTime() - now) / 86_400_000) : null;
    if (untilRenewal !== null && untilRenewal > 0 && days >= untilRenewal) {
        return `Enough to last until plan credits renew, at ${rate}.`;
    }
    return `About ${days.toLocaleString()} ${days === 1 ? 'day' : 'days'} left, at ${rate}.`;
}

const LINE_LABELS: Record<string, string> = {
    carried_over: 'Carried over from earlier months',
    allocation: 'Plan allocation',
    plan_change: 'Plan change',
    topup: 'Purchased',
    refund: 'Refunded',
    refund_withdrawal: 'Taken back for a refunded purchase',
    manual_adjustment: 'Manual adjustment',
    messages: 'Answers',
    knowledge: 'Crawling and indexing',
    other_charges: 'Other charges',
    expiry: 'Expired unused',
    // Older servers send these types without a statement line.
    consumption: 'Credits used',
    adjustment: 'Adjusted: refunds, plan changes, support',
};

const OLDER_SERVER_ORDER = ['allocation', 'topup', 'consumption', 'refund', 'adjustment', 'expiry'] as const;

export function lineLabel(line: string): string {
    return LINE_LABELS[line] ?? line;
}

export interface MovementRow {
    key: string;
    label: string;
    amount: number;
}

// The server's statement, or per-type totals from an older server.
export function statementRows(summary: CreditSummary): MovementRow[] {
    const lines = summary.statement
        ?? OLDER_SERVER_ORDER.map((key) => ({ line: key, amount: summary.movements?.[key] ?? 0 }));
    return lines
        .filter((line) => line.amount !== 0)
        .map((line) => ({ key: line.line, label: lineLabel(line.line), amount: line.amount }));
}

// The balance as a sum of its parts; null without a statement, since older totals may not add up.
export function statementSentence(summary: CreditSummary): string | null {
    if (!summary.statement) return null;
    const left = `${summary.balance.toLocaleString()} left`;
    if (summary.statement.length === 0) return left;
    const terms = summary.statement.map((line, index) => {
        const size = `${Math.abs(line.amount).toLocaleString()} ${lineLabel(line.line).toLowerCase()}`;
        if (index === 0) return line.amount < 0 ? `−${size}` : size;
        return `${line.amount < 0 ? '−' : '+'} ${size}`;
    });
    return `${terms.join(' ')} = ${left}`;
}

export function entryLabel(entry: Pick<CreditLedgerEntry, 'entry_type' | 'line'>): string {
    return lineLabel(entry.line ?? entry.entry_type);
}

export function signed(amount: number): string {
    return `${amount > 0 ? '+' : ''}${amount.toLocaleString()}`;
}

const PERIOD = /^(\d{4})-(\d{2})$/;

// period is a UTC calendar month; the plan's credits renew at 00:00 UTC on the 1st of the next one.
function resetsAt(period: string): Date | null {
    const match = PERIOD.exec(period);
    // month is 1-based, so Date.UTC(year, month, 1) is the first day of the next month.
    return match ? new Date(Date.UTC(Number(match[1]), Number(match[2]), 1)) : null;
}

export function creditMonth(period: string): string {
    const match = PERIOD.exec(period);
    if (!match) return period;
    return new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, 1))
        .toLocaleDateString(undefined, { month: 'long', year: 'numeric', timeZone: 'UTC' });
}

// Shown in UTC: renewal is at UTC midnight, so a local date could be a day off.
export function resetLabel(period: string): string | null {
    const at = resetsAt(period);
    return at ? `${at.toLocaleDateString(undefined, { month: 'short', day: 'numeric', timeZone: 'UTC' })} (UTC)` : null;
}

export interface BurnPoint {
    date: string;
    credits: number;
    messages: number;
    // Credits the day's answers owed, and how many of those were not charged.
    owed: number;
    unbilledCredits: number;
    unbilled: boolean;
}

// Charged and owed credits stay separate, so a day charged less than it owed shows as a defect.
export function burnSeries(
    credits: { date: string; credits: number; message_credits?: number }[],
    messages: { date: string; messages: number; credits_owed?: number }[],
    unlimited = false,
): BurnPoint[] {
    const byDate = new Map(messages.map((point) => [point.date, point]));
    return credits.map((point) => {
        const day = byDate.get(point.date);
        const answered = day?.messages ?? 0;
        const owed = day?.credits_owed ?? answered;
        const unbilledCredits = unlimited ? 0 : Math.max(0, owed - (point.message_credits ?? point.credits));
        return {
            date: point.date,
            credits: point.credits,
            messages: answered,
            owed,
            unbilledCredits,
            unbilled: unbilledCredits > 0,
        };
    });
}
