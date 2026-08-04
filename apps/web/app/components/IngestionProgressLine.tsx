'use client';

import { AlertCircle, CheckCircle2, Loader2, XCircle } from './glyphs';
import { useEffect, useRef } from 'react';

import type { CrawlStats } from '../lib/api';
import { statusLabel, useIngestionStatus } from '../lib/useIngestionStatus';
import { useApi } from '../lib/useApi';

interface Props {
    sourceId: string;
    onDone?: (ready: boolean) => void;
}

export function IngestionProgressLine({ sourceId, onDone }: Props) {
    const api = useApi();
    const { progress, track } = useIngestionStatus(api);

    useEffect(() => {
        track(sourceId);
    }, [sourceId, track]);

    const settled = progress.status === 'READY' || progress.status === 'FAILED';

    // onDone is read through a ref: callers pass inline arrows, and a dependency would loop.
    const onDoneRef = useRef(onDone);
    onDoneRef.current = onDone;
    const announced = useRef<string | null>(null);

    useEffect(() => {
        if (!settled || announced.current === sourceId) return;
        announced.current = sourceId;
        onDoneRef.current?.(progress.status === 'READY');
    }, [settled, progress.status, sourceId]);

    if (progress.pollError) {
        return (
            <Line tone="warn" icon={<AlertCircle className="w-3.5 h-3.5" />}>
                Could not check indexing progress: {progress.pollError}.
                {progress.working ? ' Checking again shortly.' : ''}
            </Line>
        );
    }

    if (progress.stalled) {
        // Stalled means no worker is running the row, not that it is slow.
        return (
            <Line tone="error" icon={<XCircle className="w-3.5 h-3.5" />}>
                {progress.workerAlive === false
                    ? 'Nothing is processing this document because of a problem on our side. It will restart on its own once that is fixed, or retry indexing to run it now.'
                    : 'Nothing has processed this document for a while — the run that owned it has stopped. Retry indexing.'}
            </Line>
        );
    }

    if (progress.status === 'FAILED') {
        return (
            <Line tone="error" icon={<XCircle className="w-3.5 h-3.5" />}>
                {progress.failureReason ?? 'Indexing failed.'}
            </Line>
        );
    }

    if (progress.status === 'READY') {
        return (
            <Line tone="ok" icon={<CheckCircle2 className="w-3.5 h-3.5" />}>
                Searchable now
                {progress.crawl ? ` — ${crawlSummary(progress.crawl)}` : ''}
                {progress.chunkCount
                    ? ` — ${progress.chunkCount} ${progress.chunkCount === 1 ? 'section' : 'sections'} indexed`
                    : ''}.
            </Line>
        );
    }

    return (
        <Line tone="muted" icon={<Loader2 className="w-3.5 h-3.5 animate-spin" />}>
            {progress.status ? statusLabel(progress.status) : 'Queued'}…
            {progress.status === 'EXTRACTING' && progress.crawl
                ? ` ${progress.crawl.pages_fetched} of ${progress.crawl.pages_found} pages fetched, ${progress.crawl.pages_indexed} with text`
                : ''}
            {progress.slow ? ' Still going after several minutes; it has not failed, and this line updates on its own.' : ''}
        </Line>
    );
}

export function crawlSummary(crawl: CrawlStats): string {
    const parts = [`${crawl.pages_indexed} ${crawl.pages_indexed === 1 ? 'page' : 'pages'} indexed`];
    const notes: string[] = [];
    if (crawl.stopped === 'max_pages') notes.push(`stopped at the ${crawl.max_pages}-page limit`);
    if (crawl.pages_failed > 0) notes.push(`${crawl.pages_failed} could not be fetched`);
    if (crawl.pages_empty > 0) notes.push(`${crawl.pages_empty} had no text`);
    if (notes.length) parts.push(`(${notes.join('; ')})`);
    return parts.join(' ');
}

function Line({
    tone,
    icon,
    children,
}: {
    tone: 'ok' | 'error' | 'warn' | 'muted';
    icon: React.ReactNode;
    children: React.ReactNode;
}) {
    const tones = {
        ok: 'bg-emerald-50 text-emerald-700 border-emerald-200',
        error: 'bg-red-50 text-red-700 border-red-200',
        warn: 'bg-amber-50 text-amber-700 border-amber-200',
        muted: 'bg-slate-50 text-slate-600 border-slate-200',
    } as const;

    return (
        <div className={`mt-2 px-3 py-2 rounded-xl text-xs border flex items-start gap-2 ${tones[tone]}`}>
            <span className="mt-[1px] shrink-0">{icon}</span>
            <span>{children}</span>
        </div>
    );
}
