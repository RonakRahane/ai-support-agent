'use client';

import { useState, useRef, useEffect } from 'react';
import { Send, RefreshCw } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

interface Message {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    confidence?: number;
    sources?: string[];
}

export default function ChatTestingPage() {
    const [messages, setMessages] = useState<Message[]>([]);
    const [input, setInput] = useState('');
    const bottomRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    const sendMessage = () => {
        if (!input.trim()) return;
        const userMsg: Message = { id: Date.now().toString(), role: 'user', content: input };
        setMessages((prev) => [...prev, userMsg]);
        setInput('');

        setTimeout(() => {
            const aiMsg: Message = {
                id: (Date.now() + 1).toString(),
                role: 'assistant',
                content: 'This is a simulated response. Connect your LangGraph backend to get real AI-powered answers with confidence scoring.',
                confidence: 0.87,
                sources: ['product-documentation.pdf', 'faq-responses.docx'],
            };
            setMessages((prev) => [...prev, aiMsg]);
        }, 600);
    };

    return (
        <>
            <TopBar
                title="Chat Testing"
                subtitle="Test your agent in a full-screen debug view."
                actions={
                    <button
                        onClick={() => setMessages([])}
                        className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-stone-600 bg-white border border-stone-200 rounded-lg hover:bg-stone-50 transition-colors"
                    >
                        <RefreshCw size={13} />
                        Clear
                    </button>
                }
            />

            <div className="flex flex-1 overflow-hidden">
                <div className="flex-1 flex flex-col">
                    <div className="flex-1 overflow-y-auto px-8 py-6 space-y-4">
                        {messages.length === 0 && (
                            <div className="flex-1 flex flex-col items-center justify-center pt-24 text-center">
                                <div className="w-12 h-12 rounded-full bg-stone-200 flex items-center justify-center mb-4">
                                    <Send size={20} className="text-stone-400" />
                                </div>
                                <p className="text-sm font-semibold text-stone-700 mb-1">Start a test conversation</p>
                                <p className="text-xs text-stone-400 max-w-xs">
                                    Send a message to test how your agent responds. You&apos;ll see confidence scores and source citations for each reply.
                                </p>
                            </div>
                        )}

                        {messages.map((msg) => (
                            <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                                <div className="max-w-lg">
                                    <div
                                        className={`px-4 py-3 rounded-xl text-[13px] leading-relaxed ${msg.role === 'user'
                                                ? 'bg-stone-900 text-white'
                                                : 'bg-white text-stone-700 border border-stone-200'
                                            }`}
                                    >
                                        {msg.content}
                                    </div>
                                    {msg.role === 'assistant' && msg.confidence !== undefined && (
                                        <div className="mt-1.5 flex items-center gap-3 px-1">
                                            <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${msg.confidence >= 0.8
                                                    ? 'text-emerald-600 bg-emerald-50 ring-1 ring-emerald-200'
                                                    : msg.confidence >= 0.5
                                                        ? 'text-amber-600 bg-amber-50 ring-1 ring-amber-200'
                                                        : 'text-red-600 bg-red-50 ring-1 ring-red-200'
                                                }`}>
                                                Confidence: {(msg.confidence * 100).toFixed(0)}%
                                            </span>
                                            {msg.sources && msg.sources.length > 0 && (
                                                <span className="text-[10px] text-stone-400">
                                                    Sources: {msg.sources.join(', ')}
                                                </span>
                                            )}
                                        </div>
                                    )}
                                </div>
                            </div>
                        ))}
                        <div ref={bottomRef} />
                    </div>

                    <div className="px-8 py-4 bg-white border-t border-stone-200">
                        <div className="flex items-center gap-3 max-w-2xl">
                            <input
                                type="text"
                                placeholder="Type a test message..."
                                value={input}
                                onChange={(e) => setInput(e.target.value)}
                                onKeyDown={(e) => e.key === 'Enter' && sendMessage()}
                                className="flex-1 px-4 py-2.5 border border-stone-200 rounded-lg bg-stone-50 text-[13px] outline-none focus:border-stone-400 focus:ring-2 focus:ring-stone-100 placeholder:text-stone-400 transition-all"
                            />
                            <button
                                onClick={sendMessage}
                                className="px-4 py-2.5 bg-stone-900 text-white rounded-lg text-xs font-semibold hover:bg-stone-800 transition-colors disabled:opacity-40"
                                disabled={!input.trim()}
                            >
                                Send
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        </>
    );
}
