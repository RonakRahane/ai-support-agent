'use client';

import { useState } from 'react';
import { Search, ChevronDown, MessageSquare, Clock, CheckCircle, XCircle } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

interface ChatLog {
    id: string;
    user: string;
    preview: string;
    messages: number;
    status: 'resolved' | 'escalated' | 'open';
    confidence: number;
    timestamp: string;
    duration: string;
}

const mockLogs: ChatLog[] = [
    { id: '1', user: 'user_82a9f', preview: 'How do I integrate the API with my React app?', messages: 8, status: 'resolved', confidence: 0.92, timestamp: '2 min ago', duration: '3m 24s' },
    { id: '2', user: 'user_1d3c7', preview: 'I want to cancel my subscription and get a refund', messages: 12, status: 'escalated', confidence: 0.34, timestamp: '15 min ago', duration: '8m 12s' },
    { id: '3', user: 'user_9e4b2', preview: 'What payment methods do you accept?', messages: 4, status: 'resolved', confidence: 0.98, timestamp: '1 hr ago', duration: '1m 05s' },
    { id: '4', user: 'user_7f2a1', preview: "My account is locked and I can't reset the password", messages: 6, status: 'open', confidence: 0.61, timestamp: '2 hrs ago', duration: '4m 38s' },
    { id: '5', user: 'user_3c8d6', preview: 'Do you have enterprise pricing for 500+ users?', messages: 5, status: 'escalated', confidence: 0.28, timestamp: '3 hrs ago', duration: '6m 10s' },
];

const statusConfig: Record<string, { icon: typeof CheckCircle; label: string; cls: string }> = {
    resolved: { icon: CheckCircle, label: 'Resolved', cls: 'text-emerald-600 bg-emerald-50 ring-1 ring-emerald-200' },
    escalated: { icon: XCircle, label: 'Escalated', cls: 'text-red-600 bg-red-50 ring-1 ring-red-200' },
    open: { icon: Clock, label: 'Open', cls: 'text-amber-600 bg-amber-50 ring-1 ring-amber-200' },
};

export default function ChatLogsPage() {
    const [filter, setFilter] = useState<string>('all');
    const [expandedId, setExpandedId] = useState<string | null>(null);

    const filtered = filter === 'all' ? mockLogs : mockLogs.filter((l) => l.status === filter);

    return (
        <>
            <TopBar title="" subtitle="" />
            <div className="px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-6">
                {/* Midday Header */}
                <div className="mb-6 pt-2">
                    <h1 className="text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Chat Logs
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">Review past conversations and agent decisions.</p>
                </div>
                
                <div className="flex items-center justify-between">
                    <div className="flex items-center gap-1 border-b border-ghost w-1/2">
                        {['all', 'resolved', 'escalated', 'open'].map((f) => (
                            <button
                                key={f}
                                onClick={() => setFilter(f)}
                                className={`px-4 py-2.5 text-[13px] font-medium capitalize transition-colors border-b-2 -mb-[1px] ${filter === f ? 'border-foreground text-foreground' : 'border-transparent text-muted hover:text-foreground hover:border-ghost'
                                    }`}
                            >
                                {f}
                            </button>
                        ))}
                    </div>
                    <div className="flex items-center gap-2.5 px-3 py-2 -mt-1 border border-ghost rounded-sm bg-surface text-muted focus-within:border-subtle transition-colors shadow-sm w-64">
                        <Search size={14} />
                        <input type="text" placeholder="Search..." className="flex-1 border-none outline-none bg-transparent text-[13px] text-foreground placeholder:text-muted" />
                    </div>
                </div>

                <div className="bg-surface border border-ghost rounded-sm overflow-hidden shadow-sm">
                    <div className="grid grid-cols-12 gap-4 px-6 py-3.5 border-b border-ghost bg-surface-hover/30">
                        <span className="col-span-4 text-[12px] font-medium text-muted">Conversation</span>
                        <span className="col-span-2 text-[12px] font-medium text-muted">Status</span>
                        <span className="col-span-2 text-[12px] font-medium text-muted">Confidence</span>
                        <span className="col-span-2 text-[12px] font-medium text-muted">Duration</span>
                        <span className="col-span-2 text-[12px] font-medium text-muted text-right pr-6">Time</span>
                    </div>

                    <div className="divide-y divide-ghost">
                        {filtered.map((log) => {
                            const StatusIcon = statusConfig[log.status]?.icon || CheckCircle;
                            return (
                                <div key={log.id}>
                                    <button
                                        onClick={() => setExpandedId(expandedId === log.id ? null : log.id)}
                                        className="w-full grid grid-cols-12 gap-4 px-6 py-4 text-left hover:bg-surface-hover/50 transition-colors items-center group relative cursor-pointer"
                                    >
                                        <div className="col-span-4 min-w-0 pr-4">
                                            <p className="text-[13px] font-medium text-foreground truncate">{log.preview}</p>
                                            <p className="text-[12px] text-muted mt-0.5">{log.user}</p>
                                        </div>
                                        <div className="col-span-2">
                                            <span className={`inline-flex items-center gap-1.5 text-xs font-medium ${log.status === 'resolved' ? 'text-emerald-600 dark:text-emerald-400' : log.status === 'escalated' ? 'text-red-600 dark:text-red-400' : 'text-amber-600 dark:text-amber-400'}`}>
                                                <StatusIcon size={13} strokeWidth={2} />
                                                {statusConfig[log.status]?.label}
                                            </span>
                                        </div>
                                        <div className="col-span-2">
                                            <span className="text-[12px] font-mono text-muted">{(log.confidence * 100).toFixed(0)}%</span>
                                        </div>
                                        <div className="col-span-2"><span className="text-[12px] text-muted">{log.duration}</span></div>
                                        <div className="col-span-2 flex items-center justify-end gap-3 text-right">
                                            <span className="text-[12px] text-muted">{log.timestamp}</span>
                                            <ChevronDown size={14} className={`text-muted transition-transform duration-200 ${expandedId === log.id ? 'rotate-180' : 'opacity-0 group-hover:opacity-100'}`} />
                                        </div>
                                    </button>

                                    {expandedId === log.id && (
                                        <div className="px-6 py-4 bg-surface-hover/30 border-t border-ghost">
                                            <div className="bg-surface border border-ghost rounded-sm p-5 space-y-4 shadow-sm max-w-3xl">
                                                <div className="flex items-start gap-4">
                                                    <span className="text-[10px] font-bold text-muted mt-0.5 w-10 shrink-0 tracking-widest text-right">USER</span>
                                                    <p className="text-[13px] text-foreground leading-relaxed">{log.preview}</p>
                                                </div>
                                                <div className="flex items-start gap-4">
                                                    <span className="text-[10px] font-bold text-muted mt-0.5 w-10 shrink-0 tracking-widest text-right">AGENT</span>
                                                    <p className="text-[13px] text-muted italic leading-relaxed">Simulated response — connect your backend to see real transcripts.</p>
                                                </div>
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
