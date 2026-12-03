import { invalidate } from './cache';
import { request, requestForm, type TokenGetter } from './http';

export interface DocumentSummary {
    id: string;
    title: string;
    source_type: string;
    chunk_count: number;
    size_bytes?: number;
    created_at: string;
    status: SourceStatus;
    failure_reason: string | null;
    page_count: number | null;
    can_retry: boolean;
    stalled?: boolean;
    unreadable_page_count: number;
    original_uri?: string | null;
    crawl_scope?: CrawlScope;
    crawl?: CrawlStats | null;
}

export type CrawlScope = 'page' | 'site';

export interface CrawlStats {
    scope: 'site';
    start_url: string;
    max_pages: number;
    pages_found: number;
    pages_fetched: number;
    pages_indexed: number;
    pages_empty: number;
    pages_failed: number;
    from_sitemap: number;
    stopped: 'exhausted' | 'max_pages';
    failures: { url: string; reason: string | null }[];
}

export interface ReindexAccepted {
    source_id: string;
    status: SourceStatus;
    title: string;
    message: string;
}

export type SourceStatus =
    | 'UPLOADED'
    | 'VALIDATING'
    | 'EXTRACTING'
    | 'EXTRACTED'
    | 'CHUNKING'
    | 'EMBEDDING'
    | 'INDEXING'
    | 'READY'
    | 'FAILED';

export const TERMINAL_SOURCE_STATUSES: SourceStatus[] = ['READY', 'FAILED'];

export interface IngestionAccepted {
    source_id: string;
    status: SourceStatus;
    title: string;
    message: string;
}

export interface PageReport {
    total_pages: number;
    read_pages: number[];
    ocr_pages: number[];
    blank_pages: number[];
    unreadable_pages: number[];
    pages_with_tables: number[];
    table_count: number;
    counts: Record<string, number>;
    labels: Record<string, string>;
    summary: string | null;
}

export interface SourceStatusResponse {
    source_id: string;
    status: SourceStatus;
    chunk_count: number | null;
    page_count: number | null;
    failure_reason: string | null;
    title: string;
    source_type: string;
    created_at: string | null;
    indexed_at: string | null;
    embedded_chunks?: number;
    // No progress past the stranded threshold: the run that owned this source is dead.
    stalled?: boolean;
    worker_alive?: boolean | null;
    can_retry?: boolean;
    pages?: PageReport | null;
    crawl_scope?: CrawlScope;
    crawl?: CrawlStats | null;
}

const DOCUMENTS_LIST = '/api/v1/documents';

export function createDocumentsApi(getToken: TokenGetter) {
    return {
        getSourceStatus: async (sourceId: string) => {
            const snapshot = await request<SourceStatusResponse>(
                getToken, `/api/v1/documents/${encodeURIComponent(sourceId)}/status`,
            );
            // A finished status drops the cached list, or the Files page keeps polling a done document.
            if (TERMINAL_SOURCE_STATUSES.includes(snapshot.status)) invalidate(DOCUMENTS_LIST);
            return snapshot;
        },

        listDocuments: (agentId?: string | null, options: { fresh?: boolean } = {}) => {
            const query = agentId ? `?agent_id=${encodeURIComponent(agentId)}` : '';
            return request<DocumentSummary[]>(getToken, `${DOCUMENTS_LIST}${query}`, options);
        },

        uploadDocument: (file: File, agentId?: string | null) => {
            const form = new FormData();
            form.append('file', file);
            if (agentId) form.append('agent_id', agentId);
            return requestForm<IngestionAccepted>(getToken, '/api/v1/documents/upload', form);
        },

        deleteDocument: (documentId: string) =>
            request<void>(getToken, `/api/v1/documents/${encodeURIComponent(documentId)}`, {
                method: 'DELETE',
            }),

        reindexDocument: (sourceId: string) =>
            request<ReindexAccepted>(
                getToken, `/api/v1/documents/${encodeURIComponent(sourceId)}/reindex`,
                { method: 'POST' },
            ),

        createUrlSource: (
            agentId: string | null,
            url: string,
            crawl: { scope: CrawlScope; maxPages?: number; maxDepth?: number } = { scope: 'page' },
        ) =>
            request<IngestionAccepted>(getToken, '/api/v1/documents/url', {
                method: 'POST',
                body: {
                    url,
                    agent_id: agentId,
                    crawl_scope: crawl.scope,
                    ...(crawl.scope === 'site' && crawl.maxPages ? { max_pages: crawl.maxPages } : {}),
                    ...(crawl.scope === 'site' && crawl.maxDepth ? { max_depth: crawl.maxDepth } : {}),
                },
            }),

        createTextSource: (agentId: string, title: string, text: string) => {
            const form = new FormData();
            form.append('agent_id', agentId);
            form.append('title', title);
            form.append('text', text);
            return requestForm<IngestionAccepted>(getToken, '/api/v1/documents/text', form);
        },
    };
}
