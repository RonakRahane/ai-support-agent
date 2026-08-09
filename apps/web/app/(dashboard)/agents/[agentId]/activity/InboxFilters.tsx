'use client';

import { Chip } from '@repo/ui/chip';
import type { InboxCounts, InboxOrder, InboxPriority, InboxState, SentimentFilter } from '../../../../lib/api';
import { OPEN_STATES, describeState } from '../../../../features/inbox/state';
import { SENTIMENT_FILTERS } from '../../../../features/inbox/sentiment';
import type { InboxFilters as Filters } from '../../../../features/inbox/useInbox';

const PRIORITIES: InboxPriority[] = ['critical', 'high', 'medium', 'low'];

function stateCount(counts: InboxCounts | null, state: InboxState): number | null {
    return counts?.by_state?.[state] ?? null;
}

function Count({ value }: { value: number | null }) {
    if (value === null) return null;
    return <span className="ml-1.5 tabular-nums text-muted">{value}</span>;
}

function QueueRow({ filters, counts, onChange }: {
    filters: Filters;
    counts: InboxCounts | null;
    onChange: (next: Filters) => void;
}) {
    const pick = (next: Partial<Filters>) =>
        onChange({ ...filters, state: null, status: 'open', ...next });

    return (
        <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Queue">
            <Chip active={filters.state === null && filters.status === 'open'} onClick={() => pick({})}>
                Open<Count value={counts?.open ?? null} />
            </Chip>
            {OPEN_STATES.map((state) => (
                <Chip
                    key={state}
                    active={filters.state === state}
                    title={describeState(state).blurb}
                    onClick={() => pick({ state })}
                >
                    {describeState(state).label}<Count value={stateCount(counts, state)} />
                </Chip>
            ))}
            <span className="mx-1 hidden h-4 w-px bg-ghost sm:block" aria-hidden />
            <Chip active={filters.state === null && filters.status === 'resolved'} onClick={() => pick({ status: 'resolved' })}>
                Resolved<Count value={counts?.resolved ?? null} />
            </Chip>
            <Chip active={filters.state === null && filters.status === 'closed'} onClick={() => pick({ status: 'closed' })}>
                Closed<Count value={counts?.closed ?? null} />
            </Chip>
            <Chip active={filters.state === null && filters.status === 'all'} onClick={() => pick({ status: 'all' })}>
                All
            </Chip>
        </div>
    );
}

function Pick<T extends string>({ label, value, options, onChange }: {
    label: string;
    value: T | '';
    options: { value: T | ''; label: string }[];
    onChange: (value: T | '') => void;
}) {
    return (
        <label className="relative inline-flex items-center">
            <span className="sr-only">{label}</span>
            <select
                value={value}
                onChange={(event) => onChange(event.target.value as T | '')}
                className={`h-9 cursor-pointer appearance-none rounded-[18px] border bg-card pl-3 pr-7 text-[13px] transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
                    value === '' ? 'text-muted' : 'font-medium text-foreground'
                }`}
            >
                {options.map((option) => (
                    <option key={option.value} value={option.value}>{option.label}</option>
                ))}
            </select>
            <svg aria-hidden viewBox="0 0 16 16" className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-muted">
                <path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
        </label>
    );
}

function NarrowRow({ filters, onChange }: {
    filters: Filters;
    onChange: (next: Filters) => void;
}) {
    const set = (next: Partial<Filters>) => onChange({ ...filters, ...next });

    return (
        <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Narrow the queue">
            <Pick<InboxPriority>
                label="Priority"
                value={filters.priority ?? ''}
                onChange={(value) => set({ priority: value === '' ? null : value })}
                options={[
                    { value: '', label: 'Priority' },
                    ...PRIORITIES.map((priority) => ({ value: priority, label: priority[0]!.toUpperCase() + priority.slice(1) })),
                ]}
            />
            <Pick<SentimentFilter>
                label="Sentiment"
                value={filters.sentiment ?? ''}
                onChange={(value) => set({ sentiment: value === '' ? null : value })}
                options={[
                    { value: '', label: 'Sentiment' },
                    ...SENTIMENT_FILTERS.map((option) => ({ value: option.key as SentimentFilter, label: option.label })),
                ]}
            />
            <Pick<'4' | '24'>
                label="Age"
                value={filters.minAgeHours === 4 ? '4' : filters.minAgeHours === 24 ? '24' : ''}
                onChange={(value) => set({ minAgeHours: value === '' ? null : Number(value) })}
                options={[
                    { value: '', label: 'Age' },
                    { value: '4', label: 'Over 4 hours' },
                    { value: '24', label: 'Over a day' },
                ]}
            />
            <span className="mx-0.5 hidden h-4 w-px bg-ghost sm:block" aria-hidden />
            <Pick<InboxOrder>
                label="Sort"
                value={filters.order}
                onChange={(value) => { if (value !== '') set({ order: value }); }}
                options={[
                    { value: 'priority', label: 'Priority first' },
                    { value: 'newest', label: 'Newest first' },
                ]}
            />
        </div>
    );
}

export function InboxFilters({ filters, counts, countsError, onChange }: {
    filters: Filters;
    counts: InboxCounts | null;
    countsError: string | null;
    onChange: (next: Filters) => void;
}) {
    return (
        <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
                <QueueRow filters={filters} counts={counts} onChange={onChange} />
                <NarrowRow filters={filters} onChange={onChange} />
            </div>
            {countsError && (
                <p className="text-[12px] text-danger">
                    Counts unavailable, so the numbers above are missing rather than zero: {countsError}
                </p>
            )}
        </div>
    );
}
