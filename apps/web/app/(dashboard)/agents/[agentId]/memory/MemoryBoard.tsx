'use client';

// Background re-reads are skipped while an entry is mid-change.

import { useCallback, useEffect, useState } from 'react';
import { Card } from '@repo/ui/card';
import { Chip } from '@repo/ui/chip';
import { Loading, Spinner } from '@repo/ui/spinner';
import { errorMessage, type AgentMemoryList, type ApiClient } from '../../../../lib/api';
import {
    SECTIONS,
    STATUS_ORDER,
    STATUSES,
    statusCount,
    visibleEntries,
    type SectionFilter,
    type Status,
} from '../../../../features/memory/entries';
import { BudgetMeter } from './BudgetMeter';
import { MemoryCard } from './MemoryCard';
import { MemoryTools } from './MemoryTools';
import { ErrorNote } from './shared';
import { useQuietReread } from '../../../../lib/useLiveRefresh';

interface MemoryBoardProps { api: ApiClient; agentId: string; agentName: string; onNotesChanged: () => void; onOpenNotes: () => void }

export function MemoryBoard({ api, agentId, agentName, onNotesChanged, onOpenNotes }: MemoryBoardProps) {
    const [data, setData] = useState<AgentMemoryList | null>(null);
    const [status, setStatus] = useState<Status>('proposed');
    const [section, setSection] = useState<SectionFilter>('all');
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [busyId, setBusyId] = useState<string | null>(null);
    const [refreshing, setRefreshing] = useState(false);
    const [moved, setMoved] = useState<string | null>(null);

    const load = useCallback(async (quiet = false) => {
        if (!quiet) setLoading(true);
        setRefreshing(quiet);
        setError(null);
        try { setData(await api.listAgentMemories(agentId)); }
        catch (err) { setError(errorMessage(err)); }
        finally { setLoading(false); setRefreshing(false); }
    }, [api, agentId]);

    useEffect(() => { void load(); }, [load]);
    useQuietReread(agentId, (id) => api.listAgentMemories(id, {}, { fresh: true }), setData, () => busyId === null, { poll: true });

    const mutate = useCallback(async (id: string, action: () => Promise<unknown>) => {
        setBusyId(id);
        setError(null);
        try { await action(); await load(true); }
        finally { setBusyId(null); }
    }, [load]);

    const run = useCallback((id: string, action: () => Promise<unknown>) =>
        mutate(id, action).catch((err: unknown) => setError(errorMessage(err))), [mutate]);

    if (loading) return <Loading />;
    if (!data) return <ErrorNote message={error ?? 'Memory could not be loaded.'} onRetry={() => void load()} />;

    const rows = visibleEntries(data.memories, status, section);

    return (
        <div className="space-y-5">
            <BudgetMeter used={data.budget.used_tokens} max={data.budget.max_tokens} />
            <MemoryTools
                api={api} agentId={agentId} agentName={agentName}
                onChanged={() => load(true)}
                onFocusReview={() => setStatus('proposed')}
                onOpenNotes={onOpenNotes}
            />
            {moved && <MovedNote title={moved} onOpenNotes={onOpenNotes} />}
            {refreshing && (
                <p className="flex items-center gap-2 text-[12px] text-muted">
                    <Spinner size={13} className="text-muted" />Updating the list…
                </p>
            )}
            {error && <ErrorNote message={error} />}
            <StatusChips entries={data.memories} status={status} onSelect={setStatus} />
            <SectionChips section={section} onSelect={setSection} />
            {rows.length === 0 ? (
                <Card className="text-[13px] text-muted">
                    {section === 'all' ? STATUSES[status].empty : 'No entries in this section.'}
                </Card>
            ) : (
                <ul className="space-y-3">
                    {rows.map((entry) => (
                        <MemoryCard
                            key={entry.id} api={api} agentId={agentId} entry={entry}
                            busy={busyId === entry.id}
                            onActivate={() => run(entry.id, () => api.activateAgentMemory(agentId, entry.id))}
                            onArchive={() => run(entry.id, () => api.archiveAgentMemory(agentId, entry.id))}
                            onMoveToNotes={() => run(entry.id, async () => {
                                setMoved((await api.moveMemoryToNotes(agentId, entry.id)).moved.title);
                                onNotesChanged();
                            })}
                            onDelete={() => mutate(entry.id, () => api.deleteAgentMemory(agentId, entry.id))}
                            onSave={(details, reason) => run(entry.id, () => api.updateAgentMemory(agentId, entry.id, details, reason))}
                        />
                    ))}
                </ul>
            )}
        </div>
    );
}

function MovedNote({ title, onOpenNotes }: { title: string; onOpenNotes: () => void }) {
    return (
        <p className="text-[13px] text-foreground" aria-live="polite">
            Moved &ldquo;{title}&rdquo; to Notes. It is archived here and no longer in every prompt.{' '}
            <button type="button" onClick={onOpenNotes} className="underline underline-offset-2">Open Notes</button>
        </p>
    );
}

function StatusChips({ entries, status, onSelect }: {
    entries: AgentMemoryList['memories'];
    status: Status;
    onSelect: (status: Status) => void;
}) {
    return (
        <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
                {STATUS_ORDER.map((key) => (
                    <Chip key={key} active={status === key} onClick={() => onSelect(key)}>
                        {STATUSES[key].label}{' '}
                        <span className="text-muted">{statusCount(entries, key)}</span>
                    </Chip>
                ))}
            </div>
            <p className="text-[13px] text-muted max-w-3xl">{STATUSES[status].note}</p>
        </div>
    );
}

function SectionChips({ section, onSelect }: { section: SectionFilter; onSelect: (s: SectionFilter) => void }) {
    const keys = ['all', ...Object.keys(SECTIONS)] as SectionFilter[];
    return (
        <div className="flex flex-wrap gap-2">
            {keys.map((key) => (
                <Chip key={key} active={section === key} onClick={() => onSelect(key)} title={key === 'all' ? undefined : SECTIONS[key].blurb}>
                    {key === 'all' ? 'All sections' : SECTIONS[key].label}
                </Chip>
            ))}
        </div>
    );
}
