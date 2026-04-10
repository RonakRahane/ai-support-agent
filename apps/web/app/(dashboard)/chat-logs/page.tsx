'use client';

import { useState } from 'react';
import { Search, MessageSquare, Clock, CheckCircle, XCircle, ArrowLeft, Bot, Sparkles, Filter } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

interface ChatMessage {
    id: string;
    role: 'user' | 'agent';
    content: string;
    time: string;
}

interface ChatLog {
    id: string;
    user: string;
    preview: string;
    messages: ChatMessage[];
    aiSummary: string;
    status: 'resolved' | 'escalated' | 'open';
    confidence: number;
    timestamp: string;
    duration: string;
}

const mockLogs: ChatLog[] = [
    {
        id: '1',
        user: 'user_82a9f',
        preview: 'How do I integrate the API with my React app?',
        aiSummary: 'User asked about React API integration. Agent provided the standard SDK installation steps and initialization code. The user successfully implemented it and the issue was resolved.',
        status: 'resolved',
        confidence: 0.92,
        timestamp: '2 min ago',
        duration: '3m 24s',
        messages: [
            { id: 'm1', role: 'user', content: 'Hi, I need help integrating the API with my Next.js React app. The docs are a bit confusing.', time: '10:00 AM' },
            { id: 'm2', role: 'agent', content: 'Hello! I can help with that. Are you using the App Router or Pages Router in your Next.js project?', time: '10:00 AM' },
            { id: 'm3', role: 'user', content: 'App Router.', time: '10:01 AM' },
            { id: 'm4', role: 'agent', content: 'Great. First, install our SDK using `npm install @company/sdk`. Then, initialize it in a Server Component using your API key. Would you like me to provide a code example?', time: '10:01 AM' },
            { id: 'm5', role: 'user', content: 'Yes please.', time: '10:02 AM' },
            { id: 'm6', role: 'agent', content: "Here you go:\n\n```tsx\nimport { Client } from '@company/sdk';\n\nconst client = new Client({ apiKey: process.env.API_KEY });\n\nexport default async function Page() {\n  const data = await client.getData();\n  return <div>{data.title}</div>;\n}\n```\n\nMake sure your API key is stored securely in your `.env` file.", time: '10:02 AM' },
            { id: 'm7', role: 'user', content: 'Awesome, that worked perfectly. Thank you!', time: '10:03 AM' },
            { id: 'm8', role: 'agent', content: "You're very welcome! If you need anything else, feel free to ask. Have a great day!", time: '10:03 AM' }
        ]
    },
    {
        id: '2',
        user: 'user_1d3c7',
        preview: 'I want to cancel my subscription and get a refund',
        aiSummary: 'User requested a cancellation and refund. Agent attempted retention flow but user insisted due to missing features. Ticket was escalated to human support for billing processing.',
        status: 'escalated',
        confidence: 0.34,
        timestamp: '15 min ago',
        duration: '8m 12s',
        messages: [
            { id: 'm1', role: 'user', content: 'Cancel my account. And I want a refund for this month.', time: '09:45 AM' },
            { id: 'm2', role: 'agent', content: "I'm sorry to hear you want to leave. I can help with canceling your subscription. Can you tell me a bit about why the product didn't meet your needs?", time: '09:45 AM' },
            { id: 'm3', role: 'user', content: 'It lacks the advanced reporting features we need.', time: '09:46 AM' },
            { id: 'm4', role: 'agent', content: 'I understand. We actually just released a new Advanced Reporting module in Beta. Would you be interested in a free 14-day extension to try it out?', time: '09:48 AM' },
            { id: 'm5', role: 'user', content: 'No, we already switched to a competitor. Just cancel and refund.', time: '09:51 AM' },
            { id: 'm6', role: 'agent', content: "I respect your decision. I have canceled your auto-renewal. To process your refund request, I will connect you with a human billing specialist right away.", time: '09:52 AM' },
            { id: 'm7', role: 'user', content: 'Okay.', time: '09:53 AM' }
        ]
    },
    {
        id: '3',
        user: 'user_9e4b2',
        preview: 'What payment methods do you accept?',
        aiSummary: 'User inquired about supported payment methods. Agent provided the list of supported methods (Credit Cards, PayPal, Wire Transfer).',
        status: 'resolved',
        confidence: 0.98,
        timestamp: '1 hr ago',
        duration: '1m 05s',
        messages: [
            { id: 'm1', role: 'user', content: 'Do you accept wire transfers?', time: '08:15 AM' },
            { id: 'm2', role: 'agent', content: 'Yes, we accept Wire Transfers for annual enterprise plans. For monthly plans, we accept all major Credit Cards (Visa, Mastercard, Amex) and PayPal. Are you looking to sign up for an annual or monthly plan?', time: '08:16 AM' },
            { id: 'm3', role: 'user', content: 'Annual enterprise. Thanks.', time: '08:16 AM' }
        ]
    },
    {
        id: '4',
        user: 'user_7f2a1',
        preview: "My account is locked and I can't reset the password",
        aiSummary: 'User reported being locked out of their account and unable to receive the reset password email. The agent guided them to check spam folders and is awaiting a response.',
        status: 'open',
        confidence: 0.61,
        timestamp: '2 hrs ago',
        duration: '4m 38s',
        messages: [
            { id: 'm1', role: 'user', content: 'I am locked out of my account. Too many failed login attempts.', time: '07:30 AM' },
            { id: 'm2', role: 'agent', content: 'I can help you regain access. To protect your account, a password reset link has been automatically sent to your registered email address. Please click that link to unlock your account.', time: '07:31 AM' },
            { id: 'm3', role: 'user', content: 'I didn\'t get any email.', time: '07:33 AM' },
            { id: 'm4', role: 'agent', content: 'Sometimes notifications can be delayed or routed to spam. Please check your spam or junk folders. If it doesn\'t arrive within 5 minutes, let me know and I will manually trigger another one.', time: '07:34 AM' }
        ]
    }
];

