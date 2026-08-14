'use client';

import { useState } from 'react';
import { AlertTriangle, Inbox, ScanSearch } from '../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Chip } from '@repo/ui/chip';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { Stat, StatGrid } from '@repo/ui/stat';
import {
    gapTotals,
    MODE_FILTERS,
    STATUS_FILTERS,
    type ModeFilter,
} from '../../../../features/knowledge/gaps';
import { GAP_LIST_LIMIT, useKnowledgeGaps } from '../../../../features/knowledge/useKnowledgeGaps';
import { exitClass, exitInner } from '../../../../features/deletes/rows';
import { useConfirmDelete } from '../../../../components/deletes/ConfirmDelete';
import { useApi } from '../../../../lib/useApi';
import { GapCard } from './GapCard';
import { StaleSources } from './StaleSources';
import { PageHeader } from '../../../../components/layout/PageHeader';

export default function KnowledgeGapsPage() {
    const [status, setStatus] = useState('open');
    const [mode, setMode] = useState<ModeFilter>('all');
    const { gaps, learning, windowDays, loading, error, busyId, load, resolve, dismiss, recheck, draft, forget, activeAgentId } = useKnowledgeGaps(status, mode);
    const api = useApi();
    const deletes = useConfirmDelete('gap', api.deleteKnowledgeGap, { onRemoved: forget });

    const totals = gapTotals(gaps);

    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
            <PageHeader
                title="Knowledge gaps"
                description="Questions your customers asked that the knowledge base could not answer — and whether the fix worked."
            >
                <Button
                    onClick={() => load({ fresh: true })}
                    loading={loading}
                    icon={<ScanSearch size={14} className="text-muted" />}
                    title={activeAgentId ? "Re-runs gap detection over this agent's recent conversations, then reloads" : 'Reloads the stored gaps'}
                >
                    {activeAgentId ? 'Re-scan conversations' : 'Refresh'}
                </Button>
            </PageHeader>

            <p className="text-[13px] text-muted leading-relaxed max-w-3xl">
                Each row groups real questions the agent could not answer. The badge says why.
            </p>

            {!error && (
                <StatGrid columns={3}>
                    <Stat label="Gaps shown" value={totals.shown} />
                    <Stat
                        label={windowDays ? `Times asked · last ${windowDays} days` : 'Times these were asked'}
                        value={totals.asks}
                    />
                    <Stat label="Fixes that did not work" value={totals.stillFailing} tone={totals.stillFailing > 0 ? 'danger' : 'neutral'} />
                </StatGrid>
            )}

            {error && <ErrorState icon={<AlertTriangle size={15} />} message={error} onRetry={load} retryLabel="Reload" retrying={loading} />}

            <StaleSources agentId={activeAgentId} />

            <Filters status={status} mode={mode} onStatus={setStatus} onMode={setMode} />

            {loading ? (
                <Loading size={22} pad="py-20" />
            ) : gaps.length === 0 && !error ? (
                <NoGaps status={status} />
            ) : (
                <div className="space-y-3">
                    {gaps.length >= GAP_LIST_LIMIT && (
                        <p className="text-[12px] text-muted">Showing the first {GAP_LIST_LIMIT}. Answer or dismiss some to see the rest.</p>
                    )}
                    {gaps.map((gap) => (
                        <div key={gap.id} className={exitClass(deletes.leaving.has(gap.id))}>
                            <div className={exitInner(deletes.leaving.has(gap.id))}>
                                <GapCard
                                    windowDays={windowDays}
                                    gap={gap} busy={busyId === gap.id} agentId={activeAgentId} learning={learning}
                                    onResolve={resolve} onDismiss={dismiss} onRecheck={recheck} onDraft={draft}
                                    onDelete={deletes.ask}
                                />
                            </div>
                        </div>
                    ))}
                </div>
            )}
            {deletes.dialog}
        </div>
    );
}

function Filters({ status, mode, onStatus, onMode }: {
    status: string; mode: ModeFilter; onStatus: (s: string) => void; onMode: (m: ModeFilter) => void;
}) {
    return (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <div className="flex flex-wrap gap-1.5">
                {STATUS_FILTERS.map((key) => (
                    <Chip key={key} active={status === key} onClick={() => onStatus(key)} className="capitalize">{key}</Chip>
                ))}
            </div>
            <div className="h-4 w-px bg-ghost hidden sm:block" />
            <div className="flex flex-wrap gap-1.5">
                {MODE_FILTERS.map(({ key, label }) => (
                    <Chip key={key} active={mode === key} onClick={() => onMode(key)}>{label}</Chip>
                ))}
            </div>
        </div>
    );
}

function NoGaps({ status }: { status: string }) {
    const open = status === 'open';
    return (
        <EmptyState
            icon={<Inbox size={24} />}
            title={open ? 'No open gaps' : 'Nothing here'}
            description={open
                ? 'Every question the agent has failed on has been dealt with. New ones show up here as they happen.'
                : 'No gaps match this filter.'}
        />
    );
}
