'use client';

import { useState } from 'react';
import { AlertTriangle, Search } from '../../../../components/glyphs';
import { Chip } from '@repo/ui/chip';
import { ErrorState } from '@repo/ui/error-state';
import type { TraceSummary } from '../../../../lib/api';
import { filterTraces, outcomeConfig, outcomeCounts, OUTCOME_FILTERS } from '../../../../features/analytics/traces';
import { useTraces } from '../../../../features/analytics/useTraces';
import { useCanDelete } from '../../../../features/deletes/useCanDelete';
import { useAgent } from '../../../../components/layout/AgentContext';
import { useConfirmDelete } from '../../../../components/deletes/ConfirmDelete';
import { TechnicalFigures } from './TechnicalFigures';
import { TraceDetailPanel } from './TraceDetailPanel';
import { TraceList } from './TraceList';
import { PageHeader } from '../../../../components/layout/PageHeader';

export default function TracesClient({ initial = null }: { initial?: TraceSummary[] | null }) {
    const [filter, setFilter] = useState('all');
    const [query, setQuery] = useState('');
    const {
        traces, selectedId, setSelectedId, detail, loadingList, loadingDetail, error, listError, listed, reload,
        remove, forget,
    } = useTraces(initial);
    const { activeAgentId } = useAgent();
    const counts = outcomeCounts(traces);
    const visible = filterTraces(traces, filter, query);
    const canDelete = useCanDelete();
    const deletes = useConfirmDelete('trace', remove, {
        onRemoved: forget, handOver: { selected: selectedId, ids: visible.map((t) => t.trace_id), select: setSelectedId },
    });

    return (
        <div className="flex flex-col h-full">
            <div className="mx-auto w-full max-w-[1400px] flex-1 space-y-4 sm:space-y-6 px-4 pb-12 pt-6 md:px-8">
                <PageHeader
                    title="Analytics"
                    description="Each question this agent handled, step by step: what it looked up, what it found, and whether the answer passed its checks before the customer saw it."
                    divider={false}
                />

                {listError && (
                    <ErrorState
                        icon={<AlertTriangle className="w-4 h-4" />}
                        message={listed ? `The trace list could not be refreshed: ${listError}` : `Traces could not be loaded: ${listError}`}
                        detail={listed ? 'What is shown is from the last time it loaded.' : 'This does not mean the agent has had no traffic — the list did not come back from the server.'}
                        onRetry={() => void reload()}
                    />
                )}
                {error && <ErrorState icon={<AlertTriangle className="w-4 h-4" />} message={error} />}

                {activeAgentId && <TechnicalFigures agentId={activeAgentId} />}

                <div className="flex flex-wrap items-center gap-2">
                    {OUTCOME_FILTERS.map((key) => (
                        <Chip key={key} active={filter === key} onClick={() => setFilter(key)}>
                            {key === 'all' ? 'All' : outcomeConfig(key).label}{' '}
                            {listed && <span className="text-muted">{counts[key] ?? 0}</span>}
                        </Chip>
                    ))}
                    <label className="ml-auto flex min-w-[220px] flex-1 items-center gap-2 rounded-xl border border-ghost bg-card px-3 py-1.5 text-muted transition-colors focus-within:border-subtle sm:flex-none">
                        <Search className="h-3.5 w-3.5 shrink-0" />
                        <input
                            type="search"
                            value={query}
                            onChange={(e) => setQuery(e.target.value)}
                            aria-label="Search traces by question or id"
                            placeholder="Search the question, or paste an id"
                            className="w-full border-none bg-transparent text-[12px] text-foreground outline-none placeholder:text-muted"
                        />
                    </label>
                </div>

                {listed && (
                    <p className="text-[11px] text-muted">
                        Counts cover the newest {traces.length} {traces.length === 1 ? 'question' : 'questions'}, your Testing-tab questions included and marked.
                    </p>
                )}

                <div className="grid grid-cols-1 lg:grid-cols-[320px_1fr] gap-4 sm:gap-6">
                    {!listed && listError ? <div /> : <TraceList
                        traces={visible}
                        total={traces.length}
                        loading={loadingList}
                        selectedId={selectedId}
                        onSelect={setSelectedId}
                        onClearFilters={() => { setFilter('all'); setQuery(''); }}
                        leaving={deletes.leaving}
                        onDelete={canDelete ? deletes.ask : null}
                    />}
                    <TraceDetailPanel detail={detail} loading={loadingDetail} onDelete={canDelete ? deletes.ask : null} />
                </div>
            </div>
            {deletes.dialog}
        </div>
    );
}
