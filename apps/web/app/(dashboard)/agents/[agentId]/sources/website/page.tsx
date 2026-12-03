'use client';

import { Card } from '@repo/ui/card';
import { useState, useEffect, useCallback } from 'react';
import { AlertTriangle, Globe, Plus, RotateCw, Trash2, ExternalLink, Loader2 } from '../../../../../components/glyphs';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { useActiveAgentId } from '../../../../../components/layout/AgentContext';
import { IngestionProgressLine } from '../../../../../components/IngestionProgressLine';
import { errorMessage, type CrawlScope } from '../../../../../lib/api';
import { Chip } from '@repo/ui/chip';
import {
    rowDetail,
    rowState,
    websiteRows,
    type WebsiteRow,
} from '../../../../../features/knowledge/websiteRows';
import { crawlCostNote } from '../../../../../features/knowledge/prices';
import { useKnowledgePrices } from '../../../../../features/knowledge/useKnowledgePrices';
import { useApi } from '../../../../../lib/useApi';
import { useLiveRefresh } from '../../../../../lib/useLiveRefresh';

export default function WebsitePage() {
    const api = useApi();
    const activeAgentId = useActiveAgentId();
    const [url, setUrl] = useState('');
    const [scope, setScope] = useState<CrawlScope>('site');
    const [maxPages, setMaxPages] = useState(100);
    const [maxDepth, setMaxDepth] = useState(4);
    const prices = useKnowledgePrices();
    const [fetching, setFetching] = useState(false);
    const [status, setStatus] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
    const [indexingSourceId, setIndexingSourceId] = useState<string | null>(null);
    const [sources, setSources] = useState<WebsiteRow[]>([]);
    const [loadingSources, setLoadingSources] = useState(true);
    const [sourcesError, setSourcesError] = useState<string | null>(null);

    // A background re-read skips the cache and keeps the drawn rows if it fails.
    const loadSources = useCallback(async (background = false) => {
        try {
            if (!background) setSourcesError(null);
            const docs = await api.listDocuments(activeAgentId, { fresh: background });
            setSources(websiteRows(docs));
            setSourcesError(null);
        } catch (err) {
            if (background) return;
            setSources([]);
            setSourcesError(errorMessage(err));
        } finally {
            setLoadingSources(false);
        }
    }, [api, activeAgentId]);

    useEffect(() => {
        void loadSources();
    }, [loadSources]);
    useLiveRefresh(() => { void loadSources(true); }, { watch: ['/api/v1/documents'], poll: true });

    const onIndexed = useCallback(() => { void loadSources(true); }, [loadSources]);

    const handleFetch = async () => {
        if (!url.trim()) return;

        setFetching(true);
        setStatus(null);

        try {
            const data = await api.createUrlSource(activeAgentId, url.trim(), { scope, maxPages, maxDepth });
            setStatus({
                type: 'success',
                message: `Fetching "${data.title}". Indexing starts automatically.`,
            });
            setIndexingSourceId(data.source_id ?? null);
            setUrl('');
            loadSources();
        } catch (err) {
            setStatus({ type: 'error', message: errorMessage(err) });
        } finally {
            setFetching(false);
        }
    };

    const handleDelete = async (docId: string) => {
        try {
            await api.deleteDocument(docId);
            setSources((prev) => prev.filter((s) => s.id !== docId));
        } catch (err) {
            setStatus({ type: 'error', message: errorMessage(err) });
        }
    };

    return (
        <>
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-[900px] mx-auto flex flex-col gap-4 sm:gap-6">
                <div>
                    <h2 className="text-[14px] font-medium tracking-tight text-foreground">
                        Website Data
                    </h2>
                    <p className="text-[13px] text-muted mt-1 font-medium">Add a whole site or single pages. The agent reads them and answers from what they say.</p>
                </div>

                <Card padding="lg" className="max-w-3xl">
                    <h2 className="text-sm font-medium tracking-tight text-foreground mb-1">Add a website</h2>
                    <p className="text-[13px] text-muted mb-5 leading-relaxed">
                        Paste an address. The whole site follows its own links and sitemap from
                        there, staying on that domain and skipping carts, accounts and downloads;
                        one page indexes just the address.
                    </p>
                    <div className="mb-4 flex flex-wrap items-center gap-x-4 gap-y-2">
                        <div className="flex items-center gap-1" role="group" aria-label="What to crawl">
                            <Chip active={scope === 'site'} onClick={() => setScope('site')}>Whole site</Chip>
                            <Chip active={scope === 'page'} onClick={() => setScope('page')}>This page only</Chip>
                        </div>
                        {scope === 'site' && (
                            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                                <label className="flex items-center gap-2 text-[13px] text-muted">
                                    Up to
                                    <input
                                        type="number"
                                        min={1}
                                        max={5000}
                                        step={10}
                                        value={maxPages}
                                        onChange={(e) => setMaxPages(Math.max(1, Math.min(5000, Number(e.target.value) || 1)))}
                                        aria-label="Most pages to crawl"
                                        className="h-8 w-20 rounded-lg border bg-card px-2 text-[13px] tabular-nums text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                                    />
                                    pages
                                </label>
                                <label className="flex items-center gap-2 text-[13px] text-muted">
                                    Depth
                                    <input
                                        type="number"
                                        min={1}
                                        max={10}
                                        step={1}
                                        value={maxDepth}
                                        onChange={(e) => setMaxDepth(Math.max(1, Math.min(10, Number(e.target.value) || 1)))}
                                        aria-label="Maximum crawl depth"
                                        className="h-8 w-16 rounded-lg border bg-card px-2 text-[13px] tabular-nums text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                                    />
                                </label>
                                <span className="text-[13px] text-muted">— your plan sets the ceiling</span>
                            </div>
                        )}
                    </div>
                    {prices && (
                        <p className="-mt-2 mb-4 text-[12px] text-muted leading-relaxed">
                            {crawlCostNote(prices, scope === 'site' ? maxPages : 1)}
                        </p>
                    )}
                    <div className="flex flex-col gap-2 sm:flex-row sm:gap-3">
                        <div className="flex-1 flex items-center gap-2.5 px-3 border border-ghost rounded-xl bg-base focus-within:border-subtle focus-within:bg-surface-hover transition-all shadow-sm">
                            <Globe size={15} className="text-muted shrink-0" />
                            {/* Raw input on purpose: the border and background live on the wrapper it shares with the icon. */}
                            <input
                                type="url"
                                aria-label="Website URL to crawl"
                                placeholder="https://example.com/docs"
                                value={url}
                                onChange={(e) => setUrl(e.target.value)}
                                onKeyDown={(e) => e.key === 'Enter' && handleFetch()}
                                className="flex-1 border-none outline-none bg-transparent py-2 text-[13px] text-foreground placeholder:text-muted"
                            />
                        </div>
                        <button
                            onClick={handleFetch}
                            className="flex items-center justify-center gap-1.5 px-5 h-10 sm:h-auto bg-button text-button-text rounded-xl text-[13px] font-medium whitespace-nowrap hover:opacity-90 transition-colors disabled:opacity-40 disabled:cursor-not-allowed shadow-sm"
                            disabled={!url.trim() || fetching}
                        >
                            {fetching ? (
                                <>
                                    <Loader2 size={15} className="animate-spin" />
                                    Starting…
                                </>
                            ) : (
                                <>
                                    <Plus size={15} />
                                    {scope === 'site' ? 'Crawl the site' : 'Index this page'}
                                </>
                            )}
                        </button>
                    </div>

                    {status && (
                        <div className={`mt-4 px-3 py-2 rounded-xl text-xs ${status.type === 'success'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/30 dark:text-emerald-400 dark:border-emerald-800'
                            : 'bg-red-50 text-red-700 border border-red-200 dark:bg-red-950/30 dark:text-red-400 dark:border-red-800'
                            }`}>
                            {status.message}
                        </div>
                    )}

                    {indexingSourceId && (
                        <IngestionProgressLine
                            sourceId={indexingSourceId}
                            // The progress line stays after it settles, so a failure reason stays readable.
                            onDone={onIndexed}
                        />
                    )}
                </Card>

                <Card padding="lg" className="max-w-3xl">
                    <h2 className="text-sm font-medium tracking-tight text-foreground mb-4">Crawled websites</h2>
                    {loadingSources ? (
                        <Loading label="Loading website sources..." size={14} pad="py-8" className="text-xs" />
                    ) : sourcesError ? (
                        <div className="space-y-3 py-2">
                            <ErrorState
                                icon={<AlertTriangle size={15} />}
                                message={`The crawled websites could not be loaded: ${sourcesError}`}
                            />
                            <button
                                type="button"
                                onClick={() => { setLoadingSources(true); void loadSources(); }}
                                className="inline-flex items-center gap-1.5 rounded-xl border border-ghost bg-card px-3 py-1.5 text-[12px] font-medium text-foreground transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-subtle"
                            >
                                <RotateCw size={13} />Try again
                            </button>
                        </div>
                    ) : sources.length === 0 ? (
                        <EmptyState
                            icon={<Globe size={20} />}
                            title="No websites crawled yet"
                            description="Add an address above and the site, or the one page, is crawled and indexed."
                        />
                    ) : (
                        <div className="divide-y divide-ghost border-t border-ghost">
                            {sources.map((source) => (
                                <div key={source.id} className="group flex flex-col gap-2 py-4 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
                                    <div className="flex items-start gap-3 min-w-0 flex-1 sm:items-center">
                                        <div className="w-8 h-8 rounded-xl bg-base border border-ghost flex items-center justify-center shrink-0">
                                            <Globe size={14} className="text-muted" />
                                        </div>
                                        <div className="min-w-0 flex-1">
                                            <a
                                                href={source.url}
                                                target="_blank"
                                                rel="noreferrer"
                                                className="block text-[13px] text-foreground font-medium truncate hover:underline"
                                            >
                                                {source.title !== source.url ? source.title : source.url}
                                            </a>
                                            {source.title !== source.url && (
                                                <span className="block truncate text-[12px] text-muted">{source.url}</span>
                                            )}
                                            <span className={`text-[12px] ${rowState(source).tone === 'error' ? 'text-danger' : 'text-muted'}`}>
                                                {rowDetail(source)}
                                            </span>
                                        </div>
                                    </div>
                                    <div className="flex items-center gap-3 shrink-0 pl-11 sm:pl-0">
                                        <span className={`text-[11px] font-medium px-2 py-0.5 rounded-xl ${
                                            rowState(source).tone === 'ok'
                                                ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                                                : rowState(source).tone === 'error'
                                                    ? 'bg-danger/10 text-danger'
                                                    : 'bg-surface-hover text-muted'
                                        }`}>
                                            {rowState(source).label}
                                        </span>
                                        {/* Revealed on hover only where there is a pointer that hovers; a touch screen shows them. */}
                                        <div className="flex items-center gap-1 border-l border-ghost pl-3 ml-1 transition-opacity pointer-fine:opacity-0 pointer-fine:group-hover:opacity-100 pointer-fine:focus-within:opacity-100">
                                            <a
                                                href={source.url}
                                                target="_blank"
                                                rel="noreferrer"
                                                className="p-1.5 text-muted hover:text-foreground rounded-xl hover:bg-surface-hover transition-colors"
                                                aria-label="Open the site"
                                            >
                                                <ExternalLink size={14} />
                                            </a>
                                            <button
                                                onClick={() => handleDelete(source.id)}
                                                className="p-1.5 text-muted hover:text-red-500 rounded-xl hover:bg-red-500/10 transition-colors"
                                                title="Delete URL source"
                                            >
                                                <Trash2 size={14} />
                                            </button>
                                        </div>
                                    </div>
                                </div>
                            ))}
                        </div>
                    )}
                </Card>
            </div>
        </>
    );
}
