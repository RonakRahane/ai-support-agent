'use client';

import { Card } from '@repo/ui/card';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { useCallback, useEffect, useRef, useState } from 'react';
import { FileText, Search } from '../../../../components/glyphs';

import { DocumentRow, NoDocuments } from '../../../../components/documents/DocumentRow';
import { DeleteDocumentDialog } from '../../../../components/documents/DeleteDocumentDialog';
import { UploadPanel } from '../../../../components/documents/UploadPanel';
import { inFlightIds } from '../../../../features/knowledge/inFlight';
import { errorMessage, type DocumentSummary } from '../../../../lib/api';
import { useApi } from '../../../../lib/useApi';
import { useLiveRefresh } from '../../../../lib/useLiveRefresh';
import { indexingCostNote } from '../../../../features/knowledge/prices';
import { useKnowledgePrices } from '../../../../features/knowledge/useKnowledgePrices';

export default function FilesClient({ agentId, initial = null }: {
    agentId: string; initial?: DocumentSummary[] | null;
}) {
    const api = useApi();

    const [documents, setDocuments] = useState<DocumentSummary[]>(initial ?? []);
    const [query, setQuery] = useState('');
    const prices = useKnowledgePrices();
    const [indexing, setIndexing] = useState<string[]>([]);
    const [busy, setBusy] = useState<string[]>([]);
    const [uploading, setUploading] = useState(false);
    const [pendingDelete, setPendingDelete] = useState<DocumentSummary | null>(null);
    const [notice, setNotice] = useState<string | null>(null);
    const [listError, setListError] = useState<string | null>(null);
    const [listed, setListed] = useState(initial !== null);

    // A background re-read that fails keeps the drawn list and says nothing.
    const reload = useCallback(async (fresh = false) => {
        try {
            const listedNow = await api.listDocuments(agentId, { fresh });
            setDocuments(listedNow);
            setListError(null);
            setListed(true);
            setIndexing((previous) => {
                const discovered = inFlightIds(listedNow, previous);
                return discovered.length > 0 ? [...previous, ...discovered] : previous;
            });
        } catch (err) {
            if (!fresh) setListError(errorMessage(err));
        }
    }, [api, agentId]);

    // The server already loaded the first list; refetching would flash the skeleton over the rows.
    const seeded = useRef(initial !== null);
    useEffect(() => {
        if (seeded.current) { seeded.current = false; return; }
        void reload();
    }, [reload]);
    useLiveRefresh(() => { void reload(true); }, { watch: ['/api/v1/documents'], poll: true });

    useEffect(() => {
        if (initial === null) return;
        setIndexing((previous) => {
            const discovered = inFlightIds(initial, previous);
            return discovered.length > 0 ? [...previous, ...discovered] : previous;
        });
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    const upload = useCallback(async (files: FileList | null) => {
        if (!files || files.length === 0) return;
        setUploading(true);
        setNotice(null);

        for (const file of Array.from(files)) {
            try {
                // Pass the agent explicitly, or the server uses the caller's oldest agent and the file lands in the wrong one.
                const accepted = await api.uploadDocument(file, agentId);
                setNotice(`${accepted.title}: indexing…`);
                setIndexing((previous) => [...previous, accepted.source_id]);
            } catch (err) {
                setNotice(`✗ ${file.name}: ${errorMessage(err)}`);
            }
        }

        setUploading(false);
        void reload();
    }, [api, agentId, reload]);

    const retry = useCallback(async (id: string) => {
        setBusy((previous) => [...previous, id]);
        try {
            const accepted = await api.reindexDocument(id);
            setNotice(accepted.message);
            setIndexing((previous) => [...previous, id]);
        } catch (err) {
            setNotice(`✗ ${errorMessage(err)}`);
        } finally {
            setBusy((previous) => previous.filter((other) => other !== id));
            void reload();
        }
    }, [api, reload]);

    // No catch: DeleteDocumentDialog shows the refusal, and the busy row blocks a second request.
    const remove = useCallback(async (id: string) => {
        setBusy((previous) => [...previous, id]);
        try {
            await api.deleteDocument(id);
        } finally {
            setBusy((previous) => previous.filter((other) => other !== id));
            void reload();
        }
    }, [api, reload]);

    const settled = useCallback((id: string) => {
        setIndexing((previous) => previous.filter((other) => other !== id));
        void reload();
    }, [reload]);

    const shown = documents.filter((d) => d.title.toLowerCase().includes(query.toLowerCase()));
    const failed = documents.filter((d) => d.status === 'FAILED').length;

    return (
        <div className="flex flex-col">
            <div className="flex-1 w-full max-w-[1400px] mx-auto px-4 md:px-8 pb-12 pt-6 flex flex-col gap-4 sm:gap-6 animate-fade-in">
                <div>
                    <h2 className="text-[14px] font-medium tracking-tight text-foreground">Files</h2>
                    <p className="text-xs sm:text-sm text-muted mt-1">
                        Upload PDFs, Markdown or text files for the agent to answer from.{prices && <> {indexingCostNote(prices)}</>}
                    </p>
                </div>

                <div className="flex flex-col md:flex-row md:items-start gap-4 sm:gap-6 md:gap-8">
                <div className="flex-1 min-w-0 flex flex-col gap-4 sm:gap-6">
                    <UploadPanel
                        uploading={uploading}
                        notice={notice}
                        indexing={indexing}
                        onFiles={upload}
                        onSettled={settled}
                    />

                    <Card as="section" padding="lg">
                        <div className="flex items-center justify-between mb-6">
                            <h2 className="text-sm font-medium tracking-tight text-foreground">Uploaded documents</h2>
                            <div className="flex items-center gap-2 px-3 py-1.5 border border-ghost rounded-xl bg-surface-hover text-muted transition-colors focus-within:border-subtle focus-within:bg-card">
                                <Search size={14} />
                                <input
                                    type="text"
                                    aria-label="Search uploaded documents"
                                    placeholder="Search..."
                                    value={query}
                                    onChange={(e) => setQuery(e.target.value)}
                                    className="border-none outline-none bg-transparent text-xs w-32 text-foreground placeholder:text-muted"
                                />
                            </div>
                        </div>

                        {failed > 0 && (
                            <p className="mb-4 text-xs text-muted">
                                {failed} {failed === 1 ? 'document' : 'documents'} did not index.
                                Open {failed === 1 ? 'it' : 'them'} to see which pages could not be
                                read. You can retry without uploading again.
                            </p>
                        )}

                        {listError && (
                            <ErrorState
                                className="mb-4"
                                message={`${listed ? 'The list could not be refreshed' : 'Your documents could not be loaded'}: ${listError}`}
                                detail={listed
                                    ? 'What is shown is what it said the last time it loaded.'
                                    : 'This is not an empty knowledge base — the list did not come back from the server.'}
                                onRetry={() => void reload()}
                            />
                        )}
                        {!listed ? (listError ? null : <Loading label="Loading your documents" />) : shown.length === 0 ? <NoDocuments /> : (
                            <div className="border border-ghost rounded-xl overflow-hidden divide-y divide-ghost">
                                {shown.map((doc) => (
                                    <DocumentRow
                                        key={doc.id}
                                        api={api}
                                        doc={doc}
                                        busy={busy.includes(doc.id)}
                                        onRetry={() => void retry(doc.id)}
                                        onDelete={() => setPendingDelete(doc)}
                                    />
                                ))}
                            </div>
                        )}
                    </Card>
                </div>

                <div className="w-full md:w-64 shrink-0 max-md:order-first">
                    <Card className="md:sticky md:top-24 space-y-3">
                        <h3 className="text-sm font-medium tracking-tight text-foreground">Sources</h3>
                        <div className="flex items-center gap-2.5 text-xs text-foreground">
                            <div className="w-6 h-6 rounded bg-surface-hover flex items-center justify-center">
                                <FileText size={12} className="text-muted" />
                            </div>
                            <span className="font-medium">{listed ? documents.length : '—'} {listed && documents.length === 1 ? 'document' : 'documents'}</span>
                        </div>
                        <div className="flex justify-between text-xs text-muted">
                            <span>Searchable sections</span>
                            <span className="font-medium text-foreground">
                                {listed ? documents.reduce((sum, d) => sum + d.chunk_count, 0) : '—'}
                            </span>
                        </div>
                        {failed > 0 && (
                            <div className="flex justify-between text-xs text-muted">
                                <span>Failed</span>
                                <span className="font-medium text-danger">{failed}</span>
                            </div>
                        )}
                    </Card>
                </div>
                </div>
            </div>

            <DeleteDocumentDialog
                doc={pendingDelete}
                onClose={() => setPendingDelete(null)}
                onDelete={remove}
            />
        </div>
    );
}
