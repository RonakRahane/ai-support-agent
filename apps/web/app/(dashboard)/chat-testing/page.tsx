'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import { useAuth } from '@clerk/nextjs';
import { Send, RefreshCw, FileText, ChevronDown } from 'lucide-react';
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

// ── Thinking Animation Component ──
function ThinkingDots({ statusText }: { statusText?: string }) {
    return (
        <div className="flex items-center gap-3 px-4 py-3 rounded-sm bg-surface border border-ghost">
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
    const bottomRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages, streamStatus]);

    const sendMessage = useCallback(async () => {
        if (!input.trim() || loading) return;

        const userMsg: Message = { id: Date.now().toString(), role: 'user', content: input };
        setMessages((prev) => [...prev, userMsg]);
        const currentInput = input;
        setInput('');
        setLoading(true);
        setStreamStatus('Connecting...');

        const assistantId = (Date.now() + 1).toString();

        // Add placeholder assistant message for streaming
        setMessages((prev) => [
            ...prev,
            {
                id: assistantId,
                role: 'assistant',
                content: '',
                isStreaming: true,
                statusText: 'Connecting...',
            },
        ]);

        try {
            const token = await getToken();
            const res = await fetch(`${API_URL}/api/v1/chat/stream`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({
                    message: currentInput,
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

            // ── Parse SSE stream ──
            const reader = res.body?.getReader();
            const decoder = new TextDecoder();

            if (!reader) {
                throw new Error('No response body');
            }

            let buffer = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });

                // Process complete events (separated by \n\n)
                const events = buffer.split('\n\n');
                buffer = events.pop() || ''; // Keep incomplete event in buffer

                for (const eventStr of events) {
                    if (!eventStr.trim()) continue;

                    const lines = eventStr.split('\n');
                    let eventType = '';
                    let eventData = '';

                    for (const line of lines) {
                        if (line.startsWith('event: ')) {
                            eventType = line.slice(7);
                        } else if (line.startsWith('data: ')) {
                            eventData = line.slice(6);
                        }
                    }

                    if (!eventType || !eventData) continue;

                    try {
                        const data = JSON.parse(eventData);

                        switch (eventType) {
                            case 'status':
                                setStreamStatus(data.text);
                                setMessages((prev) =>
                                    prev.map((m) =>
                                        m.id === assistantId
                                            ? { ...m, statusText: data.text }
                                            : m
                                    )
                                );
                                break;

                            case 'token':
                                setStreamStatus('');
                                setMessages((prev) =>
                                    prev.map((m) =>
                                        m.id === assistantId
                                            ? {
                                                ...m,
                                                content: m.content + data.text,
                                                statusText: undefined,
                                            }
                                            : m
                                    )
                                );
                                break;

                            case 'metadata':
                                if (data.conversation_id) {
                                    setConversationId(data.conversation_id);
                                }
                                setMessages((prev) =>
                                    prev.map((m) =>
                                        m.id === assistantId
                                            ? {
                                                ...m,
                                                isStreaming: false,
                                                confidence: data.confidence_score,
                                                confidenceAction: data.confidence_action,
                                                confidenceFactors: data.confidence_factors,
                                                confidenceReasoning: data.confidence_reasoning,
                                                citations: data.citations,
                                                faithfulness_verdict: data.faithfulness_verdict,
                                            }
                                            : m
                                    )
                                );
                                break;

                            case 'done':
                                break;

                            case 'error':
                                setMessages((prev) =>
                                    prev.map((m) =>
                                        m.id === assistantId
                                            ? {
                                                ...m,
                                                content: m.content || `Error: ${data.message}`,
                                                isStreaming: false,
                                                confidence: 0,
                                            }
                                            : m
                                    )
                                );
                                break;
                        }
                    } catch {
                        // Skip malformed JSON
                    }
                }
            }
        } catch {
            setMessages((prev) =>
                prev.map((m) =>
                    m.id === assistantId
                        ? {
                            ...m,
                            content: 'Network error — is the API running on port 8000?',
                            isStreaming: false,
                            confidence: 0,
                        }
                        : m
                )
            );
        }

        setLoading(false);
        setStreamStatus('');
    }, [input, loading, conversationId, getToken]);

    const resetChat = () => {
        setMessages([]);
        setConversationId(null);
        setExpandedTrace(null);
        setStreamStatus('');
    };

    const getConfidenceColor = (score: number) => {
        if (score >= 0.65) return 'text-emerald-500 bg-emerald-500/10';
        if (score >= 0.35) return 'text-amber-500 bg-amber-500/10';
        return 'text-red-500 bg-red-500/10';
    };

    return (
        <>
            <TopBar title="" subtitle="" />

            <div className="flex flex-col flex-1 px-8 pb-12 pt-6 max-w-4xl mx-auto w-full h-full">
                {/* Midday Header */}
                <div className="flex items-start justify-between mb-6 pt-2 shrink-0">
                    <div>
                        <h1 className="text-[32px] text-foreground font-serif tracking-tight leading-tight">
                            Chat Testing
                        </h1>
                        <p className="text-[13px] text-muted mt-1 font-medium">Test your RAG pipeline with real document retrieval.</p>
                    </div>
                    <button
                        onClick={resetChat}
                        className="flex items-center gap-1.5 px-4 py-2 text-[13px] font-medium text-foreground bg-surface border border-ghost rounded-sm hover:bg-surface-hover transition-colors shadow-sm"
                    >
                        <RefreshCw size={14} />
                        New chat
                    </button>
                </div>

                <div className="flex-1 flex flex-col bg-surface border border-ghost rounded-sm overflow-hidden shadow-sm min-h-0">
                    <div className="flex-1 overflow-y-auto px-6 py-6 space-y-6">
                        {messages.length === 0 && (
                            <div className="flex-1 flex flex-col items-center justify-center h-full text-center">
                                <div className="w-12 h-12 rounded-full bg-surface-hover flex items-center justify-center mb-4 border border-ghost">
                                    <Send size={18} className="text-muted" />
                                </div>
                                <p className="text-[14px] font-medium text-foreground mb-1 tracking-tight">Test your RAG pipeline</p>
                                <p className="text-[13px] text-muted max-w-sm leading-relaxed">
                                    Upload documents first, then ask questions here. You&apos;ll see confidence scores, source citations, and decision traces for each reply.
                                </p>
                            </div>
                        )}

                        {messages.map((msg) => (
                            <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                                <div className="max-w-xl">
                                    {/* Thinking animation */}
                                    {msg.role === 'assistant' && msg.isStreaming && !msg.content && (
                                        <ThinkingDots statusText={msg.statusText} />
                                    )}

                                    {/* Message content */}
                                    {(msg.content || !msg.isStreaming) && (
                                        <div
                                            className={`px-4 py-3 rounded-sm text-[13px] leading-relaxed whitespace-pre-wrap ${msg.role === 'user'
                                                ? 'bg-button text-button-text rounded-br-sm'
                                                : 'bg-base text-foreground border border-ghost rounded-bl-sm'
                                                }`}
                                        >
                                            {msg.content}
                                            {msg.isStreaming && msg.content && (
                                                <span className="inline-block w-0.5 h-4 bg-muted ml-0.5 animate-pulse align-text-bottom" />
                                            )}
                                        </div>
                                    )}

                                    {msg.role === 'assistant' && !msg.isStreaming && msg.confidence !== undefined && (
                                        <div className="mt-3 space-y-2">
                                            {/* Confidence badge */}
                                            <div className="flex items-center gap-3 px-1">
                                                <span className={`text-[10px] font-medium px-2 py-0.5 rounded-sm ${getConfidenceColor(msg.confidence)}`}>
                                                    {msg.confidenceAction === 'answer' ? '✓' : msg.confidenceAction === 'clarify' ? '?' : '✗'} {' '}
                                                    {(msg.confidence * 100).toFixed(0)}% confidence
                                                </span>
                                            </div>

                                            {/* Sources */}
                                            {msg.citations && msg.citations.length > 0 && (
                                                <div className="space-y-1.5 pt-1 px-1">
                                                    {msg.citations.map((citation, i) => (
                                                        <div key={i} className="flex items-start gap-2.5 px-3 py-2.5 bg-base rounded-sm border border-ghost group cursor-pointer hover:border-subtle transition-colors">
                                                            <FileText size={13} className="text-muted mt-0.5 shrink-0" />
                                                            <div className="min-w-0 flex-1">
                                                                <div className="flex items-center gap-2 mb-0.5">
                                                                    <span className="text-[12px] font-medium text-foreground truncate">{citation.title}</span>
                                                                    <span className="text-[10px] text-muted shrink-0 font-mono">
                                                                        {(citation.relevance_score * 100).toFixed(0)}% match
                                                                    </span>
                                                                </div>
                                                                <p className="text-[11px] text-muted line-clamp-2 leading-relaxed">{citation.content_preview}</p>
                                                            </div>
                                                        </div>
                                                    ))}
                                                </div>
                                            )}

                                            {/* Decision Trace */}
                                            {msg.confidenceFactors && (
                                                <button
                                                    onClick={() => setExpandedTrace(expandedTrace === msg.id ? null : msg.id)}
                                                    className="flex items-center gap-1.5 px-1 mt-2 text-[11px] font-medium text-muted hover:text-foreground transition-colors"
                                                >
                                                    <ChevronDown size={12} className={`transition-transform ${expandedTrace === msg.id ? 'rotate-180' : ''}`} />
                                                    Decision trace
                                                </button>
                                            )}

                                            {expandedTrace === msg.id && msg.confidenceFactors && (
                                                <div className="px-3.5 py-3 mt-1.5 bg-base rounded-sm border border-ghost space-y-2.5 relative overflow-hidden">
                                                    <div className="absolute left-0 top-0 w-1 h-full bg-foreground/10" />
                                                    <p className="text-[11px] text-muted italic leading-relaxed">{msg.confidenceReasoning}</p>
                                                    <div className="grid grid-cols-2 gap-x-6 gap-y-1.5 pt-2 border-t border-ghost">
                                                        {Object.entries(msg.confidenceFactors).map(([key, value]) => (
                                                            <div key={key} className="flex justify-between items-center text-[11px]">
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
                        ))}

                        <div ref={bottomRef} className="h-2" />
                    </div>

                    <div className="px-6 py-5 bg-surface border-t border-ghost shrink-0">
                        <div className="flex items-center gap-3">
                            <input
                                type="text"
                                placeholder="Ask a question about your uploaded documents..."
                                value={input}
                                onChange={(e) => setInput(e.target.value)}
                                onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && sendMessage()}
                                className="flex-1 px-4 py-3 border border-ghost rounded-sm bg-base text-[13px] text-foreground outline-none focus:border-subtle focus:bg-surface-hover placeholder:text-muted transition-all"
                                disabled={loading}
                            />
                            <button
                                onClick={sendMessage}
                                className="px-5 py-3 bg-button text-button-text rounded-sm text-[13px] font-medium hover:opacity-90 transition-colors disabled:opacity-40 shadow-sm"
                                disabled={!input.trim() || loading}
                            >
                                <Send size={15} />
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        </>
    );
}
