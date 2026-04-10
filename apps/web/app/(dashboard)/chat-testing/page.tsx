'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import { useAuth } from '@clerk/nextjs';
import { Send, FileText, ChevronDown, PanelLeft, Settings2, Plus, Sparkles, CornerDownLeft } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface Citation {
    title: string;
    content_preview: string;
    relevance_score: number;
}

interface Message {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    confidence?: number;
    confidenceAction?: string;
    confidenceFactors?: Record<string, number>;
    confidenceReasoning?: string;
    citations?: Citation[];
    followUp?: string | null;
    isStreaming?: boolean;
    statusText?: string;
}

const DEMO_QUESTIONS = [
    "What's my burn rate",
    "What's my runway",
    "What is my spending on Software",
    "Find a receipt for last month"
];

// ── Thinking Animation Component ──
function ThinkingDots({ statusText }: { statusText?: string }) {
    return (
        <div className="flex items-center gap-3 px-4 py-3 rounded-lg bg-surface border border-ghost w-fit">
            <div className="flex items-center gap-1">
                <span className="w-1.5 h-1.5 bg-muted rounded-full animate-[bounce_1.4s_ease-in-out_0s_infinite]" />
                <span className="w-1.5 h-1.5 bg-muted rounded-full animate-[bounce_1.4s_ease-in-out_0.2s_infinite]" />
                <span className="w-1.5 h-1.5 bg-muted rounded-full animate-[bounce_1.4s_ease-in-out_0.4s_infinite]" />
            </div>
            <span className="text-[12px] text-muted font-medium tracking-wide">
                {statusText || 'Thinking'}
            </span>
        </div>
    );
}

