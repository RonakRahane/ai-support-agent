'use client';

import { useState } from 'react';
import { AlertTriangle, Clock, CheckCircle, ChevronDown, User, MessageSquare, FileText, ExternalLink } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

interface Escalation {
    id: string;
    ticketId: string;
    query: string;
    user: string;
    reason: string;
    priority: 'urgent' | 'high' | 'medium' | 'low';
    status: 'pending' | 'in_progress' | 'resolved';
    confidence: number;
    suggestedResponse: string;
    conversationSummary: string;
    docsSearched: string[];
    similarTickets: string[];
    createdAt: string;
}

const mockEscalations: Escalation[] = [
    {
        id: '1', ticketId: 'ESC-1047', query: 'I want a full refund for the annual plan I bought 3 months ago',
        user: 'user_82a9f', reason: 'Refund amount exceeds policy limit (>60 days)',
        priority: 'high', status: 'pending', confidence: 0.31,
        suggestedResponse: 'Our refund policy covers purchases within 30 days. For your annual plan purchased 3 months ago, I\'d recommend offering a prorated credit for the remaining months instead.',
        conversationSummary: 'User purchased annual Pro plan on Nov 12. Requesting full refund citing underutilization. Bot confirmed plan details, flagged 60+ day window.',
        docsSearched: ['refund-policy.pdf', 'billing-faq.docx'],
        similarTickets: ['ESC-892: Similar refund request, resolved with prorated credit', 'ESC-1003: Annual plan refund, denied per policy'],
        createdAt: '5 min ago',
    },
    {
        id: '2', ticketId: 'ESC-1046', query: 'My account was charged twice and I can\'t access my dashboard',
        user: 'user_1d3c7', reason: 'Account security / billing dispute',
        priority: 'urgent', status: 'pending', confidence: 0.18,
        suggestedResponse: 'I can see there may have been a duplicate charge. Let me verify the transaction IDs and process a reversal for the duplicate. For your dashboard access, I\'ll reset your session.',
        conversationSummary: 'User reports double charge on credit card ($49 x 2). Also locked out of dashboard since yesterday. Bot found no matching docs for combined billing + access issue.',
        docsSearched: ['billing-faq.docx', 'troubleshooting-guide.txt', 'account-recovery.pdf'],
        similarTickets: ['ESC-987: Double charge resolved via Stripe dashboard'],
        createdAt: '12 min ago',
    },
    {
        id: '3', ticketId: 'ESC-1045', query: 'Can you help me understand your GDPR compliance and data processing agreements?',
        user: 'user_9e4b2', reason: 'Legal topic detected — requires human review',
        priority: 'medium', status: 'in_progress', confidence: 0.42,
        suggestedResponse: 'We are fully GDPR compliant. Our Data Processing Agreement (DPA) is available at example.com/legal/dpa. For specific questions about data residency or processing, our legal team can provide detailed answers.',
        conversationSummary: 'Enterprise prospect asking about GDPR compliance for potential 500-seat deployment. Needs DPA review before procurement approval.',
        docsSearched: ['product-documentation.pdf'],
        similarTickets: ['ESC-834: Similar GDPR inquiry from enterprise lead'],
        createdAt: '1 hr ago',
    },
    {
        id: '4', ticketId: 'ESC-1044', query: 'The API keeps returning 500 errors since your last update',
        user: 'user_7f2a1', reason: 'Low confidence — no matching documentation',
        priority: 'high', status: 'resolved', confidence: 0.22,
        suggestedResponse: 'We identified an issue with the v2.3 API release causing intermittent 500 errors. A hotfix was deployed at 14:32 UTC. Please clear your cache and try again.',
        conversationSummary: 'Developer reporting 500 errors on /api/v1/users endpoint since 2pm. Multiple retry attempts failed. Using SDK v3.1.2.',
        docsSearched: ['api-reference.pdf', 'troubleshooting-guide.txt'],
        similarTickets: ['ESC-1041: Same 500 error from different user — confirmed server-side'],
        createdAt: '3 hrs ago',
    },
];

const priorityConfig: Record<string, { label: string; cls: string }> = {
    urgent: { label: 'Urgent', cls: 'text-red-700 bg-red-50 ring-1 ring-red-200' },
    high: { label: 'High', cls: 'text-orange-700 bg-orange-50 ring-1 ring-orange-200' },
    medium: { label: 'Medium', cls: 'text-amber-700 bg-amber-50 ring-1 ring-amber-200' },
    low: { label: 'Low', cls: 'text-stone-500 bg-stone-50 ring-1 ring-stone-200' },
};

