'use client';

import { Card } from '@repo/ui/card';
import { IconButton } from '@repo/ui/icon-button';
import { Loading } from '@repo/ui/spinner';
import { Stat, StatGrid } from '@repo/ui/stat';
import { Trash2 } from '../../../../components/glyphs';
import type { TraceDetail } from '../../../../lib/api';
import { formatDuration, traceQuestion } from '../../../../features/analytics/traces';
import { DELETE_COPY } from '../../../../features/deletes/rows';
import { RetrievalPipeline } from './RetrievalPipeline';
import { OutcomeBadge } from './TraceList';
import { PhaseRow, ToolCallRow } from './TraceSteps';

export function TraceDetailPanel({ detail, loading, onDelete }: {
    detail: TraceDetail | null;
    loading: boolean;
    onDelete: ((id: string) => void) | null;
}) {
    if (loading) return <Loading pad="py-20" />;

    if (!detail) {
        return (
            <div className="rounded-xl border border-ghost p-10 text-center text-sm text-muted">
                Select a trace to inspect the agent&apos;s reasoning.
            </div>
        );
    }

    const question = traceQuestion(detail.phases);

    return (
        <div className="space-y-5">
            <Card className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[11px] uppercase tracking-wider text-muted">The customer asked</span>
                    <div className="flex items-center gap-1.5">
                        <OutcomeBadge outcome={detail.outcome} />
                        {onDelete && (
                            <IconButton
                                label={DELETE_COPY.trace.label}
                                tone="danger"
                                icon={<Trash2 size={14} />}
                                onClick={() => onDelete(detail.trace_id)}
                            />
                        )}
                    </div>
                </div>
                <p className="text-[14px] leading-relaxed text-foreground">
                    {question ?? <span className="italic text-muted">No question was recorded for this run.</span>}
                </p>
                <p className="font-mono text-[10px] text-muted">{detail.trace_id}</p>
            </Card>

            <StatGrid columns={4}>
                <Stat label="Lookups" value={String(detail.totals.tool_call_count)} />
                <Stat label="Steps" value={String(detail.totals.phase_count)} />
                <Stat label="Lookup time" value={formatDuration(detail.totals.total_duration_ms)} />
                {/* Zero tokens means not recorded, not free, so it renders a dash. */}
                <Stat
                    label="Tokens"
                    value={detail.totals.tokens_used ? String(detail.totals.tokens_used) : '—'}
                />
            </StatGrid>

            <RetrievalPipeline stages={detail.rag_stages} />

            <section>
                <h2 className="text-sm font-semibold mb-2">Tool calls</h2>
                {detail.tool_calls.length === 0 ? (
                    <p className="text-xs text-muted rounded-lg border border-ghost p-4">
                        No tool calls were recorded for this run.
                    </p>
                ) : (
                    <ol className="space-y-2">
                        {detail.tool_calls.map((call) => (
                            <ToolCallRow key={call.id} call={call} />
                        ))}
                    </ol>
                )}
            </section>

            <section>
                <h2 className="text-sm font-semibold mb-2">Runtime phases</h2>
                <ol className="space-y-2">
                    {detail.phases.map((phase) => (
                        <PhaseRow key={phase.id} phase={phase} />
                    ))}
                </ol>
            </section>
        </div>
    );
}
