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
    urgent: { label: 'Urgent', cls: 'text-red-500 bg-red-500/10' },
    high: { label: 'High', cls: 'text-orange-500 bg-orange-500/10' },
    medium: { label: 'Medium', cls: 'text-amber-500 bg-amber-500/10' },
    low: { label: 'Low', cls: 'text-muted bg-base border border-ghost' },
};

const statusConfig: Record<string, { icon: typeof Clock; label: string; cls: string }> = {
    pending: { icon: Clock, label: 'Pending', cls: 'text-amber-500 bg-amber-500/10' },
    in_progress: { icon: AlertTriangle, label: 'In Progress', cls: 'text-blue-500 bg-blue-500/10' },
    resolved: { icon: CheckCircle, label: 'Resolved', cls: 'text-emerald-500 bg-emerald-500/10' },
};

export default function EscalationsPage() {
    const [filter, setFilter] = useState<string>('all');
    const [expandedId, setExpandedId] = useState<string | null>(null);

    const filtered = filter === 'all' ? mockEscalations : mockEscalations.filter((e) => e.status === filter);
    const pendingCount = mockEscalations.filter((e) => e.status === 'pending').length;

    return (
        <>
            <TopBar title="" subtitle="" />
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-6">
                {/* Midday Header */}
                <div className="mb-6 pt-2">
                    <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Escalations
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">Tickets the agent couldn't handle — with full context.</p>
                </div>

                {/* Summary Cards */}
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                    <div className="bg-surface border border-ghost rounded-xl p-6">
                        <p className="text-xs text-muted font-medium mb-1 uppercase tracking-wider">Pending</p>
                        <p className="text-[28px] font-medium text-amber-500 tracking-tight">{pendingCount}</p>
                    </div>
                    <div className="bg-surface border border-ghost rounded-xl p-6">
                        <p className="text-xs text-muted font-medium mb-1 uppercase tracking-wider">In Progress</p>
                        <p className="text-[28px] font-medium text-blue-500 tracking-tight">{mockEscalations.filter((e) => e.status === 'in_progress').length}</p>
                    </div>
                    <div className="bg-surface border border-ghost rounded-xl p-6">
                        <p className="text-xs text-muted font-medium mb-1 uppercase tracking-wider">Resolved Today</p>
                        <p className="text-[28px] font-medium text-emerald-500 tracking-tight">{mockEscalations.filter((e) => e.status === 'resolved').length}</p>
                    </div>
                    <div className="bg-surface border border-ghost rounded-xl p-6">
                        <p className="text-xs text-muted font-medium mb-1 uppercase tracking-wider">Avg. Confidence</p>
                        <p className="text-[28px] font-medium text-red-500 tracking-tight">{(mockEscalations.reduce((s, e) => s + e.confidence, 0) / mockEscalations.length * 100).toFixed(0)}%</p>
                    </div>
                </div>

                {/* Filters */}
                <div className="flex items-center gap-1 border-b border-ghost w-1/2">
                    {['all', 'pending', 'in_progress', 'resolved'].map((f) => (
                        <button
                            key={f}
                            onClick={() => setFilter(f)}
                            className={`px-4 py-2.5 text-[13px] font-medium capitalize transition-colors border-b-2 -mb-[1px] ${filter === f ? 'border-foreground text-foreground' : 'border-transparent text-muted hover:text-foreground hover:border-ghost'}`}
                        >
                            {f.replace('_', ' ')}
                        </button>
                    ))}
                </div>

                {/* Ticket List */}
                <div className="bg-surface border border-ghost rounded-xl overflow-hidden shadow-sm">
                    <div className="divide-y divide-ghost">
                        {filtered.map((esc) => {
                            const StatusIcon = statusConfig[esc.status]?.icon || Clock;
                            return (
                                <div key={esc.id}>
                                    <button
                                        onClick={() => setExpandedId(expandedId === esc.id ? null : esc.id)}
                                        className="w-full grid grid-cols-12 gap-4 px-6 py-4 text-left hover:bg-surface-hover/50 transition-colors items-center group relative cursor-pointer"
                                    >
                                        <div className="col-span-5 flex items-start gap-3 min-w-0 pr-4">
                                            <AlertTriangle size={15} className="text-muted shrink-0 mt-0.5" />
                                            <div className="min-w-0">
                                                <div className="flex items-center gap-2 mb-1">
                                                    <span className="text-[12px] font-mono text-muted">{esc.ticketId}</span>
                                                    <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-xl ${priorityConfig[esc.priority]?.cls}`}>
                                                        {priorityConfig[esc.priority]?.label}
                                                    </span>
                                                </div>
                                                <p className="text-[13px] font-medium text-foreground truncate">{esc.query}</p>
                                                <p className="text-[12px] text-muted mt-0.5">{esc.user} • {esc.createdAt}</p>
                                            </div>
                                        </div>
                                        <div className="col-span-1 lg:col-span-3">
                                            <p className="text-[11px] uppercase tracking-wide text-muted mb-0.5 font-medium">Reason</p>
                                            <p className="text-[12px] text-foreground font-medium">{esc.reason}</p>
                                        </div>
                                        <div className="col-span-1 lg:col-span-2">
                                            <span className={`inline-flex items-center gap-1.5 text-xs font-medium px-2 py-0.5 rounded-xl ${statusConfig[esc.status]?.cls}`}>
                                                <StatusIcon size={12} strokeWidth={2} />
                                                {statusConfig[esc.status]?.label}
                                            </span>
                                        </div>
                                        <div className="col-span-1 lg:col-span-2 flex items-center justify-end">
                                            <ChevronDown size={14} className={`text-muted transition-transform duration-200 ${expandedId === esc.id ? 'rotate-180' : 'opacity-0 group-hover:opacity-100'}`} />
                                        </div>
                                    </button>

                                    {expandedId === esc.id && (
                                        <div className="px-6 pb-6 pt-2 bg-surface-hover/30 border-t border-ghost">
                                            <div className="grid grid-cols-2 gap-5 mt-2">

                                                {/* Left: Context */}
                                                <div className="space-y-4">
                                                    <div className="bg-surface border border-ghost rounded-xl p-5 shadow-sm">
                                                        <div className="flex items-center gap-2 mb-3">
                                                            <MessageSquare size={14} className="text-muted" />
                                                            <h4 className="text-[11px] font-bold text-muted uppercase tracking-wider">Conversation Summary</h4>
                                                        </div>
                                                        <p className="text-[13px] text-foreground leading-relaxed">{esc.conversationSummary}</p>
                                                    </div>
                                                    <div className="bg-surface border border-ghost rounded-xl p-5 shadow-sm">
                                                        <div className="flex items-center gap-2 mb-3">
                                                            <FileText size={14} className="text-muted" />
                                                            <h4 className="text-[11px] font-bold text-muted uppercase tracking-wider">Docs Searched</h4>
                                                        </div>
                                                        <div className="flex flex-wrap gap-2">
                                                            {esc.docsSearched.map((doc) => (
                                                                <span key={doc} className="text-[12px] text-muted bg-base px-2.5 py-1 rounded-xl border border-ghost">{doc}</span>
                                                            ))}
                                                        </div>
                                                    </div>
                                                </div>

                                                {/* Right: AI Assist */}
                                                <div className="space-y-4">
                                                    <div className="bg-surface border border-ghost rounded-xl p-5 shadow-sm relative overflow-hidden">
                                                        <div className="absolute top-0 left-0 w-1 h-full bg-emerald-500/50" />
                                                        <div className="flex items-center gap-2 mb-3">
                                                            <CheckCircle size={14} className="text-emerald-500" />
                                                            <h4 className="text-[11px] font-bold text-emerald-500 uppercase tracking-wider">AI Suggested Response</h4>
                                                        </div>
                                                        <p className="text-[13px] text-foreground leading-relaxed">{esc.suggestedResponse}</p>
                                                    </div>
                                                    <div className="bg-surface border border-ghost rounded-xl p-5 shadow-sm">
                                                        <div className="flex items-center gap-2 mb-3">
                                                            <ExternalLink size={14} className="text-muted" />
                                                            <h4 className="text-[11px] font-bold text-muted uppercase tracking-wider">Similar Resolved Tickets</h4>
                                                        </div>
                                                        <div className="space-y-2">
                                                            {esc.similarTickets.map((t) => (
                                                                <p key={t} className="text-[12px] text-muted">{t}</p>
                                                            ))}
                                                        </div>
                                                    </div>
                                                </div>
                                            </div>

                                            {/* Action buttons */}
                                            <div className="flex items-center gap-3 mt-5 pt-4 border-t border-ghost">
                                                <button className="px-5 py-2.5 bg-button text-button-text rounded-xl text-[13px] font-medium hover:opacity-90 transition-colors">
                                                    Resolve & Close
                                                </button>
                                                <button className="px-5 py-2.5 bg-surface text-foreground border border-ghost rounded-xl text-[13px] font-medium hover:bg-surface-hover transition-colors shadow-sm">
                                                    Convert to Knowledge
                                                </button>
                                                <button className="px-5 py-2.5 bg-surface text-foreground border border-ghost rounded-xl text-[13px] font-medium hover:bg-surface-hover transition-colors shadow-sm">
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
