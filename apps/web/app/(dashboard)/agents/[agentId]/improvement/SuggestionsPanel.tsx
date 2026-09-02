'use client';

import Link from 'next/link';
import { useAuth } from '@clerk/nextjs';
import { Card, Panel } from '@repo/ui/card';
import { Chip } from '@repo/ui/chip';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Skeleton } from '@repo/ui/skeleton';

import { AlertTriangle } from '../../../../components/glyphs';
import {
    BILLING_HREF, PLAN_GATE, SECTION_HINT, SECTION_TITLE, emptyState, filterChips, showChips,
} from '../../../../features/improvement/suggestions';
import type { SuggestionView } from '../../../../features/improvement/suggestionWrites';
import { useSuggestions } from '../../../../features/improvement/useSuggestions';
import type { SuggestionFilter } from '../../../../lib/api';
import { NESTED_CARD, SuggestionCard, type CardPage } from './SuggestionCard';

const LOAD_FAILED = 'Suggested fixes could not be loaded';

export function SuggestionsPanel({ agentId }: { agentId: string }) {
    const suggestions = useSuggestions(agentId);
    const { filter, setFilter, view, loading, error, reload } = suggestions;
    const { userId } = useAuth();

    if (!view) {
        return error ? (
            <ErrorState
                icon={<AlertTriangle size={15} />}
                title={LOAD_FAILED}
                message={error}
                onRetry={reload}
                retrying={loading}
            />
        ) : (
            <SuggestionsSkeleton />
        );
    }

    const page: CardPage = {
        agentId, viewerId: userId, enabled: view.enabled, now: suggestions.now,
        testing: view.suggestions.some((s) => s.status === 'testing' && !s.test_stale),
    };

    return (
        <Panel title={SECTION_TITLE} hint={SECTION_HINT}>
            <div className="space-y-5">
                {showChips(view.counts, filter) && <FilterChips view={view} filter={filter} onSelect={setFilter} />}
                {!view.enabled && <PlanGate />}
                {error ? (
                    <ErrorState title={LOAD_FAILED} message={error} onRetry={reload} retrying={loading} />
                ) : view.filter !== filter ? (
                    <CardsSkeleton />
                ) : view.suggestions.length > 0 ? (
                    <ul className="space-y-4">
                        {view.suggestions.map((suggestion) => (
                            <SuggestionCard
                                key={suggestion.id}
                                suggestion={suggestion}
                                page={page}
                                on={{
                                    save: (body) => suggestions.edit(suggestion.id, body),
                                    dismiss: () => suggestions.dismiss(suggestion.id),
                                    apply: () => suggestions.apply(suggestion.id),
                                    learn: () => suggestions.learn(suggestion.id),
                                    rollBack: (reason) => suggestions.rollBack(suggestion.id, reason),
                                    test: () => suggestions.test(suggestion.id),
                                }}
                            />
                        ))}
                    </ul>
                ) : (
                    (view.enabled || filter !== 'open') && <EmptyState flush {...emptyState(filter)} />
                )}
            </div>
        </Panel>
    );
}

function FilterChips({ view, filter, onSelect }: {
    view: SuggestionView;
    filter: SuggestionFilter;
    onSelect: (filter: SuggestionFilter) => void;
}) {
    return (
        <div role="group" aria-label="Filter suggested fixes" className="flex flex-wrap gap-2">
            {filterChips(view.counts, filter).map((chip) => (
                <Chip key={chip.id} active={chip.active} onClick={() => onSelect(chip.id)}>
                    {chip.label}
                    {chip.count !== null && <>{' '}<span className="text-muted">{chip.count}</span></>}
                </Chip>
            ))}
        </div>
    );
}

function PlanGate() {
    return (
        <p className="rounded-lg bg-surface-hover px-4 py-3 text-[13px] text-foreground">
            {PLAN_GATE}{' '}
            <Link href={BILLING_HREF} className="whitespace-nowrap font-medium underline underline-offset-2 hover:text-muted">
                See plans
            </Link>
        </p>
    );
}

function SuggestionsSkeleton() {
    return (
        <Panel title={SECTION_TITLE} hint={SECTION_HINT}>
            <div className="space-y-5">
                <div className="flex gap-2">
                    {[64, 80, 96].map((width) => <Skeleton key={width} width={width} height={36} rounded="rounded-[18px]" />)}
                </div>
                <CardsSkeleton />
            </div>
        </Panel>
    );
}

function CardsSkeleton() {
    return (
        <div role="status" aria-label="Loading suggested fixes" className="space-y-4">
            {[0, 1].map((row) => (
                <Card key={row} padding="none" className={`space-y-3 ${NESTED_CARD}`}>
                    <div className="flex justify-between">
                        <Skeleton width={56} />
                        <Skeleton width={48} height={18} rounded="rounded-md" />
                    </div>
                    <Skeleton width="45%" height={14} />
                    <Skeleton />
                    <Skeleton width="70%" />
                </Card>
            ))}
        </div>
    );
}