export default function ChatTestingPage() {
    const { getToken } = useAuth();
    const [messages, setMessages] = useState<Message[]>([]);
    const [input, setInput] = useState('');
    const [loading, setLoading] = useState(false);
    const [conversationId, setConversationId] = useState<string | null>(null);
    const [expandedTrace, setExpandedTrace] = useState<string | null>(null);
    const [streamStatus, setStreamStatus] = useState<string>('');
    const [innerSidebarOpen, setInnerSidebarOpen] = useState(true);
    const bottomRef = useRef<HTMLDivElement>(null);

    // Mock history state (UI visual only for now)
    const [history] = useState([
        { id: 'h1', title: 'API Integration Setup', date: 'Today' },
        { id: 'h2', title: 'Refund Policy Query', date: 'Yesterday' },
        { id: 'h3', title: 'Subscription pricing', date: 'Previous 7 Days' },
    ]);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages, streamStatus]);

    const handleSend = useCallback((textToSend: string) => {
        if (!textToSend.trim() || loading) return;
        const userMsg: Message = { id: Date.now().toString(), role: 'user', content: textToSend };
        setMessages((prev) => [...prev, userMsg]);
        setInput('');
        setLoading(true);
        setStreamStatus('Connecting...');

        const assistantId = (Date.now() + 1).toString();
        setMessages((prev) => [
            ...prev,
            { id: assistantId, role: 'assistant', content: '', isStreaming: true, statusText: 'Connecting...' },
        ]);

        const fetchStream = async () => {
            try {
                const token = await getToken();
                const res = await fetch(`${API_URL}/api/v1/chat/stream`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        Authorization: `Bearer ${token}`,
                    },
                    body: JSON.stringify({
                        message: textToSend,
                        conversation_id: conversationId,
                    }),
                });

                if (!res.ok) {
                    const err = await res.json().catch(() => ({ detail: 'Unknown error' }));
                    setMessages((prev) =>
                        prev.map((m) =>
                            m.id === assistantId
                                ? { ...m, content: `Error: ${err.detail || 'Failed to get response'}`, isStreaming: false, confidence: 0 }
                                : m
                        )
                    );
                    setLoading(false);
                    setStreamStatus('');
                    return;
                }

                // Parse SSE stream
                const reader = res.body?.getReader();
                const decoder = new TextDecoder();
                if (!reader) throw new Error('No response body');

                let buffer = '';
                while (true) {
                    const { done, value } = await reader.read();
                    if (done) break;

                    buffer += decoder.decode(value, { stream: true });
                    const events = buffer.split('\n\n');
                    buffer = events.pop() || '';

                    for (const eventStr of events) {
                        if (!eventStr.trim()) continue;
                        const lines = eventStr.split('\n');
                        let eventType = '';
                        let eventData = '';
                        for (const line of lines) {
                            if (line.startsWith('event: ')) eventType = line.slice(7);
                            else if (line.startsWith('data: ')) eventData = line.slice(6);
                        }
                        if (!eventType || !eventData) continue;
                        try {
                            const data = JSON.parse(eventData);
                            switch (eventType) {
                                case 'status':
                                    setStreamStatus(data.text);
                                    setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, statusText: data.text } : m));
                                    break;
                                case 'token':
                                    setStreamStatus('');
                                    setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, content: m.content + data.text, statusText: undefined } : m));
                                    break;
                                case 'metadata':
                                    if (data.conversation_id) setConversationId(data.conversation_id);
                                    setMessages((prev) => prev.map((m) =>
                                        m.id === assistantId ? { ...m, isStreaming: false, confidence: data.confidence_score, confidenceAction: data.confidence_action, confidenceFactors: data.confidence_factors, confidenceReasoning: data.confidence_reasoning, citations: data.citations } : m
                                    ));
                                    break;
                                case 'error':
                                    setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, content: m.content || `Error: ${data.message}`, isStreaming: false, confidence: 0 } : m));
                                    break;
                            }
                        } catch {
                            // Skip malformed JSON
                        }
                    }
                }
            } catch {
                setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, content: 'Network error — is the API running on port 8000?', isStreaming: false, confidence: 0 } : m));
            }
            setLoading(false);
            setStreamStatus('');
        };

        fetchStream();
    }, [loading, conversationId, getToken]);

    const resetChat = () => {
        setMessages([]);
        setConversationId(null);
        setExpandedTrace(null);
        setStreamStatus('');
        setInput('');
    };

    const getConfidenceColor = (score: number) => {
        if (score >= 0.65) return 'text-emerald-500 bg-emerald-500/10';
        if (score >= 0.35) return 'text-amber-500 bg-amber-500/10';
        return 'text-red-500 bg-red-500/10';
    };

    return (
        <div className="flex flex-col h-screen bg-base overflow-hidden">
            <TopBar title="" subtitle="" hideSearch />
            
            <div className="flex-1 px-4 md:px-8 pb-8 pt-6 w-full max-w-7xl mx-auto flex overflow-hidden">
                {/* Midday "Box" Design */}
                <div className="flex-1 flex overflow-hidden rounded-xl border border-ghost bg-surface/50 shadow-sm relative">
                    
                    {/* Inner Collapsible Sidebar for History */}
                    <div 
                        className={`flex flex-col border-r border-ghost bg-base transition-all duration-300 ease-in-out z-10 shrink-0 w-64 
                            ${innerSidebarOpen ? 'ml-0' : '-ml-64'}`}
                    >
                        <div className="p-4 flex items-center justify-between border-b border-ghost h-[56px] shrink-0">
                            <span className="text-[13px] font-medium text-foreground">Chat History</span>
                            <button onClick={resetChat} className="p-1.5 hover:bg-surface rounded-md text-muted hover:text-foreground transition-colors" title="New Chat">
                                <Plus size={16} />
                            </button>
                        </div>
                        <div className="flex-1 overflow-y-auto p-3 space-y-1">
                            <span className="block px-2 py-1 text-[11px] font-medium text-muted uppercase tracking-wider mb-1 mt-2">Recent</span>
                            {history.map(item => (
                                <button key={item.id} className="w-full text-left px-3 py-2 text-[13px] text-muted hover:text-foreground hover:bg-surface rounded-lg truncate transition-colors">
                                    {item.title}
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* Main Chat Interface */}
                    <div className="flex-1 flex flex-col relative h-full bg-surface-hover/20">
                        {/* Inner Top Bar */}
                        <div className="h-[56px] px-4 flex items-center border-b border-ghost shadow-sm shrink-0 bg-base z-10 relative">
                            <div className="flex items-center gap-3">
                                <button 
                                    onClick={() => setInnerSidebarOpen(!innerSidebarOpen)} 
                                    className="p-1.5 focus:outline-none hover:bg-surface-hover rounded-md text-muted hover:text-foreground transition-colors"
                                    title="Toggle History"
                                >
                                    <PanelLeft size={18} strokeWidth={1.5} />
                                </button>
                                <div className="flex items-center gap-2 px-3 py-1.5 rounded-md bg-surface border border-ghost">
                                    <Sparkles size={14} className="text-foreground" />
                                    <span className="text-[13px] font-medium text-foreground">Assistant</span>
                                </div>
                            </div>
                            <div className="ml-auto flex items-center gap-2">
                                <button className="p-1.5 text-muted hover:text-foreground hover:bg-surface-hover rounded-md transition-colors" title="Settings">
                                    <Settings2 size={16} />
                                </button>
                            </div>
                        </div>

                        {/* Chat Messages */}
                        <div className="flex-1 overflow-y-auto px-6 py-6 pb-32">
                            <div className="max-w-3xl mx-auto space-y-6">
                                {messages.length === 0 ? (
                                    <div className="flex flex-col items-center justify-center pt-20 pb-10 text-center animate-in fade-in duration-500 ease-out fill-mode-forwards">
                                        <div className="w-12 h-12 rounded-xl flex items-center justify-center mb-5 shrink-0 animate-pulse">
                                            <Sparkles size={32} className="text-foreground opacity-90" strokeWidth={1} />
                                        </div>
                                        <h2 className="text-xl md:text-[22px] font-medium text-foreground tracking-tight mb-2">Test your RAG pipeline</h2>
                                        <p className="text-[13px] text-muted max-w-sm leading-relaxed">
                                            Upload documents first, then ask questions here. You'll see confidence scores, source citations, and decision traces for each reply.
                                        </p>
                                    </div>
                                ) : (
                                    messages.map((msg) => (
                                        <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                                            <div className="max-w-2xl px-1">
                                                {/* Thinking animation */}
                                                {msg.role === 'assistant' && msg.isStreaming && !msg.content && (
                                                    <ThinkingDots statusText={msg.statusText} />
                                                )}

                                                {/* Message content */}
                                                {(msg.content || !msg.isStreaming) && (
                                                    <div
                                                        className={`px-5 py-3.5 rounded-2xl text-[14px] leading-relaxed whitespace-pre-wrap shadow-sm ${msg.role === 'user'
                                                            ? 'bg-foreground text-base rounded-br-sm border border-transparent'
                                                            : 'bg-surface text-foreground border border-ghost rounded-bl-sm'
                                                            }`}
                                                    >
                                                        {msg.content}
                                                        {msg.isStreaming && msg.content && (
                                                            <span className="inline-block w-1.5 h-4 bg-muted ml-1 duration-800 animate-pulse align-text-bottom" />
                                                        )}
                                                    </div>
                                                )}

                                                {/* Assistant Metadata (Confidence, Citations) */}
                                                <div className="clear-both" />
                                                {msg.role === 'assistant' && !msg.isStreaming && msg.confidence !== undefined && (
                                                    <div className="mt-3 space-y-2 max-w-xl">
                                                        <div className="flex items-center gap-3 px-1">
                                                            <span className={`text-[10px] font-medium px-2 py-0.5 rounded-xl ${getConfidenceColor(msg.confidence)} border border-ghost/20`}>
                                                                {msg.confidenceAction === 'answer' ? '✓' : msg.confidenceAction === 'clarify' ? '?' : '✗'} {' '}
                                                                {(msg.confidence * 100).toFixed(0)}% confidence
                                                            </span>
                                                        </div>

                                                        {msg.citations && msg.citations.length > 0 && (
                                                            <div className="space-y-1.5 pt-1 px-1">
                                                                {msg.citations.map((citation, i) => (
                                                                    <div key={i} className="flex items-start gap-3 px-3.5 py-3 bg-surface/50 rounded-xl border border-ghost group cursor-pointer hover:border-subtle transition-colors">
                                                                        <FileText size={14} className="text-muted mt-0.5 shrink-0" />
                                                                        <div className="min-w-0 flex-1">
                                                                            <div className="flex items-center gap-2 mb-1">
                                                                                <span className="text-[13px] font-medium text-foreground truncate">{citation.title}</span>
                                                                                <span className="text-[10px] text-muted shrink-0 font-mono">
                                                                                    {(citation.relevance_score * 100).toFixed(0)}% match
                                                                                </span>
                                                                            </div>
                                                                            <p className="text-[12px] text-muted line-clamp-2 leading-relaxed">{citation.content_preview}</p>
                                                                        </div>
                                                                    </div>
                                                                ))}
                                                            </div>
                                                        )}

                                                        {msg.confidenceFactors && (
                                                            <button
                                                                onClick={() => setExpandedTrace(expandedTrace === msg.id ? null : msg.id)}
                                                                className="flex items-center gap-1.5 px-1 mt-2 text-[11px] font-medium text-muted hover:text-foreground transition-colors"
                                                            >
                                                                <ChevronDown size={12} className={`transition-transform duration-200 ${expandedTrace === msg.id ? 'rotate-180' : ''}`} />
                                                                Decision trace
                                                            </button>
                                                        )}

                                                        {expandedTrace === msg.id && msg.confidenceFactors && (
                                                            <div className="px-4 py-3.5 mt-2 bg-surface/30 rounded-xl border border-ghost space-y-3 relative overflow-hidden">
                                                                <div className="absolute left-0 top-0 w-1 h-full bg-border-ghost" />
                                                                <p className="text-[12px] text-muted leading-relaxed">{msg.confidenceReasoning}</p>
                                                                <div className="grid grid-cols-2 gap-x-6 gap-y-2 pt-3 border-t border-ghost/50">
                                                                    {Object.entries(msg.confidenceFactors).map(([key, value]) => (
                                                                        <div key={key} className="flex justify-between items-center text-[11px] border-b border-ghost/30 pb-1 mr-2">
                                                                            <span className="text-muted capitalize">{key.replace('_', ' ')}</span>
                                                                            <span className="font-mono text-foreground font-medium">{(value * 100).toFixed(0)}%</span>
                                                                        </div>
                                                                    ))}
                                                                </div>
                                                            </div>
                                                        )}
                                                    </div>
                                                )}
                                            </div>
                                        </div>
                                    ))
                                )}
                                <div ref={bottomRef} className="h-4" />
                            </div>
                        </div>

                        {/* Input Area (Seamless edge-to-edge Midday Style) */}
                        <div className="shrink-0 bg-surface flex flex-col justify-end">
                            {/* Demo Questions Chips - edge to edge with padding */}
                            <div className="flex items-center gap-2 overflow-x-auto px-6 pb-4 scrollbar-hide shrink-0 relative z-20">
                                {messages.length === 0 && DEMO_QUESTIONS.map((q, idx) => (
                                    <button 
                                        key={idx}
                                        onClick={() => handleSend(q)}
                                        className="px-3.5 py-1.5 text-[12px] whitespace-nowrap bg-surface/50 border border-ghost hover:border-subtle hover:bg-surface text-muted hover:text-foreground rounded-full transition-all duration-200"
                                    >
                                        {q}
                                    </button>
                                ))}
                            </div>
                            
                            <div className="relative border-t border-ghost bg-surface flex items-center h-[56px] w-full shadow-sm">
                                <div className="pl-6 pr-3 text-foreground flex shrink-0 items-center justify-center">
                                    <Sparkles size={18} strokeWidth={1} />
                                </div>
                                <input
                                    type="text"
                                    placeholder="Ask Midday a question..."
                                    value={input}
                                    onChange={(e) => setInput(e.target.value)}
                                    onKeyDown={(e) => {
                                        if (e.key === 'Enter' && !e.shiftKey) {
                                            e.preventDefault();
                                            handleSend(input);
                                        }
                                    }}
                                    className="flex-1 w-full bg-transparent border-none text-[14px] text-foreground placeholder:text-muted focus:outline-none focus:ring-0 py-4 h-full"
                                    disabled={loading}
                                />
                                <button
                                    onClick={() => handleSend(input)}
                                    disabled={!input.trim() || loading}
                                    className="pr-6 pl-3 h-full flex items-center gap-2 text-[12px] font-medium text-muted hover:text-foreground disabled:opacity-40 transition-colors"
                                >
                                    Submit
                                    <div className="bg-surface/50 border border-ghost p-1 rounded-md shadow-sm">
                                        <CornerDownLeft size={10} strokeWidth={2.5}/>
                                    </div>
                                </button>
                            </div>
                        </div>
                    </div>

                </div>
            </div>
        </div>
    );
}
