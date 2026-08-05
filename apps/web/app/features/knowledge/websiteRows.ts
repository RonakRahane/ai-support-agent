import { statusLabel } from '../../lib/useIngestionStatus';
import type { CrawlScope, CrawlStats, DocumentSummary, SourceStatus } from '../../lib/api';

export interface WebsiteRow {
    id: string;
    url: string;
    title: string;
    status: SourceStatus;
    stalled: boolean;
    chunkCount: number;
    failureReason: string | null;
    createdAt: string;
    scope: CrawlScope;
    crawl: CrawlStats | null;
}

export type RowTone = 'ok' | 'error' | 'muted';

export function websiteRows(documents: readonly DocumentSummary[]): WebsiteRow[] {
    return documents
        .filter((doc) => doc.source_type === 'url')
        .map((doc) => ({
            id: doc.id,
            url: doc.original_uri || doc.title,
            title: doc.title,
            status: doc.status,
            stalled: Boolean(doc.stalled),
            chunkCount: doc.chunk_count,
            failureReason: doc.failure_reason ?? null,
            createdAt: doc.created_at,
            scope: doc.crawl_scope === 'site' ? 'site' : 'page',
            crawl: doc.crawl ?? null,
        }));
}

export function rowState(row: WebsiteRow): { label: string; tone: RowTone } {
    if (row.stalled) return { label: 'Needs attention', tone: 'error' };
    if (row.status === 'FAILED') return { label: 'Failed', tone: 'error' };
    if (row.status === 'READY') return { label: 'Crawled', tone: 'ok' };
    return { label: statusLabel(row.status), tone: 'muted' };
}

export function rowDetail(row: WebsiteRow): string {
    if (row.status === 'FAILED') {
        return row.failureReason ?? 'This page could not be indexed.';
    }
    if (row.stalled) {
        return 'Nothing is processing this page any more. Retry it from the Files list, or add it again.';
    }
    if (row.status === 'READY') {
        const sections = `${row.chunkCount} ${row.chunkCount === 1 ? 'section' : 'sections'} indexed`;
        if (row.scope === 'site' && row.crawl) {
            const pages = `${row.crawl.pages_indexed} ${row.crawl.pages_indexed === 1 ? 'page' : 'pages'}`;
            const limit = row.crawl.stopped === 'max_pages' ? ` · stopped at the ${row.crawl.max_pages}-page limit` : '';
            return `Whole site · ${pages} · ${sections}${limit}`;
        }
        return sections;
    }
    if (row.scope === 'site' && row.status === 'EXTRACTING' && row.crawl) {
        return `Crawling… ${row.crawl.pages_fetched} of ${row.crawl.pages_found} pages fetched`;
    }
    return `${statusLabel(row.status)}…`;
}
