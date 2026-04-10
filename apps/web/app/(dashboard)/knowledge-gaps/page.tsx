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
    Technical: 'text-blue-500 bg-blue-500/10 border border-blue-500/20',
    Billing: 'text-purple-500 bg-purple-500/10 border border-purple-500/20',
    Product: 'text-teal-500 bg-teal-500/10 border border-teal-500/20',
};

export default function KnowledgeGapsPage() {
    return (
        <>
            <TopBar title="" subtitle="" />
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-6">
                {/* Midday Header */}
                <div className="mb-6 pt-2">
                    <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Knowledge Gaps
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">Topics your agent can't answer yet.</p>
                </div>

                <div className="grid grid-cols-3 gap-4">
                    <div className="bg-surface border border-ghost rounded-xl p-6">
                        <p className="text-xs text-muted font-medium mb-1 uppercase tracking-wider">Unanswered topics</p>
                        <p className="text-[28px] font-medium text-foreground tracking-tight">{mockGaps.length}</p>
                    </div>
                    <div className="bg-surface border border-ghost rounded-xl p-6">
                        <p className="text-xs text-muted font-medium mb-1 uppercase tracking-wider">Total queries missed</p>
                        <p className="text-[28px] font-medium text-foreground tracking-tight">{mockGaps.reduce((sum, g) => sum + g.frequency, 0)}</p>
                    </div>
                    <div className="bg-surface border border-ghost rounded-xl p-6">
                        <p className="text-xs text-muted font-medium mb-1 uppercase tracking-wider">Trending up</p>
                        <p className="text-[28px] font-medium text-red-500 tracking-tight">{mockGaps.filter((g) => g.trend === 'rising').length}</p>
                    </div>
                </div>

                <div className="bg-surface border border-ghost rounded-xl overflow-hidden shadow-sm">
                    <div className="px-6 py-4 border-b border-ghost flex items-center justify-between bg-surface-hover/30">
                        <h2 className="text-[13px] font-medium tracking-tight text-foreground">Knowledge Gaps (Last 7 days)</h2>
                        <div className="flex items-center gap-2.5 px-3 py-1.5 border border-ghost rounded-xl bg-base text-muted focus-within:border-subtle transition-colors shadow-sm w-48">
                            <Search size={14} />
                            <input type="text" placeholder="Filter topics..." className="flex-1 border-none outline-none bg-transparent text-[13px] text-foreground placeholder:text-muted" />
                        </div>
                    </div>
                    <div className="divide-y divide-ghost">
                        {mockGaps.map((gap) => (
                            <div key={gap.id} className="px-6 py-5 hover:bg-surface-hover/50 transition-colors">
                                <div className="flex items-center justify-between mb-3">
                                    <div className="flex items-center gap-3">
                                        <AlertCircle size={15} className="text-muted" />
                                        <span className="text-[14px] font-medium text-foreground">{gap.topic}</span>
                                        <span className={`text-[10px] uppercase tracking-wide font-medium px-2 py-0.5 rounded-xl ${categoryColors[gap.category] || ''}`}>{gap.category}</span>
                                    </div>
                                    <div className="flex items-center gap-4">
                                        <span className={`text-[11px] font-medium px-2 py-0.5 rounded-xl ${gap.trend === 'rising' ? 'bg-red-500/10 text-red-500' : gap.trend === 'stable' ? 'bg-amber-500/10 text-amber-500' : 'bg-emerald-500/10 text-emerald-500'}`}>{trendConfig[gap.trend]?.label}</span>
                                        <span className="text-[12px] font-mono text-foreground">{gap.frequency} queries</span>
                                    </div>
                                </div>
                                <div className="flex flex-wrap gap-2 ml-7">
                                    {gap.examples.map((ex) => (
                                        <span key={ex} className="text-[11px] text-muted bg-base px-2.5 py-1 rounded-xl border border-ghost">&ldquo;{ex}&rdquo;</span>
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
