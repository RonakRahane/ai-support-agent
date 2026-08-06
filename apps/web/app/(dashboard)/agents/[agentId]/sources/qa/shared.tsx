'use client';

import { AlertTriangle, Loader2 } from '../../../../../components/glyphs';

import type { QAStatus } from '../../../../../lib/api';

export const STATUSES: Record<QAStatus, { label: string; note: string; empty: string }> = {
    draft: {
        label: 'Needs review',
        note: 'Generated from your documents and not yet used in answers. Check each answer against the page it cites; approving makes it available to the agent.',
        empty: 'Nothing waiting for review. Pick a document above and generate pairs from it.',
    },
    approved: {
        label: 'Approved',
        note: 'The agent can answer customers with these now. Each pair records who approved it.',
        empty: 'Nothing approved yet. Until you approve a pair, the agent answers from your documents alone.',
    },
    stale: {
        label: 'Stale',
        note: 'The document behind these changed and no longer supports them, so they have stopped answering customers.',
        empty: 'Nothing has gone stale. Pairs land here when a document is re-indexed and the new text stops supporting them.',
    },
    rejected: {
        label: 'Rejected',
        note: 'Turned down and not used in answers. Kept so the same question is not proposed again.',
        empty: 'Nothing has been turned down.',
    },
};

export const STATUS_ORDER: QAStatus[] = ['draft', 'approved', 'stale', 'rejected'];
export const BTN = 'px-3 py-1.5 text-xs rounded-lg border border-ghost hover:bg-surface-hover transition-colors disabled:opacity-40';
export const PRIMARY = `${BTN} bg-surface-hover font-medium text-foreground`;

// Generation runs on a worker and the 202 says nothing more, so poll every 5 s for up to 2.5 min.
export const POLL_MS = 5_000;
export const WATCH_MS = 150_000;

export function chip(selected: boolean): string {
    return `px-3 py-1.5 text-xs rounded-lg border transition-colors ${selected ? 'border-ghost bg-card font-medium text-foreground' : 'border-transparent text-muted hover:bg-surface-hover'}`;
}

export { whenLabel } from '../../../../../lib/time';

export function locationLabel(page: number | null, heading: string | null): string {
    const parts = [page === null ? null : `page ${page}`, heading || null].filter(Boolean);
    return parts.length > 0 ? parts.join(' · ') : 'location not recorded';
}

export function Spinner() {
    return <div className="flex items-center justify-center py-16"><Loader2 size={24} className="text-muted animate-spin" /></div>;
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
    return (
        <div className="flex items-start gap-2 rounded-xl border border-danger/20 bg-danger/5 p-4 text-[13px] text-danger">
            <AlertTriangle size={15} className="mt-0.5 shrink-0" />
            <span>
                {message}
                {onRetry && (
                    <>{' '}<button type="button" onClick={onRetry} className="font-medium underline underline-offset-2">Try again</button></>
                )}
            </span>
        </div>
    );
}

export interface Notice { tone: 'good' | 'warn'; text: string; tab?: QAStatus }

export function NoticeNote({ notice, onGo, onDismiss }: { notice: Notice; onGo: (tab: QAStatus) => void; onDismiss: () => void }) {
    const tone = notice.tone === 'good'
        ? 'border-success/20 bg-success/5 text-success'
        : 'border-warning/25 bg-warning/5 text-warning';
    const tab = notice.tab;
    return (
        <div className={`rounded-xl border p-4 text-[13px] space-y-2 ${tone}`}>
            <p className="max-w-3xl">{notice.text}</p>
            <div className="flex flex-wrap gap-2">
                {tab && <button onClick={() => onGo(tab)} className={`${BTN} text-muted`}>Go to {STATUSES[tab].label}</button>}
                <button onClick={onDismiss} className={`${BTN} text-muted`}>Dismiss</button>
            </div>
        </div>
    );
}

export function editNotice(before: QAStatus, after: QAStatus, team = false): string {
    if (before === 'approved' && after !== 'approved') {
        return 'Saved. This pair is back in Needs review and no longer answering customers. Approve it again once the wording is right.';
    }
    return team
        ? 'Saved. The edited answer is waiting in Needs review.'
        : 'Saved. The edited answer was checked against its sources and is waiting in Needs review.';
}
