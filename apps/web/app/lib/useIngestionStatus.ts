'use client';

// Polling never gives up on a slow crawl, so nobody has to reload to see it finish.

import { useCallback, useEffect, useRef, useState } from 'react';

import {
    ApiError,
    TERMINAL_SOURCE_STATUSES,
    errorMessage,
    type ApiClient,
    type CrawlStats,
    type SourceStatus,
    type SourceStatusResponse,
} from './api';
import { invalidateAfterWrite } from './api/cache';
import { LIVE_INTERVAL_MS } from './useLiveRefresh';

const FIRST_INTERVAL_MS = 1_000;
const MAX_INTERVAL_MS = 5_000;
const FAST_ATTEMPTS = 60;

const STATUS_LABELS: Record<SourceStatus, string> = {
    UPLOADED: 'Queued',
    VALIDATING: 'Checking the file',
    EXTRACTING: 'Reading the document',
    EXTRACTED: 'Read',
    CHUNKING: 'Splitting it into sections',
    EMBEDDING: 'Indexing for search',
    INDEXING: 'Saving',
    READY: 'Ready',
    FAILED: 'Failed',
};

export function statusLabel(status: SourceStatus): string {
    return STATUS_LABELS[status] ?? status;
}

export interface IngestionProgress {
    status: SourceStatus | null;
    chunkCount: number | null;
    failureReason: string | null;
    working: boolean;
    pollError: string | null;
    slow: boolean;
    stalled: boolean;
    workerAlive: boolean | null;
    crawl: CrawlStats | null;
}

const IDLE: IngestionProgress = {
    status: null,
    chunkCount: null,
    failureReason: null,
    working: false,
    pollError: null,
    slow: false,
    stalled: false,
    workerAlive: null,
    crawl: null,
};

export function useIngestionStatus(api: ApiClient) {
    const [sourceId, setSourceId] = useState<string | null>(null);
    const [progress, setProgress] = useState<IngestionProgress>(IDLE);

    const attemptsRef = useRef(0);

    const track = useCallback((id: string, initial?: SourceStatus) => {
        attemptsRef.current = 0;
        setProgress({ ...IDLE, status: initial ?? null, working: true });
        setSourceId(id);
    }, []);

    useEffect(() => {
        if (!sourceId) return;

        let cancelled = false;
        let timer: ReturnType<typeof setTimeout> | undefined;
        // Announce a finish only if this watch saw the source still working.
        let sawWorking = false;

        const next = () => {
            const slow = attemptsRef.current >= FAST_ATTEMPTS;
            const delay = slow ? LIVE_INTERVAL_MS : Math.min(FIRST_INTERVAL_MS * attemptsRef.current, MAX_INTERVAL_MS);
            timer = setTimeout(poll, delay);
            return slow;
        };

        const poll = async () => {
            if (cancelled) return;
            attemptsRef.current += 1;

            let snapshot: SourceStatusResponse;
            try {
                snapshot = await api.getSourceStatus(sourceId);
            } catch (err) {
                if (cancelled) return;
                if (err instanceof ApiError && err.status === 404) {
                    setProgress(previous => ({ ...previous, working: false, pollError: errorMessage(err) }));
                    return;
                }
                // Scheduled outside the updater: React may run an updater twice, which would start two poll chains.
                const slow = next();
                setProgress(previous => ({ ...previous, pollError: errorMessage(err), slow }));
                return;
            }

            if (cancelled) return;

            const done = TERMINAL_SOURCE_STATUSES.includes(snapshot.status);
            const slow = done ? false : next();
            setProgress({
                status: snapshot.status,
                chunkCount: snapshot.chunk_count,
                failureReason: snapshot.failure_reason,
                working: !done,
                pollError: null,
                slow,
                stalled: Boolean(snapshot.stalled),
                workerAlive: snapshot.worker_alive ?? null,
                crawl: snapshot.crawl ?? null,
            });

            if (!done) { sawWorking = true; return; }
            // Settling changes the documents list, Q&A sources and gaps.
            if (sawWorking) invalidateAfterWrite('/api/v1/documents');
        };

        void poll();

        return () => {
            cancelled = true;
            if (timer) clearTimeout(timer);
        };
    }, [api, sourceId]);

    return { progress, track };
}
