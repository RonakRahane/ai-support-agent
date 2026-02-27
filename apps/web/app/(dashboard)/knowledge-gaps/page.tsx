'use client';

import { Search, AlertCircle } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

interface KnowledgeGap {
    id: string;
    topic: string;
    frequency: number;
    examples: string[];
    category: string;
    trend: 'rising' | 'stable' | 'declining';
}

const mockGaps: KnowledgeGap[] = [
    { id: '1', topic: 'API rate limiting', frequency: 47, examples: ['What are the API rate limits?', 'How many requests per minute?', 'Rate limit exceeded error'], category: 'Technical', trend: 'rising' },
    { id: '2', topic: 'Enterprise pricing', frequency: 32, examples: ['Do you have enterprise plans?', 'Volume discounts?', 'Custom pricing for large teams'], category: 'Billing', trend: 'rising' },
    { id: '3', topic: 'Data export', frequency: 24, examples: ['How do I export my data?', 'Can I download conversation logs?', 'CSV export feature?'], category: 'Product', trend: 'stable' },
    { id: '4', topic: 'SSO integration', frequency: 19, examples: ['Do you support SAML?', 'Okta integration?', 'Single sign-on setup'], category: 'Technical', trend: 'stable' },
    { id: '5', topic: 'Refund timeline', frequency: 15, examples: ['When will I get my refund?', 'Refund processing time?', 'How long for refund to appear?'], category: 'Billing', trend: 'declining' },
];

const trendConfig: Record<string, { label: string; cls: string }> = {
    rising: { label: '↑ Rising', cls: 'text-red-600 bg-red-50' },
    stable: { label: '→ Stable', cls: 'text-amber-600 bg-amber-50' },
    declining: { label: '↓ Declining', cls: 'text-emerald-600 bg-emerald-50' },
};

const categoryColors: Record<string, string> = {
    Technical: 'text-blue-600 bg-blue-50 ring-1 ring-blue-200',
    Billing: 'text-purple-600 bg-purple-50 ring-1 ring-purple-200',
    Product: 'text-teal-600 bg-teal-50 ring-1 ring-teal-200',
};

export default function KnowledgeGapsPage() {
    return (
        <>
            <TopBar title="Knowledge Gaps" subtitle="Topics your agent can't answer yet." />
            <div className="p-7 space-y-6">
                <div className="grid grid-cols-3 gap-4">
                    <div className="bg-white border border-stone-200 rounded-xl p-5">
                        <p className="text-xs text-stone-400 font-medium mb-1">Unanswered topics</p>
                        <p className="text-2xl font-bold text-stone-900">{mockGaps.length}</p>
                    </div>
                    <div className="bg-white border border-stone-200 rounded-xl p-5">
                        <p className="text-xs text-stone-400 font-medium mb-1">Total queries missed</p>
                        <p className="text-2xl font-bold text-stone-900">{mockGaps.reduce((sum, g) => sum + g.frequency, 0)}</p>
                    </div>
                    <div className="bg-white border border-stone-200 rounded-xl p-5">
                        <p className="text-xs text-stone-400 font-medium mb-1">Trending up</p>
                        <p className="text-2xl font-bold text-red-600">{mockGaps.filter((g) => g.trend === 'rising').length}</p>
                    </div>
                </div>

                <div className="bg-white border border-stone-200 rounded-xl overflow-hidden">
                    <div className="px-6 py-4 border-b border-stone-100 flex items-center justify-between">
                        <h2 className="text-sm font-semibold text-stone-900">Knowledge Gaps (Last 7 days)</h2>
                        <div className="flex items-center gap-1.5 px-3 py-1.5 border border-stone-200 rounded-lg bg-stone-50 text-stone-400">
                            <Search size={13} />
                            <input type="text" placeholder="Filter topics..." className="border-none outline-none bg-transparent text-xs w-28 text-stone-700 placeholder:text-stone-400" />
                        </div>
                    </div>
                    <div className="divide-y divide-stone-100">
                        {mockGaps.map((gap) => (
                            <div key={gap.id} className="px-6 py-4 hover:bg-stone-50 transition-colors">
                                <div className="flex items-center justify-between mb-2">
                                    <div className="flex items-center gap-2.5">
                                        <AlertCircle size={15} className="text-stone-400" />
                                        <span className="text-[13px] font-semibold text-stone-800">{gap.topic}</span>
                                        <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${categoryColors[gap.category] || ''}`}>{gap.category}</span>
                                    </div>
                                    <div className="flex items-center gap-3">
                                        <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${trendConfig[gap.trend]?.cls}`}>{trendConfig[gap.trend]?.label}</span>
                                        <span className="text-xs font-bold text-stone-700">{gap.frequency} queries</span>
                                    </div>
                                </div>
                                <div className="flex flex-wrap gap-1.5 ml-6">
                                    {gap.examples.map((ex) => (
                                        <span key={ex} className="text-[11px] text-stone-500 bg-stone-50 px-2 py-0.5 rounded-md border border-stone-100">&ldquo;{ex}&rdquo;</span>
                                    ))}
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </>
    );
}