const statusConfig: Record<string, { icon: typeof Clock; label: string; cls: string }> = {
    pending: { icon: Clock, label: 'Pending', cls: 'text-amber-600 bg-amber-50 ring-1 ring-amber-200' },
    in_progress: { icon: AlertTriangle, label: 'In Progress', cls: 'text-blue-600 bg-blue-50 ring-1 ring-blue-200' },
    resolved: { icon: CheckCircle, label: 'Resolved', cls: 'text-emerald-600 bg-emerald-50 ring-1 ring-emerald-200' },
};

export default function EscalationsPage() {
    const [filter, setFilter] = useState<string>('all');
    const [expandedId, setExpandedId] = useState<string | null>(null);

    const filtered = filter === 'all' ? mockEscalations : mockEscalations.filter((e) => e.status === filter);
    const pendingCount = mockEscalations.filter((e) => e.status === 'pending').length;

    return (
        <>
            <TopBar title="Escalations" subtitle="Tickets the agent couldn't handle — with full context." />
            <div className="p-7 space-y-5">

                {/* Summary Cards */}
                <div className="grid grid-cols-4 gap-4">
                    <div className="bg-white border border-stone-200 rounded-xl p-5">
                        <p className="text-xs text-stone-400 font-medium mb-1">Pending</p>
                        <p className="text-2xl font-bold text-amber-600">{pendingCount}</p>
                    </div>
                    <div className="bg-white border border-stone-200 rounded-xl p-5">
                        <p className="text-xs text-stone-400 font-medium mb-1">In Progress</p>
                        <p className="text-2xl font-bold text-blue-600">{mockEscalations.filter((e) => e.status === 'in_progress').length}</p>
                    </div>
                    <div className="bg-white border border-stone-200 rounded-xl p-5">
                        <p className="text-xs text-stone-400 font-medium mb-1">Resolved Today</p>
                        <p className="text-2xl font-bold text-emerald-600">{mockEscalations.filter((e) => e.status === 'resolved').length}</p>
                    </div>
                    <div className="bg-white border border-stone-200 rounded-xl p-5">
                        <p className="text-xs text-stone-400 font-medium mb-1">Avg. Confidence at Escalation</p>
                        <p className="text-2xl font-bold text-red-600">{(mockEscalations.reduce((s, e) => s + e.confidence, 0) / mockEscalations.length * 100).toFixed(0)}%</p>
                    </div>
                </div>

                {/* Filters */}
                <div className="flex items-center gap-2">
                    {['all', 'pending', 'in_progress', 'resolved'].map((f) => (
                        <button
                            key={f}
                            onClick={() => setFilter(f)}
                            className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition-colors ${filter === f ? 'bg-stone-900 text-white' : 'bg-white text-stone-500 border border-stone-200 hover:bg-stone-50'}`}
                        >
                            {f.replace('_', ' ')}
                        </button>
                    ))}
                </div>

                {/* Ticket List */}
                <div className="bg-white border border-stone-200 rounded-xl overflow-hidden">
                    <div className="divide-y divide-stone-100">
                        {filtered.map((esc) => {
                            const StatusIcon = statusConfig[esc.status]?.icon || Clock;
                            return (
                                <div key={esc.id}>
                                    <button
                                        onClick={() => setExpandedId(expandedId === esc.id ? null : esc.id)}
                                        className="w-full grid grid-cols-12 gap-4 px-6 py-4 text-left hover:bg-stone-50 transition-colors items-center"
                                    >
                                        <div className="col-span-5 flex items-start gap-2.5 min-w-0">
                                            <AlertTriangle size={15} className="text-stone-300 shrink-0 mt-0.5" />
                                            <div className="min-w-0">
                                                <div className="flex items-center gap-2 mb-0.5">
                                                    <span className="text-[10px] font-bold text-stone-400">{esc.ticketId}</span>
                                                    <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${priorityConfig[esc.priority]?.cls}`}>
                                                        {priorityConfig[esc.priority]?.label}
                                                    </span>
                                                </div>
                                                <p className="text-xs font-medium text-stone-800 truncate">{esc.query}</p>
                                                <p className="text-[10px] text-stone-400 mt-0.5">{esc.user} • {esc.createdAt}</p>
                                            </div>
                                        </div>
                                        <div className="col-span-3">
                                            <p className="text-[10px] text-stone-400 mb-0.5">Reason</p>
                                            <p className="text-[11px] text-stone-600 font-medium">{esc.reason}</p>
                                        </div>
                                        <div className="col-span-2">
                                            <span className={`inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full ${statusConfig[esc.status]?.cls}`}>
                                                <StatusIcon size={10} />
                                                {statusConfig[esc.status]?.label}
                                            </span>
                                        </div>
                                        <div className="col-span-2 flex items-center justify-end">
                                            <ChevronDown size={15} className={`text-stone-400 transition-transform duration-200 ${expandedId === esc.id ? 'rotate-180' : ''}`} />
                                        </div>
                                    </button>

                                    {expandedId === esc.id && (
                                        <div className="px-6 pb-5 pt-1 bg-stone-50 border-t border-stone-100">
                                            <div className="grid grid-cols-2 gap-4">

                                                {/* Left: Context */}
                                                <div className="space-y-3">
                                                    <div className="bg-white border border-stone-200 rounded-lg p-4">
                                                        <div className="flex items-center gap-1.5 mb-2">
                                                            <MessageSquare size={13} className="text-stone-400" />
                                                            <h4 className="text-[11px] font-bold text-stone-500 uppercase tracking-wide">Conversation Summary</h4>
                                                        </div>
                                                        <p className="text-xs text-stone-600 leading-relaxed">{esc.conversationSummary}</p>
                                                    </div>
                                                    <div className="bg-white border border-stone-200 rounded-lg p-4">
                                                        <div className="flex items-center gap-1.5 mb-2">
                                                            <FileText size={13} className="text-stone-400" />
                                                            <h4 className="text-[11px] font-bold text-stone-500 uppercase tracking-wide">Docs Searched</h4>
                                                        </div>
                                                        <div className="flex flex-wrap gap-1.5">
                                                            {esc.docsSearched.map((doc) => (
                                                                <span key={doc} className="text-[11px] text-stone-600 bg-stone-50 px-2.5 py-1 rounded-md border border-stone-100">{doc}</span>
                                                            ))}
                                                        </div>
                                                    </div>
                                                </div>

                                                {/* Right: AI Assist */}
                                                <div className="space-y-3">
                                                    <div className="bg-white border border-emerald-200 rounded-lg p-4">
                                                        <div className="flex items-center gap-1.5 mb-2">
                                                            <CheckCircle size={13} className="text-emerald-500" />
                                                            <h4 className="text-[11px] font-bold text-emerald-600 uppercase tracking-wide">AI Suggested Response</h4>
                                                        </div>
                                                        <p className="text-xs text-stone-600 leading-relaxed">{esc.suggestedResponse}</p>
                                                    </div>
                                                    <div className="bg-white border border-stone-200 rounded-lg p-4">
                                                        <div className="flex items-center gap-1.5 mb-2">
                                                            <ExternalLink size={13} className="text-stone-400" />
                                                            <h4 className="text-[11px] font-bold text-stone-500 uppercase tracking-wide">Similar Resolved Tickets</h4>
                                                        </div>
                                                        <div className="space-y-1.5">
                                                            {esc.similarTickets.map((t) => (
                                                                <p key={t} className="text-[11px] text-stone-500">{t}</p>
                                                            ))}
                                                        </div>
                                                    </div>
                                                </div>
                                            </div>

                                            {/* Action buttons */}
                                            <div className="flex items-center gap-2 mt-4 pt-3 border-t border-stone-200">
                                                <button className="px-4 py-2 bg-stone-900 text-white rounded-lg text-xs font-semibold hover:bg-stone-800 transition-colors">
                                                    Resolve & Close
                                                </button>
                                                <button className="px-4 py-2 bg-white text-stone-700 border border-stone-200 rounded-lg text-xs font-semibold hover:bg-stone-50 transition-colors">
                                                    Convert to Knowledge
                                                </button>
                                                <button className="px-4 py-2 bg-white text-stone-700 border border-stone-200 rounded-lg text-xs font-semibold hover:bg-stone-50 transition-colors">
                                                    Assign
                                                </button>
                                            </div>
                                        </div>
                                    )}
                                </div>
                            );
                        })}
                    </div>
                </div>
            </div>
        </>
    );
}
