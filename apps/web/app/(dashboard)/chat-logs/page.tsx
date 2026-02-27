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
            <TopBar title="Chat Logs" subtitle="Review past conversations and agent decisions." />
            <div className="p-7 space-y-4">
                <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                        {['all', 'resolved', 'escalated', 'open'].map((f) => (
                            <button
                                key={f}
                                onClick={() => setFilter(f)}
                                className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition-colors ${filter === f ? 'bg-stone-900 text-white' : 'bg-white text-stone-500 border border-stone-200 hover:bg-stone-50'
                                    }`}
                            >
                                {f}
                            </button>
                        ))}
                    </div>
                    <div className="flex items-center gap-1.5 px-3 py-1.5 border border-stone-200 rounded-lg bg-white text-stone-400">
                        <Search size={13} />
                        <input type="text" placeholder="Search logs..." className="border-none outline-none bg-transparent text-xs w-32 text-stone-700 placeholder:text-stone-400" />
                    </div>
                </div>

                <div className="bg-white border border-stone-200 rounded-xl overflow-hidden">
                    <div className="grid grid-cols-12 gap-4 px-6 py-3 border-b border-stone-100 bg-stone-50">
                        <span className="col-span-4 text-[10px] font-bold uppercase text-stone-400 tracking-wide">Conversation</span>
                        <span className="col-span-2 text-[10px] font-bold uppercase text-stone-400 tracking-wide">Status</span>
                        <span className="col-span-2 text-[10px] font-bold uppercase text-stone-400 tracking-wide">Confidence</span>
                        <span className="col-span-2 text-[10px] font-bold uppercase text-stone-400 tracking-wide">Duration</span>
                        <span className="col-span-2 text-[10px] font-bold uppercase text-stone-400 tracking-wide">Time</span>
                    </div>

                    <div className="divide-y divide-stone-100">
                        {filtered.map((log) => {
                            const StatusIcon = statusConfig[log.status]?.icon || CheckCircle;
                            return (
                                <div key={log.id}>
                                    <button
                                        onClick={() => setExpandedId(expandedId === log.id ? null : log.id)}
                                        className="w-full grid grid-cols-12 gap-4 px-6 py-3.5 text-left hover:bg-stone-50 transition-colors items-center"
                                    >
                                        <div className="col-span-4 flex items-center gap-2.5 min-w-0">
                                            <MessageSquare size={14} className="text-stone-300 shrink-0" />
                                            <div className="min-w-0">
                                                <p className="text-xs font-medium text-stone-800 truncate">{log.preview}</p>
                                                <p className="text-[10px] text-stone-400">{log.user} • {log.messages} messages</p>
                                            </div>
                                        </div>
                                        <div className="col-span-2">
                                            <span className={`inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full ${statusConfig[log.status]?.cls}`}>
                                                <StatusIcon size={10} />
                                                {statusConfig[log.status]?.label}
                                            </span>
                                        </div>
                                        <div className="col-span-2">
                                            <div className="flex items-center gap-2">
                                                <div className="flex-1 h-1.5 bg-stone-100 rounded-full overflow-hidden">
                                                    <div className={`h-full rounded-full ${log.confidence >= 0.8 ? 'bg-emerald-500' : log.confidence >= 0.5 ? 'bg-amber-500' : 'bg-red-500'}`} style={{ width: `${log.confidence * 100}%` }} />
                                                </div>
                                                <span className="text-[10px] font-semibold text-stone-500 w-8">{(log.confidence * 100).toFixed(0)}%</span>
                                            </div>
                                        </div>
                                        <div className="col-span-2"><span className="text-xs text-stone-600">{log.duration}</span></div>
                                        <div className="col-span-2 flex items-center justify-between">
                                            <span className="text-xs text-stone-400">{log.timestamp}</span>
                                            <ChevronDown size={14} className={`text-stone-400 transition-transform duration-200 ${expandedId === log.id ? 'rotate-180' : ''}`} />
                                        </div>
                                    </button>

                                    {expandedId === log.id && (
                                        <div className="px-6 pb-4 pt-1 bg-stone-50 border-t border-stone-100">
                                            <div className="bg-white border border-stone-200 rounded-lg p-4 space-y-2">
                                                <div className="flex items-start gap-2.5">
                                                    <span className="text-[10px] font-bold text-stone-400 mt-0.5 w-12 shrink-0">USER</span>
                                                    <p className="text-xs text-stone-700">{log.preview}</p>
                                                </div>
                                                <div className="flex items-start gap-2.5">
                                                    <span className="text-[10px] font-bold text-stone-400 mt-0.5 w-12 shrink-0">AI</span>
                                                    <p className="text-xs text-stone-500 italic">Simulated response — connect your backend to see real transcripts.</p>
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
