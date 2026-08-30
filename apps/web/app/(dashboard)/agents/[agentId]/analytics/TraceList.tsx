'use client';

import { CheckCircle2, HelpCircle, AlertTriangle, XCircle, Search, SearchX, Wrench } from '../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Badge } from '@repo/ui/badge';
import { EmptyState } from '@repo/ui/empty-state';
import { Loading } from '@repo/ui/spinner';
import { RowDeleteButton } from '../../../../components/deletes/RowDeleteButton';
import type { TraceSummary } from '../../../../lib/api';
import { outcomeConfig, timeAgo } from '../../../../features/analytics/traces';
import { DELETE_COPY, exitClass, exitInner } from '../../../../features/deletes/rows';

// Icons live here because features/analytics/traces.ts runs in the Node tests, which have no React.
const OUTCOME_ICON: Record<string, typeof CheckCircle2> = {
    answered: CheckCircle2,
    clarified: HelpCircle,
    escalated: AlertTriangle,
    blocked: XCircle,
    quota_exceeded: XCircle,
};

export function OutcomeBadge({ outcome }: { outcome: string }) {
    const config = outcomeConfig(outcome);
    const Icon = OUTCOME_ICON[outcome] ?? HelpCircle;
    return <Badge tone={config.tone} icon={<Icon className="w-3 h-3" />}>{config.label}</Badge>;
}

function TraceRow({ trace, active, leaving, onSelect, onDelete }: {
    trace: TraceSummary;
    active: boolean;
    leaving: boolean;
    onSelect: (id: string) => void;
    onDelete: ((id: string) => void) | null;
}) {
    return (
        <div className={exitClass(leaving)}>
            <div className={`group relative ${exitInner(leaving)}`}>
                <button
                    onClick={() => onSelect(trace.trace_id)}
                    className={`w-full text-left rounded-lg border py-3 pl-3 pr-11 transition-colors ${
                        active ? 'border-ghost bg-base' : 'border-transparent hover:bg-base'
                    }`}
                >
                    <div className="flex items-center justify-between gap-2">
                        <OutcomeBadge outcome={trace.outcome} />
                        <span className="text-[11px] text-muted">{timeAgo(trace.last_step_at)}</span>
                    </div>

                    <p className="mt-2 text-[13px] text-foreground line-clamp-2">
                        {trace.question || <span className="text-muted italic">No question recorded</span>}
                    </p>
                    <p className="mt-1 truncate font-mono text-[10px] text-muted">{trace.trace_id}</p>

                    <div className="mt-1.5 flex items-center gap-3 text-[11px] text-muted">
                        <span className="inline-flex items-center gap-1">
                            <Wrench className="w-3 h-3" />
                            {trace.tool_call_count} {trace.tool_call_count === 1 ? 'lookup' : 'lookups'}
                        </span>
                        <span>{trace.step_count} {trace.step_count === 1 ? 'step' : 'steps'}</span>
                        {trace.source === 'dashboard' && (
                            <span className="px-1 py-0.5 rounded bg-base border border-ghost">Testing tab</span>
                        )}
                    </div>
                </button>
                {onDelete && (
                    <RowDeleteButton
                        label={DELETE_COPY.trace.label}
                        onClick={() => onDelete(trace.trace_id)}
                        className="absolute right-2 top-2"
                    />
                )}
            </div>
        </div>
    );
}

export function TraceList({
    traces,
    total,
    loading,
    selectedId,
    onSelect,
    onClearFilters,
    leaving,
    onDelete,
}: {
    traces: TraceSummary[];
    total: number;
    loading: boolean;
    selectedId: string | null;
    onSelect: (id: string) => void;
    onClearFilters: () => void;
    leaving: ReadonlySet<string>;
    onDelete: ((id: string) => void) | null;
}) {
    if (loading) return <Loading pad="py-12" />;

    if (traces.length === 0) {
        return total === 0 ? (
            <EmptyState
                icon={<Search className="w-6 h-6" />}
                title="No traces yet"
                description="Traces appear here after the agent handles a conversation."
            />
        ) : (
            <EmptyState
                icon={<SearchX className="w-6 h-6" />}
                title="No trace matches"
                description={`This agent has ${total} recent ${total === 1 ? 'trace' : 'traces'}. None of them match the filter and search you have set.`}
                action={<Button onClick={onClearFilters}>Clear the filters</Button>}
            />
        );
    }

    return (
        <div className="space-y-1.5 lg:max-h-[70vh] lg:overflow-y-auto lg:pr-1">
            {traces.map((trace) => (
                <TraceRow
                    key={trace.trace_id}
                    trace={trace}
                    active={trace.trace_id === selectedId}
                    leaving={leaving.has(trace.trace_id)}
                    onSelect={onSelect}
                    onDelete={onDelete}
                />
            ))}
        </div>
    );
}
