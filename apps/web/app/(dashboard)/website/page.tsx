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
            <TopBar title="Website" subtitle="Add website URLs to crawl and train your AI agent." />
            <div className="p-7 max-w-2xl flex flex-col gap-6">
                <div className="bg-white border border-stone-200 rounded-xl p-6">
                    <h2 className="text-sm font-semibold text-stone-900 mb-1">Add website URL</h2>
                    <p className="text-xs text-stone-400 mb-4 leading-relaxed">
                        Enter a URL to crawl. We will extract all text content from the pages.
                    </p>
                    <div className="flex gap-2.5">
                        <div className="flex-1 flex items-center gap-2 px-3 border border-stone-200 rounded-lg bg-stone-50 focus-within:border-stone-400 focus-within:ring-2 focus-within:ring-stone-100 transition-all">
                            <Globe size={15} className="text-stone-400 shrink-0" />
                            <input
                                type="url"
                                placeholder="https://example.com/docs"
                                value={url}
                                onChange={(e) => setUrl(e.target.value)}
                                className="flex-1 border-none outline-none bg-transparent py-2.5 text-[13px] text-stone-700 placeholder:text-stone-400"
                            />
                        </div>
                        <button
                            className="flex items-center gap-1.5 px-4 bg-stone-900 text-white rounded-lg text-xs font-semibold whitespace-nowrap hover:bg-stone-800 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                            disabled={!url.trim()}
                        >
                            <Plus size={15} />
                            Fetch & Train
                        </button>
                    </div>
                </div>

                <div className="bg-white border border-stone-200 rounded-xl p-6">
                    <h2 className="text-sm font-semibold text-stone-900 mb-1">Crawled websites</h2>
                    <div className="mt-3 divide-y divide-stone-100">
                        {mockSources.map((source) => (
                            <div key={source.id} className="flex items-center justify-between py-3.5">
                                <div className="flex items-center gap-2.5 min-w-0 flex-1">
                                    <Globe size={15} className="text-stone-300 shrink-0" />
                                    <div className="min-w-0 flex-1">
                                        <span className="block text-[13px] text-stone-800 font-medium truncate">{source.url}</span>
                                        <span className="text-[11px] text-stone-400">
                                            {source.status === 'crawled' ? `${source.pages} pages crawled` : source.status === 'pending' ? 'Crawling...' : 'Error'}
                                        </span>
                                    </div>
                                </div>
                                <div className="flex items-center gap-2 shrink-0 ml-3">
                                    <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${statusMap[source.status]?.cls}`}>
                                        {statusMap[source.status]?.label}
                                    </span>
                                    <button className="p-1.5 text-stone-400 rounded-md hover:bg-stone-100 hover:text-stone-700 transition-colors">
                                        <ExternalLink size={13} />
                                    </button>
                                    <button className="p-1.5 text-stone-400 rounded-md hover:bg-red-50 hover:text-red-500 transition-colors">
                                        <Trash2 size={13} />
                                    </button>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </>
    );
}
