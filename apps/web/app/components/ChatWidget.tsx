'use client';

import { useState, useRef, useEffect } from 'react';
import { Send, Paperclip, Smile, Mic, X, Home, MessageSquare, HelpCircle, Megaphone, Search, ChevronRight, ArrowLeft } from 'lucide-react';

// ─── Types ───────────────────────────────────────────────────
type TabId = 'home' | 'messages' | 'help' | 'news';

interface Message {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    timestamp: string;
}

interface ChatWidgetProps {
    agentName?: string;
    greeting?: string;
    position?: 'fixed' | 'inline';
}

// ─── Mock Data ───────────────────────────────────────────────
const helpCollections = [
    { id: '1', title: 'Getting Started', desc: 'Everything you need to know to get started.', articles: 24 },
    { id: '2', title: 'API Reference', desc: 'Technical documentation for developers.', articles: 31 },
    { id: '3', title: 'Billing & Plans', desc: 'Subscriptions, invoices, and payment methods.', articles: 18 },
    { id: '4', title: 'Troubleshooting', desc: 'Common issues and how to resolve them.', articles: 42 },
    { id: '5', title: 'Account & Security', desc: 'Password resets, 2FA, and permissions.', articles: 15 },
];

const newsItems = [
    { id: '1', title: 'v2.4 Release — Confidence Scoring', desc: 'The agent now shows confidence scores with every response, so you always know how sure it is.', date: 'Feb 24, 2026', tag: 'Product Update' },
    { id: '2', title: 'New: Knowledge Gap Detection', desc: 'Automatically surfaces topics your agent can\'t answer yet. Check the dashboard weekly.', date: 'Feb 20, 2026', tag: 'New Feature' },
    { id: '3', title: 'Policy Engine is Live', desc: 'Configure refund limits, legal blocks, and brand tone enforcement from Settings.', date: 'Feb 15, 2026', tag: 'New Feature' },
    { id: '4', title: 'Maintenance Window — Feb 12', desc: 'Scheduled maintenance from 2:00 AM to 4:00 AM UTC. Expect brief downtime.', date: 'Feb 10, 2026', tag: 'Maintenance' },
];

