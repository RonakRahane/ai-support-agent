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
            <rect x="19" y="22" width="10" height="2.5" rx="1.25" className="fill-base" />
            <path d="M38 8l1 3 3 1-3 1-1 3-1-3-3-1 3-1 1-3z" fill="white" opacity="0.9" />
        </svg>
    );

    if (!open && position === 'fixed') {
        return (
            <div className={widgetClasses}>
                <button
                    onClick={() => setOpen(true)}
                    className="flex items-center justify-center transition-all duration-300 hover:scale-105 shadow-2xl bg-foreground text-base"
                    style={{ width: 60, height: 60, borderRadius: '50%' }}
                >
                    <MessageSquare size={24} className="fill-current" />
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
        <div
            className={widgetClasses}
            style={{
                width: '100%',
                minWidth: 380,
                maxWidth: 380,
                height: position === 'fixed' ? 600 : 580,
                minHeight: position === 'fixed' ? 600 : 580
            }}
        >
            <div className="flex flex-col h-full w-full overflow-hidden shadow-2xl bg-base border border-ghost rounded-2xl">
                {/* ═══ HOME TAB ═══ */}
                {activeTab === 'home' && (
                    <>
                        {/* Header with close */}
                        <div className="shrink-0 flex items-center justify-between px-5 pt-5 pb-0">
                            <div className="w-8 h-8 flex items-center justify-center rounded-lg bg-surface border border-ghost">
                                <BotIcon size={24} />
                            </div>
                            {position === 'fixed' && (
                                <button onClick={() => setOpen(false)} className="p-1.5 rounded-md hover:bg-surface-hover text-muted hover:text-foreground transition-colors">
                                    <X size={18} />
                                </button>
                            )}
                        </div>

                        {/* Greeting */}
                        <div className="px-5 pt-5 pb-4">
                            <p className="text-muted text-[15px]">Hello there.</p>
                            <p className="text-[20px] text-foreground font-bold mt-0.5 tracking-tight">How can we help?</p>
                        </div>

                        {/* Scrollable content */}
                        <div className="flex-1 min-h-0 overflow-y-auto px-4 pb-4 space-y-3">
                            {/* Ask a question card */}
                            <button
                                onClick={() => setActiveTab('messages')}
                                className="w-full flex items-center justify-between px-4 py-3.5 rounded-xl transition-colors bg-surface/50 border border-ghost hover:bg-surface"
                            >
                                <div className="text-left">
                                    <p className="text-[13px] text-foreground font-semibold">Ask a question</p>
                                    <p className="text-[11px] text-muted mt-0.5">AI Agent and team can help</p>
                                </div>
                                <div className="flex items-center gap-2">
                                    <BotIcon size={20} />
                                    <ChevronRight size={16} className="text-muted" />
                                </div>
                            </button>

                            {/* Search help */}
                            <button
                                onClick={() => setActiveTab('help')}
                                className="w-full flex items-center gap-3 px-4 py-3 rounded-xl transition-colors bg-surface/30 border border-ghost hover:bg-surface/70"
                            >
                                <Search size={15} className="text-muted" />
                                <span className="text-[12px] text-muted">Search for help</span>
                            </button>

                            {/* Quick links */}
                            <div className="pt-2">
                                <p className="text-[10px] font-bold text-muted uppercase tracking-[0.08em] px-1 mb-2">Quick links</p>
                                {[
                                    { label: 'Getting Started Guide', count: '24 articles' },
                                    { label: 'API Reference', count: '31 articles' },
                                    { label: 'Billing & Plans', count: '18 articles' },
                                ].map((link) => (
                                    <button
                                        key={link.label}
                                        onClick={() => setActiveTab('help')}
                                        className="w-full flex items-center justify-between px-3 py-2.5 rounded-xl transition-colors hover:bg-surface-hover/50"
                                    >
                                        <span className="text-[12px] text-muted font-medium group-hover:text-foreground">{link.label}</span>
                                        <span className="text-[10px] text-muted/60">{link.count}</span>
                                    </button>
                                ))}
                            </div>

                            {/* Latest news card */}
                            {newsItems[0] && (
                                <button
                                    onClick={() => setActiveTab('news')}
                                    className="w-full rounded-xl overflow-hidden text-left bg-surface/80 border border-ghost hover:bg-surface transition-colors"
                                >
                                    <div className="px-4 py-3">
                                        <span className="text-[9px] font-bold text-emerald-500 uppercase tracking-wide">{newsItems[0].tag}</span>
                                        <p className="text-[12px] text-foreground font-semibold mt-1">{newsItems[0].title}</p>
                                        <p className="text-[11px] text-muted mt-0.5 line-clamp-2 leading-relaxed">{newsItems[0].desc}</p>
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
                            className="shrink-0 flex items-center justify-between px-4 py-3 bg-surface border-b border-ghost"
                        >
                            <div className="flex items-center gap-3">
                                <button onClick={() => setActiveTab('home')} className="p-1 rounded-md hover:bg-surface-hover text-muted hover:text-foreground transition-colors">
                                    <ArrowLeft size={18} />
                                </button>
                                <div className="w-8 h-8 flex items-center justify-center rounded-lg bg-base border border-ghost">
                                    <BotIcon size={24} />
                                </div>
                                <span className="text-[14px] font-semibold text-foreground tracking-tight">{agentName}</span>
                            </div>
                            {position === 'fixed' && (
                                <button onClick={() => setOpen(false)} className="p-1.5 rounded-md hover:bg-surface-hover text-muted hover:text-foreground transition-colors">
                                    <X size={18} />
                                </button>
                            )}
                        </div>

                        {/* Messages */}
                        <div className="flex-1 min-h-0 overflow-y-auto px-4 py-5 space-y-4 bg-base">
                            {messages.map((msg) => (
                                <div key={msg.id}>
                                    {msg.role === 'assistant' ? (
                                        <div>
                                            <div
                                                className="max-w-[85%] px-4 py-3 text-[13px] leading-relaxed whitespace-pre-line bg-surface text-foreground shadow-sm border border-ghost rounded-2xl rounded-bl-sm"
                                            >
                                                {msg.content}
                                            </div>
                                            <p className="text-[10px] mt-1.5 ml-1 text-muted/80">
                                                {agentName} • AI Agent • {msg.timestamp}
                                            </p>
                                        </div>
                                    ) : (
                                        <div className="flex justify-end">
                                            <div
                                                className="max-w-[85%] px-4 py-3 text-[13px] leading-relaxed bg-foreground text-base shadow-sm rounded-2xl rounded-br-sm border border-transparent"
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
                        <div className="shrink-0 px-3 pb-3 pt-2 bg-base">
                            <div
                                className="px-3 pt-2 pb-2 bg-surface border border-ghost shadow-sm rounded-xl focus-within:border-subtle transition-colors"
                            >
                                <input
                                    type="text"
                                    placeholder="Ask a question..."
                                    value={input}
                                    onChange={(e) => setInput(e.target.value)}
                                    onKeyDown={(e) => e.key === 'Enter' && sendMessage()}
                                    className="w-full bg-transparent border-none outline-none text-[13px] mb-2 px-1 text-foreground placeholder:text-muted"
                                />
                                <div className="flex items-center justify-between">
                                    <div className="flex items-center gap-1">
                                        <button className="p-1.5 rounded-md text-muted hover:text-foreground hover:bg-surface-hover transition-colors"><Paperclip size={15} /></button>
                                        <button className="p-1.5 rounded-md text-muted hover:text-foreground hover:bg-surface-hover transition-colors"><Smile size={15} /></button>
                                        <button className="p-1.5 rounded-md text-muted hover:text-foreground hover:bg-surface-hover transition-colors"><Mic size={15} /></button>
                                    </div>
                                    <button
                                        onClick={sendMessage}
                                        className="w-8 h-8 rounded-full flex items-center justify-center transition-all bg-foreground text-base disabled:opacity-40 disabled:hover:scale-100 disabled:cursor-not-allowed hover:scale-105"
                                        disabled={!input.trim()}
                                    >
                                        <Send size={14} style={{ transform: 'rotate(-45deg)', marginLeft: '2px', marginTop: '2px' }} />
                                    </button>
                                </div>
                            </div>
                        </div>
                    </>
                )}

                {/* ═══ HELP TAB ═══ */}
                {activeTab === 'help' && (
                    <>
                        <div className="shrink-0 flex items-center justify-between px-5 py-3.5 border-b border-ghost bg-surface/50">
                            <span className="text-[14px] font-semibold text-foreground tracking-tight">Help</span>
                            {position === 'fixed' && (
                                <button onClick={() => setOpen(false)} className="p-1.5 rounded-md hover:bg-surface-hover text-muted hover:text-foreground transition-colors">
                                    <X size={18} />
                                </button>
                            )}
                        </div>

                        <div className="flex-1 min-h-0 overflow-y-auto bg-base">
                            {/* Search */}
                            <div className="px-4 py-3">
                                <div className="flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl bg-surface border border-ghost focus-within:border-subtle transition-colors">
                                    <Search size={14} className="text-muted shrink-0" />
                                    <input
                                        type="text"
                                        placeholder="Search for help"
                                        value={helpSearch}
                                        onChange={(e) => setHelpSearch(e.target.value)}
                                        className="flex-1 bg-transparent border-none outline-none text-[12px] text-foreground placeholder:text-muted"
                                    />
                                </div>
                            </div>

                            {/* Collections count */}
                            <div className="px-5 pb-2">
                                <p className="text-[13px] font-bold text-foreground tracking-tight">{filteredHelp.length} collections</p>
                            </div>

                            {/* Collection list */}
                            <div className="divide-y divide-ghost border-t border-ghost">
                                {filteredHelp.map((col) => (
                                    <button
                                        key={col.id}
                                        className="w-full flex items-center justify-between px-5 py-4 text-left transition-colors hover:bg-surface-hover"
                                    >
                                        <div className="min-w-0 flex-1">
                                            <p className="text-[13px] text-foreground font-semibold">{col.title}</p>
                                            <p className="text-[11px] text-muted mt-0.5 leading-relaxed">{col.desc}</p>
                                            <p className="text-[10px] text-muted/60 mt-1.5 font-medium">{col.articles} articles</p>
                                        </div>
                                        <ChevronRight size={16} className="text-muted shrink-0 ml-3" />
                                    </button>
                                ))}
                            </div>
                        </div>
                    </>
                )}

                {/* ═══ NEWS TAB ═══ */}
                {activeTab === 'news' && (
                    <>
                        <div className="shrink-0 flex items-center justify-between px-5 py-3.5 border-b border-ghost bg-surface/50">
                            <span className="text-[14px] font-semibold text-foreground tracking-tight">News</span>
                            {position === 'fixed' && (
                                <button onClick={() => setOpen(false)} className="p-1.5 rounded-md hover:bg-surface-hover text-muted hover:text-foreground transition-colors">
                                    <X size={18} />
                                </button>
                            )}
                        </div>

                        <div className="flex-1 min-h-0 overflow-y-auto bg-base">
                            <div className="divide-y divide-ghost border-b border-ghost">
                                {newsItems.map((item) => (
                                    <div key={item.id} className="px-5 py-4 hover:bg-surface-hover transition-colors cursor-pointer group">
                                        <div className="flex items-center gap-2 mb-2">
                                            <span className={`text-[9px] font-bold uppercase tracking-wide px-2 py-0.5 rounded-full ${item.tag === 'New Feature'
                                                ? 'text-emerald-500 bg-emerald-500/10 border border-emerald-500/20'
                                                : item.tag === 'Product Update'
                                                    ? 'text-blue-500 bg-blue-500/10 border border-blue-500/20'
                                                    : 'text-amber-500 bg-amber-500/10 border border-amber-500/20'
                                                }`}>
                                                {item.tag}
                                            </span>
                                            <span className="text-[10px] text-muted">{item.date}</span>
                                        </div>
                                        <p className="text-[13px] text-foreground font-semibold group-hover:text-blue-500 transition-colors">{item.title}</p>
                                        <p className="text-[11px] text-muted mt-1 leading-relaxed">{item.desc}</p>
                                    </div>
                                ))}
                            </div>
                        </div>
                    </>
                )}

                {/* ═══ BOTTOM TAB BAR ═══ */}
                <div
                    className="shrink-0 flex items-stretch bg-surface border-t border-ghost h-[56px]"
                >
                    {tabs.map((tab) => {
                        const active = activeTab === tab.id;
                        const Icon = tab.icon;
                        return (
                            <button
                                key={tab.id}
                                onClick={() => setActiveTab(tab.id)}
                                className={`flex-1 flex flex-col items-center justify-center gap-0.5 transition-colors ${active ? 'text-foreground' : 'text-muted hover:text-foreground/80'}`}
                            >
                                <div
                                    className={`w-7 h-7 rounded-full flex items-center justify-center transition-colors ${active ? 'bg-base border border-ghost shadow-sm' : 'transparent'}`}
                                >
                                    <Icon size={16} strokeWidth={active ? 2.2 : 1.6} />
                                </div>
                                <span className={`text-[10px] ${active ? 'font-semibold' : 'font-medium'}`}>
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