const statusConfig: Record<string, { icon: typeof CheckCircle; label: string; textCls: string; dot: string }> = {
    resolved: { icon: CheckCircle, label: 'Resolved', textCls: 'text-emerald-500', dot: 'bg-emerald-500' },
    escalated: { icon: XCircle, label: 'Escalated', textCls: 'text-rose-500', dot: 'bg-rose-500' },
    open: { icon: Clock, label: 'Open', textCls: 'text-amber-500', dot: 'bg-amber-500' },
};

export default function ChatLogsPage() {
    const [filter, setFilter] = useState<string>('all');
    const [searchQuery, setSearchQuery] = useState('');
    const [selectedId, setSelectedId] = useState<string | null>(null);

    const filtered = mockLogs.filter((l) => {
        if (filter !== 'all' && l.status !== filter) return false;
        if (searchQuery && !l.preview.toLowerCase().includes(searchQuery.toLowerCase()) && !l.user.toLowerCase().includes(searchQuery.toLowerCase())) return false;
        return true;
    });

    const selectedLog = mockLogs.find(l => l.id === selectedId);

    return (
        <div className="flex flex-col h-screen bg-base overflow-hidden">
            <TopBar title="Chat Logs" subtitle="Review past conversations" />
            
            <div className="flex-1 flex overflow-hidden">
                {/* Master List View */}
                <div className={`flex flex-col w-full md:w-[400px] border-r border-ghost bg-base/50 ${selectedId ? 'hidden md:flex' : 'flex'}`}>
                    {/* Filters & Search */}
                    <div className="p-4 border-b border-ghost space-y-4 shrink-0">
                        <div className="flex items-center gap-2.5 px-3 py-2 border border-ghost rounded-xl bg-surface focus-within:border-subtle transition-colors shadow-sm w-full">
                            <Search size={16} className="text-muted" />
                            <input 
                                type="text" 
                                placeholder="Search conversations..." 
                                value={searchQuery}
                                onChange={(e) => setSearchQuery(e.target.value)}
                                className="flex-1 border-none outline-none bg-transparent text-[13px] text-foreground placeholder:text-muted" 
                            />
                        </div>
                        <div className="flex items-center gap-2 overflow-x-auto pb-1 scrollbar-hide">
                            <Filter size={14} className="text-muted shrink-0 mr-1" />
                            {['all', 'resolved', 'escalated', 'open'].map((f) => (
                                <button
                                    key={f}
                                    onClick={() => setFilter(f)}
                                    className={`px-3 py-1.5 text-[12px] font-medium capitalize transition-colors rounded-lg whitespace-nowrap border shrink-0 ${
                                        filter === f 
                                            ? 'border-ghost bg-surface text-foreground shadow-sm' 
                                            : 'border-transparent text-muted hover:text-foreground hover:bg-surface-hover/50'
                                    }`}
                                >
                                    {f}
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* Log List */}
                    <div className="flex-1 overflow-y-auto">
                        <div className="divide-y divide-ghost/50">
                            {filtered.length === 0 ? (
                                <div className="p-8 text-center text-muted text-[13px]">No conversations found.</div>
                            ) : (
                                filtered.map((log) => {
                                    const StatusIcon = statusConfig[log.status]?.icon || CheckCircle;
                                    const isSelected = selectedId === log.id;
                                    
                                    return (
                                        <button
                                            key={log.id}
                                            onClick={() => setSelectedId(log.id)}
                                            className={`w-full text-left p-4 transition-colors relative cursor-pointer block ${
                                                isSelected ? 'bg-surface border-l-2 border-l-foreground' : 'hover:bg-surface-hover/30 border-l-2 border-l-transparent'
                                            }`}
                                        >
                                            <div className="flex justify-between items-start mb-1.5 gap-4">
                                                <div className="flex items-center gap-2">
                                                    <span className={`w-2 h-2 rounded-full ${statusConfig[log.status]?.dot}`} />
                                                    <span className="text-[12px] font-mono font-medium text-foreground">{log.user}</span>
                                                </div>
                                                <span className="text-[11px] text-muted whitespace-nowrap">{log.timestamp}</span>
                                            </div>
                                            <p className={`text-[13px] leading-relaxed line-clamp-2 ${isSelected ? 'text-foreground font-medium' : 'text-muted'}`}>
                                                {log.preview}
                                            </p>
                                        </button>
                                    );
                                })
                            )}
                        </div>
                    </div>
                </div>

                {/* Detail View */}
                <div className={`flex-1 flex flex-col bg-base relative ${!selectedId ? 'hidden md:flex' : 'flex'}`}>
                    {selectedLog ? (
                        <>
                            {/* Detail Header */}
                            <div className="h-[70px] shrink-0 border-b border-ghost px-6 flex items-center justify-between bg-surface/30 backdrop-blur-md">
                                <div className="flex items-center gap-4">
                                    <button 
                                        onClick={() => setSelectedId(null)} 
                                        className="md:hidden p-2 -ml-2 text-muted hover:text-foreground rounded-lg"
                                    >
                                        <ArrowLeft size={18} />
                                    </button>
                                    <div>
                                        <h2 className="text-[14px] font-medium text-foreground font-mono">{selectedLog.user}</h2>
                                        <div className="flex items-center gap-3 mt-1 text-[11px] text-muted">
                                            <span className="flex items-center gap-1">
                                                <Clock size={12} /> {selectedLog.duration}
                                            </span>
                                            <span>•</span>
                                            <span className={`font-medium ${statusConfig[selectedLog.status]?.textCls}`}>
                                                {statusConfig[selectedLog.status]?.label}
                                            </span>
                                            <span>•</span>
                                            <span className="font-mono">{(selectedLog.confidence * 100).toFixed(0)}% Conf</span>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Detail Content (Scrollable) */}
                            <div className="flex-1 overflow-y-auto p-4 md:p-8 space-y-8">
                                
                                {/* AI Summary Card */}
                                <div className="bg-surface/50 border border-ghost rounded-xl p-5 max-w-3xl">
                                    <div className="flex items-center gap-2 mb-3">
                                        <Sparkles size={16} className="text-foreground" />
                                        <h3 className="text-[13px] font-semibold tracking-tight text-foreground uppercase">AI Summary</h3>
                                    </div>
                                    <p className="text-[13px] leading-relaxed text-muted">
                                        {selectedLog.aiSummary}
                                    </p>
                                </div>

                                {/* Transcript */}
                                <div className="max-w-3xl space-y-6">
                                    <h3 className="text-[11px] font-bold tracking-widest text-muted uppercase border-b border-ghost/50 pb-2 mb-4">Transcript</h3>
                                    
                                    {selectedLog.messages.map((msg) => (
                                        <div key={msg.id} className={`flex gap-4 ${msg.role === 'agent' ? 'justify-start' : 'justify-end'}`}>
                                            {msg.role === 'agent' && (
                                                <div className="w-8 h-8 rounded-lg bg-surface border border-ghost flex items-center justify-center shrink-0">
                                                    <Bot size={16} className="text-foreground" />
                                                </div>
                                            )}
                                            
                                            <div className="flex flex-col gap-1 max-w-[80%]">
                                                <div className={`flex items-center gap-2 ${msg.role === 'agent' ? 'justify-start' : 'justify-end'}`}>
                                                    <span className="text-[11px] font-medium text-foreground">{msg.role === 'agent' ? 'AI Agent' : 'User'}</span>
                                                    <span className="text-[10px] text-muted">{msg.time}</span>
                                                </div>
                                                <div 
                                                    className={`px-4 py-3 text-[13px] leading-relaxed whitespace-pre-wrap ${
                                                        msg.role === 'agent' 
                                                            ? 'bg-surface border border-ghost rounded-2xl rounded-tl-sm text-foreground' 
                                                            : 'bg-foreground border border-foreground text-base rounded-2xl rounded-tr-sm'
                                                    }`}
                                                >
                                                    {msg.content}
                                                </div>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        </>
                    ) : (
                        <div className="flex-1 flex flex-col items-center justify-center text-muted">
                            <MessageSquare size={32} className="mb-4 opacity-50" strokeWidth={1.5} />
                            <p className="text-[14px] font-medium text-foreground">Select a conversation</p>
                            <p className="text-[13px] mt-1">Review full transcripts and AI performance</p>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