// ─── Component ───────────────────────────────────────────────
export default function ChatWidget({
    agentName = 'AI Support',
    greeting = 'Hi there 👋\n\nYou are now speaking with AI Support. How can I help?',
    position = 'fixed',
}: ChatWidgetProps) {
    const [open, setOpen] = useState(position === 'inline');
    const [activeTab, setActiveTab] = useState<TabId>('home');
    const [messages, setMessages] = useState<Message[]>([
        { id: '1', role: 'assistant', content: greeting, timestamp: 'Just now' },
    ]);
    const [input, setInput] = useState('');
    const [helpSearch, setHelpSearch] = useState('');
    const bottomRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    const sendMessage = () => {
        if (!input.trim()) return;
        const userMsg: Message = { id: Date.now().toString(), role: 'user', content: input, timestamp: 'Just now' };
        setMessages((prev) => [...prev, userMsg]);
        setInput('');
        setTimeout(() => {
            const aiMsg: Message = {
                id: (Date.now() + 1).toString(),
                role: 'assistant',
                content: "Thanks for reaching out! I'm looking into that for you. This is a demo response — connect the backend for real AI answers.",
                timestamp: 'Just now',
            };
            setMessages((prev) => [...prev, aiMsg]);
        }, 800);
    };

    const widgetClasses = position === 'fixed' ? 'fixed bottom-6 right-6 z-[999]' : '';

    // ─── Bot icon (holographic) ──────
    const BotIcon = ({ size = 28 }: { size?: number }) => (
        <svg width={size} height={size} viewBox="0 0 48 48" fill="none">
            <defs>
                <linearGradient id="holo" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#c4b5fd" />
                    <stop offset="35%" stopColor="#a7f3d0" />
                    <stop offset="65%" stopColor="#e0e7ff" />
                    <stop offset="100%" stopColor="#bbf7d0" />
                </linearGradient>
            </defs>
            <path d="M14 8h20a4 4 0 0 1 4 4v20a0 0 0 0 1 0 0l-10 7a4 4 0 0 1-4.5 0L14 32V12a4 4 0 0 1 4-4z" fill="url(#holo)" />
            <rect x="19" y="22" width="10" height="2.5" rx="1.25" fill="#1a1a2e" />
            <path d="M38 8l1 3 3 1-3 1-1 3-1-3-3-1 3-1 1-3z" fill="white" opacity="0.9" />
        </svg>
    );

    // ─── Circular launcher (Intercom-style) ──────
    const ChatSmileIcon = ({ size = 28 }: { size?: number }) => (
        <svg width={size} height={size} viewBox="0 0 28 28" fill="none">
            <rect x="4" y="4" width="20" height="18" rx="4" fill="#1a1a2e" />
            <path d="M9.5 14.5C9.5 14.5 11.5 17.5 14 17.5C16.5 17.5 18.5 14.5 18.5 14.5" stroke="white" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
    );

    if (!open && position === 'fixed') {
        return (
            <div className={widgetClasses}>
                <button
                    onClick={() => setOpen(true)}
                    className="flex items-center justify-center transition-all duration-200 hover:scale-110"
                    style={{
                        width: 60, height: 60, borderRadius: '50%', background: '#ffffff',
                        boxShadow: '0 4px 24px rgba(0,0,0,0.18), 0 1px 4px rgba(0,0,0,0.08)',
                    }}
                >
                    <ChatSmileIcon size={32} />
                </button>
            </div>
        );
    }

    // ─── Tab content renderers ──────
    const tabs: { id: TabId; label: string; icon: typeof Home }[] = [
        { id: 'home', label: 'Home', icon: Home },
        { id: 'messages', label: 'Messages', icon: MessageSquare },
        { id: 'help', label: 'Help', icon: HelpCircle },
        { id: 'news', label: 'News', icon: Megaphone },
    ];

    const filteredHelp = helpCollections.filter((c) =>
        c.title.toLowerCase().includes(helpSearch.toLowerCase()) ||
        c.desc.toLowerCase().includes(helpSearch.toLowerCase())
    );

    return (
        <div className={widgetClasses} style={position === 'fixed' ? { width: 380 } : { width: '100%', maxWidth: 380 }}>
            <div
                className="flex flex-col overflow-hidden shadow-2xl"
                style={{ height: position === 'fixed' ? 600 : 580, borderRadius: 16, background: '#1a1a2e' }}
            >
                {/* ═══ HOME TAB ═══ */}
                {activeTab === 'home' && (
                    <>
                        {/* Header with close */}
                        <div className="shrink-0 flex items-center justify-between px-5 pt-5 pb-0">
                            <div className="w-8 h-8 flex items-center justify-center" style={{ borderRadius: 8, background: '#1c1c1c' }}>
                                <BotIcon size={24} />
                            </div>
                            {position === 'fixed' && (
                                <button onClick={() => setOpen(false)} className="p-1 text-stone-500 hover:text-white transition-colors">
                                    <X size={18} />
                                </button>
                            )}
                        </div>

                        {/* Greeting */}
                        <div className="px-5 pt-5 pb-4">
                            <p className="text-stone-400 text-[15px]">Hello there.</p>
                            <p className="text-white text-xl font-bold mt-0.5">How can we help?</p>
                        </div>

                        {/* Scrollable content */}
                        <div className="flex-1 overflow-y-auto px-4 pb-4 space-y-3">
                            {/* Ask a question card */}
                            <button
                                onClick={() => setActiveTab('messages')}
                                className="w-full flex items-center justify-between px-4 py-3.5 rounded-xl transition-colors"
                                style={{ background: 'rgba(255,255,255,0.08)', border: '1px solid rgba(255,255,255,0.06)' }}
                            >
                                <div className="text-left">
                                    <p className="text-[13px] text-white font-semibold">Ask a question</p>
                                    <p className="text-[11px] text-stone-400 mt-0.5">AI Agent and team can help</p>
                                </div>
                                <div className="flex items-center gap-2">
                                    <BotIcon size={20} />
                                    <ChevronRight size={16} className="text-stone-500" />
                                </div>
                            </button>

                            {/* Search help */}
                            <button
                                onClick={() => setActiveTab('help')}
                                className="w-full flex items-center gap-3 px-4 py-3 rounded-xl transition-colors"
                                style={{ background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.06)' }}
                            >
                                <Search size={15} className="text-stone-500" />
                                <span className="text-[12px] text-stone-500">Search for help</span>
                            </button>

                            {/* Quick links */}
                            <div className="pt-2">
                                <p className="text-[10px] font-bold text-stone-500 uppercase tracking-wide px-1 mb-2">Quick links</p>
                                {[
                                    { label: 'Getting Started Guide', count: '24 articles' },
                                    { label: 'API Reference', count: '31 articles' },
                                    { label: 'Billing & Plans', count: '18 articles' },
                                ].map((link) => (
                                    <button
                                        key={link.label}
                                        onClick={() => setActiveTab('help')}
                                        className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg transition-colors hover:bg-white/5"
                                    >
                                        <span className="text-[12px] text-stone-300 font-medium">{link.label}</span>
                                        <span className="text-[10px] text-stone-500">{link.count}</span>
                                    </button>
                                ))}
                            </div>

                            {/* Latest news card */}
                            {newsItems[0] && (
                                <button
                                    onClick={() => setActiveTab('news')}
                                    className="w-full rounded-xl overflow-hidden text-left"
                                    style={{ background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.06)' }}
                                >
                                    <div className="px-4 py-3">
                                        <span className="text-[9px] font-bold text-emerald-400 uppercase tracking-wide">{newsItems[0].tag}</span>
                                        <p className="text-[12px] text-white font-semibold mt-1">{newsItems[0].title}</p>
                                        <p className="text-[11px] text-stone-400 mt-0.5 line-clamp-2">{newsItems[0].desc}</p>
                                    </div>
                                </button>
                            )}
                        </div>
                    </>
                )}

                {/* ═══ MESSAGES TAB ═══ */}
                {activeTab === 'messages' && (
                    <>
                        {/* Header */}
                        <div
                            className="shrink-0 flex items-center justify-between px-4 py-3"
                            style={{ background: '#1a1a2e', borderBottom: '1px solid rgba(255,255,255,0.08)' }}
                        >
                            <div className="flex items-center gap-3">
                                <button onClick={() => setActiveTab('home')} className="text-stone-400 hover:text-white transition-colors">
                                    <ArrowLeft size={18} />
                                </button>
                                <div className="w-8 h-8 flex items-center justify-center" style={{ borderRadius: 8, background: '#1c1c1c' }}>
                                    <BotIcon size={24} />
                                </div>
                                <span className="text-white font-semibold text-sm">{agentName}</span>
                            </div>
                            {position === 'fixed' && (
                                <button onClick={() => setOpen(false)} className="p-1 text-stone-500 hover:text-white transition-colors">
                                    <X size={18} />
                                </button>
                            )}
                        </div>

                        {/* Messages */}
                        <div className="flex-1 overflow-y-auto px-4 py-5 space-y-4" style={{ background: '#1a1a2e' }}>
                            {messages.map((msg) => (
                                <div key={msg.id}>
                                    {msg.role === 'assistant' ? (
                                        <div>
                                            <div
                                                className="max-w-[85%] px-4 py-3 text-[13px] leading-relaxed whitespace-pre-line"
                                                style={{ background: 'rgba(255,255,255,0.08)', borderRadius: '16px 16px 16px 4px', color: '#e5e5e5' }}
                                            >
                                                {msg.content}
                                            </div>
                                            <p className="text-[10px] mt-1.5 ml-1" style={{ color: '#6b7280' }}>
                                                {agentName} • AI Agent • {msg.timestamp}
                                            </p>
                                        </div>
                                    ) : (
                                        <div className="flex justify-end">
                                            <div
                                                className="max-w-[85%] px-4 py-3 text-[13px] leading-relaxed"
                                                style={{ background: '#3b82f6', borderRadius: '16px 16px 4px 16px', color: '#ffffff' }}
                                            >
                                                {msg.content}
                                            </div>
                                        </div>
                                    )}
                                </div>
                            ))}
                            <div ref={bottomRef} />
                        </div>

                        {/* Input */}
                        <div className="shrink-0 px-3 pb-3 pt-2" style={{ background: '#1a1a2e' }}>
                            <div
                                className="px-4 pt-2.5 pb-2"
                                style={{ background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.12)', borderRadius: 12 }}
                            >
                                <input
                                    type="text"
                                    placeholder="Ask a question..."
                                    value={input}
                                    onChange={(e) => setInput(e.target.value)}
                                    onKeyDown={(e) => e.key === 'Enter' && sendMessage()}
                                    className="w-full bg-transparent border-none outline-none text-[13px] mb-2"
                                    style={{ color: '#e5e5e5' }}
                                />
                                <div className="flex items-center justify-between">
                                    <div className="flex items-center gap-2">
                                        <button className="p-1" style={{ color: '#6b7280' }}><Paperclip size={16} /></button>
                                        <button className="p-1" style={{ color: '#6b7280' }}><Smile size={16} /></button>
                                        <button className="p-1 text-[11px] font-bold px-1.5 py-0.5 rounded" style={{ color: '#6b7280', border: '1px solid rgba(255,255,255,0.1)' }}>GIF</button>
                                        <button className="p-1" style={{ color: '#6b7280' }}><Mic size={16} /></button>
                                    </div>
                                    <button
                                        onClick={sendMessage}
                                        className="w-8 h-8 rounded-full flex items-center justify-center transition-all"
                                        style={{ background: input.trim() ? '#3b82f6' : 'rgba(255,255,255,0.08)', color: input.trim() ? '#fff' : '#6b7280' }}
                                        disabled={!input.trim()}
                                    >
                                        <Send size={14} style={{ transform: 'rotate(-45deg)' }} />
                                    </button>
                                </div>
                            </div>
                        </div>
                    </>
                )}

                {/* ═══ HELP TAB ═══ */}
                {activeTab === 'help' && (
                    <>
                        <div className="shrink-0 flex items-center justify-between px-5 py-3.5" style={{ borderBottom: '1px solid rgba(255,255,255,0.08)' }}>
                            <span className="text-white font-semibold text-sm">Help</span>
                            {position === 'fixed' && (
                                <button onClick={() => setOpen(false)} className="p-1 text-stone-500 hover:text-white transition-colors">
                                    <X size={18} />
                                </button>
                            )}
                        </div>

                        <div className="flex-1 overflow-y-auto">
                            {/* Search */}
                            <div className="px-4 py-3">
                                <div
                                    className="flex items-center gap-2.5 px-3.5 py-2.5 rounded-lg"
                                    style={{ background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.1)' }}
                                >
                                    <Search size={14} className="text-stone-500 shrink-0" />
                                    <input
                                        type="text"
                                        placeholder="Search for help"
                                        value={helpSearch}
                                        onChange={(e) => setHelpSearch(e.target.value)}
                                        className="flex-1 bg-transparent border-none outline-none text-[12px] text-white placeholder:text-stone-500"
                                    />
                                </div>
                            </div>

                            {/* Collections count */}
                            <div className="px-5 pb-2">
                                <p className="text-[13px] font-bold text-white">{filteredHelp.length} collections</p>
                            </div>

                            {/* Collection list */}
                            <div className="divide-y" style={{ borderColor: 'rgba(255,255,255,0.06)' }}>
                                {filteredHelp.map((col) => (
                                    <button
                                        key={col.id}
                                        className="w-full flex items-center justify-between px-5 py-4 text-left transition-colors hover:bg-white/5"
                                    >
                                        <div className="min-w-0 flex-1">
                                            <p className="text-[13px] text-white font-semibold">{col.title}</p>
                                            <p className="text-[11px] text-stone-400 mt-0.5 leading-relaxed">{col.desc}</p>
                                            <p className="text-[10px] text-stone-500 mt-1">{col.articles} articles</p>
                                        </div>
                                        <ChevronRight size={16} className="text-stone-500 shrink-0 ml-3" />
                                    </button>
                                ))}
                            </div>
                        </div>
                    </>
                )}

                {/* ═══ NEWS TAB ═══ */}
                {activeTab === 'news' && (
                    <>
                        <div className="shrink-0 flex items-center justify-between px-5 py-3.5" style={{ borderBottom: '1px solid rgba(255,255,255,0.08)' }}>
                            <span className="text-white font-semibold text-sm">News</span>
                            {position === 'fixed' && (
                                <button onClick={() => setOpen(false)} className="p-1 text-stone-500 hover:text-white transition-colors">
                                    <X size={18} />
                                </button>
                            )}
                        </div>

                        <div className="flex-1 overflow-y-auto">
                            <div className="divide-y" style={{ borderColor: 'rgba(255,255,255,0.06)' }}>
                                {newsItems.map((item) => (
                                    <div key={item.id} className="px-5 py-4 hover:bg-white/5 transition-colors cursor-pointer">
                                        <div className="flex items-center gap-2 mb-1.5">
                                            <span className={`text-[9px] font-bold uppercase tracking-wide px-2 py-0.5 rounded-full ${item.tag === 'New Feature'
                                                    ? 'text-emerald-400 bg-emerald-400/10'
                                                    : item.tag === 'Product Update'
                                                        ? 'text-blue-400 bg-blue-400/10'
                                                        : 'text-amber-400 bg-amber-400/10'
                                                }`}>
                                                {item.tag}
                                            </span>
                                            <span className="text-[10px] text-stone-500">{item.date}</span>
                                        </div>
                                        <p className="text-[13px] text-white font-semibold">{item.title}</p>
                                        <p className="text-[11px] text-stone-400 mt-1 leading-relaxed">{item.desc}</p>
                                    </div>
                                ))}
                            </div>
                        </div>
                    </>
                )}

                {/* ═══ BOTTOM TAB BAR ═══ */}
                <div
                    className="shrink-0 flex items-stretch"
                    style={{ background: '#141425', borderTop: '1px solid rgba(255,255,255,0.08)', height: 56 }}
                >
                    {tabs.map((tab) => {
                        const active = activeTab === tab.id;
                        const Icon = tab.icon;
                        return (
                            <button
                                key={tab.id}
                                onClick={() => setActiveTab(tab.id)}
                                className="flex-1 flex flex-col items-center justify-center gap-0.5 transition-colors"
                                style={{ color: active ? '#ffffff' : '#6b7280' }}
                            >
                                <div
                                    className="w-7 h-7 rounded-full flex items-center justify-center transition-colors"
                                    style={{ background: active ? 'rgba(255,255,255,0.12)' : 'transparent' }}
                                >
                                    <Icon size={16} strokeWidth={active ? 2.2 : 1.6} />
                                </div>
                                <span className="text-[10px] font-medium" style={{ fontWeight: active ? 600 : 400 }}>
                                    {tab.label}
                                </span>
                            </button>
                        );
                    })}
                </div>
            </div>
        </div>
    );
}
