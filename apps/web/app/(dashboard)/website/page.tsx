'use client';

import { useState } from 'react';
import { Globe, Plus, Trash2, ExternalLink } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

interface WebSource {
    id: string;
    url: string;
    status: 'crawled' | 'pending' | 'error';
    pages: number;
}

const mockSources: WebSource[] = [
    { id: '1', url: 'https://docs.example.com', status: 'crawled', pages: 42 },
    { id: '2', url: 'https://help.example.com/faq', status: 'crawled', pages: 18 },
    { id: '3', url: 'https://blog.example.com', status: 'pending', pages: 0 },
];

const statusMap: Record<string, { label: string; cls: string }> = {
    crawled: { label: 'Crawled', cls: 'text-emerald-600 bg-emerald-50 ring-1 ring-emerald-200' },
    pending: { label: 'Pending', cls: 'text-amber-600 bg-amber-50 ring-1 ring-amber-200' },
    error: { label: 'Error', cls: 'text-red-600 bg-red-50 ring-1 ring-red-200' },
};

export default function WebsitePage() {
    const [url, setUrl] = useState('');

    return (
        <>
            <TopBar title="" subtitle="" />
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-4xl mx-auto flex flex-col gap-6">
                {/* Midday Header */}
                <div className="mb-6 pt-2">
                    <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Website Data
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">Add website URLs to crawl and train your AI agent.</p>
                </div>

                <div className="bg-surface border border-ghost rounded-xl p-8 max-w-3xl">
                    <h2 className="text-sm font-medium tracking-tight text-foreground mb-1">Add website URL</h2>
                    <p className="text-[13px] text-muted mb-6 leading-relaxed">
                        Enter a URL to crawl. We will extract all text content from the pages.
                    </p>
                    <div className="flex gap-3">
                        <div className="flex-1 flex items-center gap-2.5 px-3 border border-ghost rounded-xl bg-base focus-within:border-subtle focus-within:bg-surface-hover transition-all shadow-sm">
                            <Globe size={15} className="text-muted shrink-0" />
                            <input
                                type="url"
                                placeholder="https://example.com/docs"
                                value={url}
                                onChange={(e) => setUrl(e.target.value)}
                                className="flex-1 border-none outline-none bg-transparent py-2 text-[13px] text-foreground placeholder:text-muted"
                            />
                        </div>
                        <button
                            className="flex items-center gap-1.5 px-5 bg-button text-button-text rounded-xl text-[13px] font-medium whitespace-nowrap hover:opacity-90 transition-colors disabled:opacity-40 disabled:cursor-not-allowed shadow-sm"
                            disabled={!url.trim()}
                        >
                            <Plus size={15} />
                            Fetch & Train
                        </button>
                    </div>
                </div>

                <div className="bg-surface border border-ghost rounded-xl p-8 max-w-3xl">
                    <h2 className="text-sm font-medium tracking-tight text-foreground mb-4">Crawled websites</h2>
                    <div className="divide-y divide-ghost border-t border-ghost">
                        {mockSources.map((source) => (
                            <div key={source.id} className="flex items-center justify-between py-4 group">
                                <div className="flex items-center gap-3 min-w-0 flex-1">
                                    <div className="w-8 h-8 rounded-xl bg-base border border-ghost flex items-center justify-center shrink-0">
                                        <Globe size={14} className="text-muted" />
                                    </div>
                                    <div className="min-w-0 flex-1">
                                        <span className="block text-[13px] text-foreground font-medium truncate">{source.url}</span>
                                        <span className="text-[12px] text-muted">
                                            {source.status === 'crawled' ? `${source.pages} pages crawled` : source.status === 'pending' ? 'Crawling...' : 'Error'}
                                        </span>
                                    </div>
                                </div>
                                <div className="flex items-center gap-3 shrink-0 ml-4">
                                    <span className={`text-[11px] font-medium px-2 py-0.5 rounded-xl ${source.status === 'crawled' ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400' : 'bg-amber-500/10 text-amber-600 dark:text-amber-400'}`}>
                                        {statusMap[source.status]?.label}
                                    </span>
                                    <div className="flex items-center gap-1 border-l border-ghost pl-3 ml-1 opacity-0 group-hover:opacity-100 transition-opacity">
                                        <button className="p-1.5 text-muted hover:text-foreground rounded-xl hover:bg-surface-hover transition-colors">
                                            <ExternalLink size={14} />
                                        </button>
                                        <button className="p-1.5 text-muted hover:text-red-500 rounded-xl hover:bg-red-500/10 transition-colors">
                                            <Trash2 size={14} />
                                        </button>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </>
    );
}
