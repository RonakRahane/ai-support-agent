'use client';

import { useCallback, useState } from 'react';
import {
    ChevronDown, ChevronRight, FileText, Loader2, RotateCw, Trash2,
} from '../glyphs';
import { Badge } from '@repo/ui/badge';
import { IconButton } from '@repo/ui/icon-button';
import type { Tone } from '@repo/ui/tone';

import {
    errorMessage,
    type ApiClient, type DocumentSummary, type SourceStatus, type SourceStatusResponse,
} from '../../lib/api';
import { statusLabel } from '../../lib/useIngestionStatus';
import { FailureReason, NoPageRecord, PageDiagnostics } from './PageDiagnostics';
import { formatBytes } from '../../features/billing/plan';

function badgeTone(status: SourceStatus): Tone {
    if (status === 'FAILED') return 'danger';
    if (status === 'READY') return 'success';
    return 'neutral';
}

interface Props {
    api: ApiClient;
    doc: DocumentSummary;
    busy: boolean;
    onRetry: () => void;
    onDelete: () => void;
}

export function DocumentRow({ api, doc, busy, onRetry, onDelete }: Props) {
    const [open, setOpen] = useState(false);
    const [detail, setDetail] = useState<SourceStatusResponse | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const toggle = useCallback(() => {
        const next = !open;
        setOpen(next);
        if (!next || detail || loading) return;
        setLoading(true);
        setError(null);
        api.getSourceStatus(doc.id)
            .then(setDetail)
            .catch((err: unknown) => setError(errorMessage(err)))
            .finally(() => setLoading(false));
    }, [api, doc.id, open, detail, loading]);

    const failed = doc.status === 'FAILED';
    const holed = failed ? 0 : doc.unreadable_page_count;

    return (
        <div className="bg-surface">
            <div className="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-0 sm:px-5 sm:py-3.5 hover:bg-surface-hover transition-colors duration-200">
                <button
                    onClick={toggle}
                    aria-expanded={open}
                    className="flex items-center gap-3 sm:gap-4 min-w-0 flex-1 text-left"
                >
                    <span className="w-8 h-8 rounded-xl bg-base flex items-center justify-center border border-ghost shrink-0">
                        {open ? <ChevronDown size={14} className="text-muted" /> : <ChevronRight size={14} className="text-muted" />}
                    </span>
                    <span className="min-w-0 flex-1">
                        <span className="text-[13px] text-foreground font-medium tracking-tight truncate block">{doc.title}</span>
                        <span className="text-[11px] text-muted">
                            {doc.chunk_count} {doc.chunk_count === 1 ? 'section' : 'sections'} · {doc.source_type}
                            {doc.page_count ? ` • ${doc.page_count} ${doc.page_count === 1 ? 'page' : 'pages'}` : ''}
                            {doc.size_bytes ? ` • ${formatBytes(doc.size_bytes)}` : ''}
                        </span>
                    </span>
                </button>
                <Actions
                    doc={doc}
                    holed={holed}
                    failed={failed}
                    busy={busy}
                    onRetry={onRetry}
                    onDelete={onDelete}
                />
            </div>

            {failed && doc.failure_reason && !open && (
                <div className="px-4 sm:px-5 pb-3.5 -mt-1"><FailureReason reason={doc.failure_reason} /></div>
            )}

            {open && (
                <Expanded doc={doc} detail={detail} loading={loading} error={error} />
            )}
        </div>
    );
}

function Actions({ doc, holed, failed, busy, onRetry, onDelete }: {
    doc: DocumentSummary;
    holed: number;
    failed: boolean;
    busy: boolean;
    onRetry: () => void;
    onDelete: () => void;
}) {
    return (
        <div className="flex flex-wrap items-center gap-3 shrink-0 pl-11 sm:pl-0 sm:ml-4">
            {holed > 0 && (
                <Badge tone="warning">
                    {holed} {holed === 1 ? 'page' : 'pages'} missing
                </Badge>
            )}
            {doc.stalled
                ? <Badge tone="danger">Needs attention</Badge>
                : <Badge tone={badgeTone(doc.status)}>{statusLabel(doc.status)}</Badge>}
            {doc.can_retry && (
                <IconButton
                    onClick={onRetry}
                    disabled={busy}
                    label={failed
                        ? `Re-read ${doc.title} from the file we kept — you do not need to upload it again`
                        : `Re-read ${doc.title} from the original and rebuild its index`}
                    icon={<RotateCw size={14} className={busy ? 'animate-spin' : ''} />}
                />
            )}
            <IconButton
                onClick={onDelete}
                label={`Delete ${doc.title}`}
                tone="danger"
                icon={<Trash2 size={14} />}
            />
        </div>
    );
}

function Expanded({ doc, detail, loading, error }: {
    doc: DocumentSummary;
    detail: SourceStatusResponse | null;
    loading: boolean;
    error: string | null;
}) {
    return (
        <div className="px-4 sm:px-5 pb-5 pt-1 border-t border-ghost space-y-3 bg-base/40">
            {doc.status === 'FAILED' && doc.failure_reason && (
                <FailureReason reason={doc.failure_reason} />
            )}
            {loading && (
                <p className="flex items-center gap-2 text-[12px] text-muted">
                    <Loader2 size={13} className="animate-spin" />Reading the page-by-page record…
                </p>
            )}
            {error && (
                <p className="text-[12px] text-warning">
                    The page record could not be loaded: {error}. Try opening it again.
                </p>
            )}
            {detail?.pages
                ? <PageDiagnostics pages={detail.pages} />
                : detail && <NoPageRecord sourceType={doc.source_type} />}
            {detail && !doc.can_retry && doc.status !== 'READY' && (
                <p className="text-[12px] text-muted">
                    {doc.status === 'FAILED'
                        ? 'This document was added before we started keeping a copy of the original file, so there is nothing to re-read. Delete it and upload the file again.'
                        : doc.stalled
                            // A stalled row is retryable whenever a stored original exists, so here none does.
                            ? 'Nothing is processing this document any more, and it was added before we started keeping a copy of the original file, so there is nothing to retry from. Delete it and upload the file again.'
                            : 'Still processing. Retry becomes available once it finishes.'}
                </p>
            )}
        </div>
    );
}

export function NoDocuments() {
    return (
        <div className="text-center py-12 border border-dashed border-ghost rounded-xl bg-base">
            <FileText size={24} className="text-muted mx-auto mb-3" />
            <p className="text-sm font-medium text-foreground tracking-tight">No documents uploaded</p>
            <p className="text-xs text-muted mt-1">Upload a PDF or text file above to get started.</p>
        </div>
    );
}
