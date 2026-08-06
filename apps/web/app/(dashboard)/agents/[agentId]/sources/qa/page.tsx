'use client';

import { Card } from '@repo/ui/card';
import { use, useCallback, useEffect, useRef, useState } from 'react';
import { Loader2 } from '../../../../../components/glyphs';

import { agentPath } from '../../../../../components/layout/agentRoute';
import {
    errorMessage,
    type ApiClient, type DocumentSummary,
    type QAPair, type QAPairList, type QAStatus,
} from '../../../../../lib/api';
import { PairCard } from './PairCard';
import {
    GeneratePanel, GroundingNote, QueueTabs, SourceFilter,
    useGenerationWatch,
} from './panels';
import {
    ErrorNote, type Notice, NoticeNote, STATUSES, Spinner, editNotice,
} from './shared';
import { useApi } from '../../../../../lib/useApi';
import { useLiveRefresh } from '../../../../../lib/useLiveRefresh';
import { createLatestGuard } from '../../../../../features/testing/latest';

export default function QAPage({ params }: { params: Promise<{ agentId: string }> }) {
    // The agent comes from the URL; the agent shell layout has already checked this account owns it.
    const { agentId } = use(params);
    const api = useApi();
    const textHref = agentPath(agentId, 'sources', 'text');

    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
            <GroundingNote textHref={textHref} />
            <ReviewQueue key={agentId} api={api} agentId={agentId} textHref={textHref} />
        </div>
    );
}

function useQAList(api: ApiClient, agentId: string, sourceFilter: string) {
    const [data, setData] = useState<QAPairList | null>(null);
    const [docs, setDocs] = useState<DocumentSummary[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    // Only the newest read may land, so a slow read for an old filter cannot show the wrong pairs.
    const guard = useRef(createLatestGuard()).current;
    const load = useCallback(async (quiet = false, background = false) => {
        const current = guard.begin();
        if (!quiet) setLoading(true);
        try {
            const [list, documents] = await Promise.all([
                api.listQAPairs(agentId, sourceFilter ? { sourceId: sourceFilter } : {}, { fresh: quiet }),
                api.listDocuments(agentId, { fresh: quiet }),
            ]);
            if (!current()) return;
            setData(list);
            setDocs(documents);
            setError(null);
        } catch (err) { if (current() && !background) setError(errorMessage(err)); }
        finally { if (current()) setLoading(false); }
    }, [api, agentId, sourceFilter, guard]);

    useEffect(() => { void load(); }, [load]);

    return { data, docs, loading, error, setError, load };
}

function ReviewQueue({ api, agentId, textHref }: { api: ApiClient; agentId: string; textHref: string }) {
    const [status, setStatus] = useState<QAStatus>('draft');
    const [sourceFilter, setSourceFilter] = useState('');
    const { data, docs, loading, error, setError, load } = useQAList(api, agentId, sourceFilter);
    const [notice, setNotice] = useState<Notice | null>(null);
    const [busyId, setBusyId] = useState<string | null>(null);

    const quietReload = useCallback(() => load(true), [load]);
    const { watching, watch } = useGenerationWatch(quietReload);

    // Never while a pair is mid-decision: the re-read would race the reload that follows the decision.
    const busy = useRef(false);
    useLiveRefresh(() => { if (!busy.current) void load(true, true); }, { poll: true });

    const mutate = useCallback(async (id: string, action: () => Promise<Notice | null>) => {
        setBusyId(id);
        busy.current = true;
        setError(null);
        setNotice(null);
        try {
            const result = await action();
            await load(true);
            if (result) setNotice(result);
        } finally { setBusyId(null); busy.current = false; }
    }, [load, setError]);

    const run = useCallback((id: string, action: () => Promise<Notice | null>) =>
        mutate(id, action).catch((err: unknown) => setError(errorMessage(err))), [mutate, setError]);

    if (loading) return <Spinner />;
    if (!data) return <ErrorNote message={error ?? 'The review queue could not be loaded.'} onRetry={() => void load()} />;

    const rows = data.pairs.filter((pair) => pair.status === status);

    return (
        <div className="space-y-5">
            <GeneratePanel
                api={api}
                docs={docs}
                cap={data.cap_per_source}
                textHref={textHref}
                onQueued={(message) => { setNotice({ tone: 'good', text: message, tab: 'draft' }); watch(); void load(true); }}
            />
            {watching && (
                <p className="flex items-center gap-2 text-xs text-muted"><Loader2 size={13} className="animate-spin" />Watching for new pairs. They arrive in Needs review within a minute or two.</p>
            )}
            {notice && <NoticeNote notice={notice} onGo={(tab) => { setStatus(tab); setNotice(null); }} onDismiss={() => setNotice(null)} />}
            {error && <ErrorNote message={error} />}
            <QueueTabs counts={data.counts} status={status} onSelect={setStatus} />
            <SourceFilter docs={docs} value={sourceFilter} onChange={setSourceFilter} />
            {rows.length === 0 ? (
                <Card className="text-[13px] text-muted">{sourceFilter ? 'No pairs from that document in this tab.' : STATUSES[status].empty}</Card>
            ) : (
                <PairList api={api} rows={rows} docs={docs} busyId={busyId} run={run} mutate={mutate} />
            )}
        </div>
    );
}

interface PairListProps {
    api: ApiClient;
    rows: QAPair[];
    docs: DocumentSummary[];
    busyId: string | null;
    run: (id: string, action: () => Promise<Notice | null>) => Promise<void>;
    mutate: (id: string, action: () => Promise<Notice | null>) => Promise<void>;
}

function PairList({ api, rows, docs, busyId, run, mutate }: PairListProps) {
    return (
        <ul className="space-y-3">
            {rows.map((pair) => (
                <PairCard
                    key={pair.id}
                    pair={pair}
                    documentTitle={docs.find((d) => d.id === pair.source_id)?.title ?? null}
                    busy={busyId === pair.id}
                    onApprove={() => run(pair.id, async () => {
                        await api.approveQAPair(pair.id);
                        return {
                            tone: 'good',
                            text: 'Approved by you. The agent can use this pair in answers now.',
                            tab: 'approved',
                        };
                    })}
                    onReject={(note) => run(pair.id, async () => {
                        await api.rejectQAPair(pair.id, note);
                        return { tone: 'warn', text: 'Rejected. It is kept so the same question is not proposed again.', tab: 'rejected' };
                    })}
                    onSave={(changes) => run(pair.id, async () => {
                        const updated = await api.updateQAPair(pair.id, changes);
                        return { tone: 'warn', text: editNotice(pair.status, updated.status, updated.origin === 'team'), tab: updated.status };
                    })}
                    onDelete={() => mutate(pair.id, async () => {
                        await api.deleteQAPair(pair.id);
                        return { tone: 'warn', text: 'Deleted. The pair and its text are gone; only a server log records that it existed.' };
                    })}
                />
            ))}
        </ul>
    );
}
