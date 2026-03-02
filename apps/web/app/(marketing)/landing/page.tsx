'use client';

import { useState } from 'react';
import Link from 'next/link';
import ChatWidget from '../../components/ChatWidget';

const competitors = [
    { id: 'ours', label: 'AI Support Agent', icon: '🤖', active: true },
    { id: 'intercom', label: 'Intercom Fin', icon: '💬', active: false },
    { id: 'zendesk', label: 'Zendesk AI', icon: '🎧', active: false },
    { id: 'chatbase', label: 'Chatbase', icon: '💡', active: false },
];

const features = [
    { title: 'Confidence-Aware Responses', desc: 'Multi-factor scoring blocks hallucinations. The agent only answers when it\'s sure — otherwise it asks or escalates.', icon: '🎯' },
    { title: 'Source-Grounded Answers', desc: 'Every response includes verified citations. Schema-enforced — impossible to generate an answer without sources.', icon: '📎' },
    { title: 'Context-Rich Escalation', desc: 'When the AI can\'t help, it hands human agents a full dossier: conversation summary, docs searched, and a suggested response.', icon: '🚀' },
    { title: 'Self-Improving Knowledge', desc: 'Automatically detects topics it can\'t answer. Admin converts resolutions into new knowledge with one click.', icon: '🧠' },
    { title: 'Policy & Tone Engine', desc: 'Block legal advice, detect refund abuse, enforce brand tone — all configurable from the dashboard.', icon: '🛡️' },
    { title: 'Full Decision Audit Trail', desc: 'Every decision is logged with reasoning, confidence breakdown, and sources. Complete explainability for compliance.', icon: '🔬' },
];

const setupSteps = [
    { num: '1', title: 'Sync your knowledge base', desc: 'Upload PDFs, paste text, add URLs, or create Q&A pairs. We handle the rest — chunking, embedding, and indexing.' },
    { num: '2', title: 'Configure behavior and policies', desc: 'Set confidence thresholds, enable policy rules, choose your LLM model, and customize the tone.' },
    { num: '3', title: 'Test and go live', desc: 'Preview in the Playground, run test conversations, then embed the widget on your site with one line of code.' },
];

const stats = [
    { value: '87%', label: 'Resolution rate' },
    { value: '<1%', label: 'Hallucination rate' },
    { value: '1.3s', label: 'Avg response time' },
    { value: '$0.03', label: 'Cost per ticket' },
];

import { SignedIn, SignedOut } from '@clerk/nextjs';

export default function LandingPage() {
    const [activeComp, setActiveComp] = useState('ours');

    return (
        <div style={{ minHeight: '100vh', background: '#fafaf9' }}>
            {/* ─── Navbar ─── */}
            <nav
                className="flex items-center justify-between px-8 py-3.5 sticky top-0 z-50"
                style={{ background: 'rgba(250,250,249,0.92)', backdropFilter: 'blur(12px)', borderBottom: '1px solid #e7e5e4' }}
            >
                <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 flex items-center justify-center" style={{ borderRadius: 10, background: '#1c1c1c' }}>
                        <svg width="20" height="20" viewBox="0 0 48 48" fill="none">
                            <defs>
                                <linearGradient id="navH" x1="0%" y1="0%" x2="100%" y2="100%">
                                    <stop offset="0%" stopColor="#c4b5fd" /><stop offset="35%" stopColor="#a7f3d0" />
                                    <stop offset="65%" stopColor="#e0e7ff" /><stop offset="100%" stopColor="#bbf7d0" />
                                </linearGradient>
                            </defs>
                            <path d="M14 8h20a4 4 0 0 1 4 4v20l-10 7a4 4 0 0 1-4.5 0L14 32V12a4 4 0 0 1 4-4z" fill="url(#navH)" />
                            <rect x="19" y="22" width="10" height="2.5" rx="1.25" fill="#1c1c1c" />
                        </svg>
                    </div>
                    <span className="font-bold text-sm text-stone-900 tracking-tight">AI Support Agent</span>
                </div>
                <div className="flex items-center gap-6">
                    <a href="#features" className="text-xs text-stone-500 hover:text-stone-900 transition-colors font-medium">Features</a>
                    <a href="#setup" className="text-xs text-stone-500 hover:text-stone-900 transition-colors font-medium">Setup</a>
                    <a href="#pricing" className="text-xs text-stone-500 hover:text-stone-900 transition-colors font-medium">Pricing</a>
                    <a href="#demo" className="text-xs text-stone-500 hover:text-stone-900 transition-colors font-medium">Demo</a>

                    <SignedOut>
                        <div className="flex items-center gap-3 ml-2">
                            <Link href="/sign-in" className="text-xs font-semibold text-stone-600 hover:text-stone-900 transition-colors">Sign In</Link>
                            <Link href="/sign-up" className="px-4 py-2 bg-stone-900 text-white rounded-lg text-xs font-semibold hover:bg-stone-800 transition-colors">
                                Sign Up
                            </Link>
                        </div>
                    </SignedOut>

                    <SignedIn>
                        <a href="/dashboard" className="px-4 py-2 bg-stone-900 text-white rounded-lg text-xs font-semibold hover:bg-stone-800 transition-colors ml-2">
                            Dashboard →
                        </a>
                    </SignedIn>
                </div>
            </nav>

            {/* ─── Competitor Tabs ─── */}
            <div className="flex justify-center pt-8 pb-4">
                <div className="inline-flex items-center gap-1.5 p-1 bg-white rounded-full border border-stone-200 shadow-sm">
                    {competitors.map((c) => (
                        <button
                            key={c.id}
                            onClick={() => setActiveComp(c.id)}
                            className={`flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-semibold transition-all ${activeComp === c.id
                                ? 'bg-stone-900 text-white shadow-md'
                                : 'text-stone-500 hover:text-stone-700 hover:bg-stone-50'
                                }`}
                        >
                            <span>{c.icon}</span>
                            <span>{c.label}</span>
                        </button>
                    ))}
                </div>
            </div>

            {/* ─── Hero Product Screenshot ─── */}
            <section className="px-8 pt-4 pb-6">
                <div className="max-w-4xl mx-auto rounded-2xl overflow-hidden border border-stone-200 shadow-xl" style={{ background: '#f5f5f4' }}>
                    <div className="px-8 py-10 flex items-center justify-center gap-6">
                        {/* Dashboard preview - left */}
                        <div className="flex-1 bg-white rounded-xl border border-stone-200 shadow-sm overflow-hidden" style={{ maxWidth: 260 }}>
                            <div className="px-4 py-2.5 border-b border-stone-100 flex items-center gap-2">
                                <div className="flex gap-1"><span className="w-2 h-2 rounded-full bg-red-400" /><span className="w-2 h-2 rounded-full bg-amber-400" /><span className="w-2 h-2 rounded-full bg-emerald-400" /></div>
                                <span className="text-[9px] text-stone-400 ml-1">Dashboard</span>
                            </div>
                            <div className="p-3 space-y-2">
                                <div className="grid grid-cols-2 gap-1.5">
                                    <div className="bg-stone-50 rounded-md p-2"><p className="text-[8px] text-stone-400 mb-0.5">Answer Rate</p><p className="text-xs font-bold text-stone-800">87.4%</p></div>
                                    <div className="bg-stone-50 rounded-md p-2"><p className="text-[8px] text-stone-400 mb-0.5">Escalations</p><p className="text-xs font-bold text-stone-800">8.1%</p></div>
                                </div>
                                <div className="bg-stone-50 rounded-md p-2">
                                    <p className="text-[8px] text-stone-400 mb-1.5">Confidence</p>
                                    <div className="flex gap-0.5">
                                        <div className="h-1.5 rounded-full bg-emerald-500" style={{ width: '65%' }} />
                                        <div className="h-1.5 rounded-full bg-amber-400" style={{ width: '23%' }} />
                                        <div className="h-1.5 rounded-full bg-red-400" style={{ width: '12%' }} />
                                    </div>
                                </div>
                            </div>
                        </div>

                        {/* Widget preview - center */}
                        <div className="bg-white rounded-2xl border border-stone-200 shadow-lg overflow-hidden" style={{ width: 240 }}>
                            <div className="px-4 py-3" style={{ background: '#1a1a2e' }}>
                                <div className="flex items-center gap-2 mb-3">
                                    <div className="w-5 h-5 rounded-md" style={{ background: '#2a2a3e' }} />
                                    <span className="text-[10px] text-white font-semibold">AI Support</span>
                                </div>
                                <div className="px-3 py-2 rounded-lg mb-2" style={{ background: 'rgba(255,255,255,0.08)' }}>
                                    <p className="text-[9px] text-stone-300">Hi! How can I help?</p>
                                </div>
                                <div className="flex justify-end mb-2">
                                    <div className="px-3 py-2 rounded-lg" style={{ background: '#3b82f6' }}>
                                        <p className="text-[9px] text-white">How many API calls can I make each month?</p>
                                    </div>
                                </div>
                                <div className="px-3 py-2 rounded-lg" style={{ background: 'rgba(255,255,255,0.08)' }}>
                                    <p className="text-[9px] text-stone-300 leading-relaxed">Since you&apos;re on the Premium Plan, 10K API requests are included in your plan each month.</p>
                                    <div className="flex items-center gap-1 mt-1.5">
                                        <span className="text-[7px] px-1.5 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 font-semibold">92% confident</span>
                                    </div>
                                    <p className="text-[7px] text-stone-500 mt-1.5">📎 Sources: API Documentation, Help Center</p>
                                </div>
                            </div>
                        </div>

                        {/* Escalation preview - right */}
                        <div className="flex-1 bg-white rounded-xl border border-stone-200 shadow-sm overflow-hidden" style={{ maxWidth: 260 }}>
                            <div className="px-4 py-2.5 border-b border-stone-100 flex items-center gap-2">
                                <div className="flex gap-1"><span className="w-2 h-2 rounded-full bg-red-400" /><span className="w-2 h-2 rounded-full bg-amber-400" /><span className="w-2 h-2 rounded-full bg-emerald-400" /></div>
                                <span className="text-[9px] text-stone-400 ml-1">Escalation Detail</span>
                            </div>
                            <div className="p-3 space-y-2">
                                <div className="bg-red-50 rounded-md p-2 border border-red-100">
                                    <div className="flex items-center gap-1.5 mb-1"><span className="text-[7px] font-bold text-red-600 bg-red-100 px-1.5 py-0.5 rounded-full">ESC-1047</span><span className="text-[7px] text-red-500">High</span></div>
                                    <p className="text-[8px] text-stone-600">Refund request beyond policy window</p>
                                </div>
                                <div className="bg-emerald-50 rounded-md p-2 border border-emerald-100">
                                    <p className="text-[7px] font-bold text-emerald-600 mb-0.5">AI Suggested Response</p>
                                    <p className="text-[8px] text-stone-500">Offer prorated credit for remaining months...</p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </section>

            {/* ─── Headline + CTA ─── */}
            <section className="px-8 pt-8 pb-16">
                <div className="max-w-2xl mx-auto text-center">
                    <h1 className="text-4xl font-extrabold text-stone-900 leading-tight tracking-tight mb-5" style={{ fontFamily: 'Georgia, serif' }}>
                        Get the #1 AI Agent with<br />
                        <span className="bg-clip-text text-transparent" style={{ backgroundImage: 'linear-gradient(135deg, #818cf8, #34d399)' }}>
                            Reliable Support
                        </span>
                    </h1>
                    <p className="text-base text-stone-500 leading-relaxed mb-8 max-w-lg mx-auto">
                        The highest-performing AI Agent in customer service, combining confidence-aware answering with the patented multi-factor scoring engine to instantly resolve 87% of your support volume.
                    </p>
                    <div className="flex items-center justify-center gap-3">
                        <Link href="/sign-up" className="px-6 py-3 bg-stone-900 text-white rounded-lg text-sm font-semibold hover:bg-stone-800 transition-colors shadow-md">
                            Start free trial
                        </Link>
                        <a href="#features" className="text-sm text-stone-600 font-medium hover:text-stone-900 transition-colors flex items-center gap-1">
                            Learn more <span className="text-xs">↗</span>
                        </a>
                    </div>
                </div>
            </section>

            {/* ─── Divider ─── */}
            <div className="max-w-4xl mx-auto border-t border-dashed border-stone-300" />

            {/* ─── Setup Section ─── */}
            <section id="setup" className="px-8 py-20">
                <div className="max-w-3xl mx-auto">
                    {setupSteps.map((step, i) => (
                        <div key={step.num} className={`flex gap-12 ${i < setupSteps.length - 1 ? 'pb-14 mb-14 border-b border-dashed border-stone-300' : ''}`}>
                            <div className="w-48 shrink-0">
                                <p className="text-[10px] font-bold text-stone-400 uppercase tracking-widest">Quick and easy to set up</p>
                            </div>
                            <div className="flex-1">
                                <p className="text-[15px] text-stone-500 leading-relaxed mb-4">
                                    {i === 0 && 'You can set up your AI Support Agent in just three easy steps, and it will start answering questions immediately.'}
                                    {i === 1 && 'Fine-tune exactly how the agent behaves — from confidence thresholds to brand tone to policy enforcement.'}
                                    {i === 2 && 'See it in action before deploying. One embed snippet and you\'re live.'}
                                </p>
                                <div className="flex items-start gap-3">
                                    <div className="w-0.5 bg-stone-200 rounded-full mt-1" style={{ minHeight: 60 }} />
                                    <div className="space-y-2">
                                        {i === 0 && (
                                            <>
                                                <p className="text-sm text-stone-700 font-medium">Sync your knowledge base.</p>
                                                <p className="text-sm text-stone-700 font-medium">Configure behavior, tone, and policies.</p>
                                                <p className="text-sm text-stone-700 font-medium">Test and go live.</p>
                                            </>
                                        )}
                                        {i === 1 && (
                                            <>
                                                <p className="text-sm text-stone-700 font-medium">Set HIGH / MEDIUM / LOW confidence thresholds.</p>
                                                <p className="text-sm text-stone-700 font-medium">Enable policy rules (legal, refund, competitor).</p>
                                                <p className="text-sm text-stone-700 font-medium">Choose LLM model (GPT-4o, Claude, etc.).</p>
                                            </>
                                        )}
                                        {i === 2 && (
                                            <>
                                                <p className="text-sm text-stone-700 font-medium">Run test conversations in the Playground.</p>
                                                <p className="text-sm text-stone-700 font-medium">Review confidence scores and source citations.</p>
                                                <p className="text-sm text-stone-700 font-medium">Embed with a single {'<script>'} tag.</p>
                                            </>
                                        )}
                                    </div>
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            </section>

            {/* ─── Divider ─── */}
            <div className="max-w-4xl mx-auto border-t border-dashed border-stone-300" />

            {/* ─── Pricing Section ─── */}
            <section id="pricing" className="px-8 py-20">
                <div className="max-w-3xl mx-auto flex gap-12">
                    <div className="w-48 shrink-0">
                        <p className="text-[10px] font-bold text-stone-400 uppercase tracking-widest">Priced per resolution</p>
                    </div>
                    <div className="flex-1">
                        <p className="text-[15px] text-stone-500 leading-relaxed mb-4">
                            The best AI Agent is also the best value. You only pay for LLM API usage — the infrastructure is
                            open source and self-hosted.
                        </p>
                        <div className="flex items-start gap-3">
                            <div className="w-0.5 bg-stone-200 rounded-full mt-1" style={{ minHeight: 24 }} />
                            <p className="text-sm text-stone-700 font-semibold">Just ~$0.03 per resolution.</p>
                        </div>
                        <p className="text-xs text-stone-400 mt-3">
                            Compare: Intercom Fin = $0.99/resolution. Chatbase = $19–$399/mo with caps. This agent at 10K tickets = ~$300/mo vs. $9,900/mo.
                        </p>
                    </div>
                </div>
            </section>

            {/* ─── Divider ─── */}
            <div className="max-w-4xl mx-auto border-t border-dashed border-stone-300" />

            {/* ─── Stats Bar ─── */}
            <section className="px-8 py-16">
                <div className="max-w-3xl mx-auto grid grid-cols-4 gap-6">
                    {stats.map((s) => (
                        <div key={s.label} className="text-center">
                            <p className="text-3xl font-extrabold text-stone-900 mb-1" style={{ fontFamily: 'Georgia, serif' }}>{s.value}</p>
                            <p className="text-xs text-stone-400 font-medium">{s.label}</p>
                        </div>
                    ))}
                </div>
            </section>

            {/* ─── Divider ─── */}
            <div className="max-w-4xl mx-auto border-t border-dashed border-stone-300" />

            {/* ─── Features Grid ─── */}
            <section id="features" className="px-8 py-20" style={{ background: '#f5f5f4' }}>
                <div className="max-w-4xl mx-auto">
                    <h2 className="text-2xl font-bold text-stone-900 text-center mb-2" style={{ fontFamily: 'Georgia, serif' }}>Built for reliability, not just speed</h2>
                    <p className="text-sm text-stone-500 text-center mb-12 max-w-md mx-auto">
                        Every feature is designed to make your AI agent more accurate, more trustworthy, and auditable.
                    </p>

                    <div className="grid grid-cols-3 gap-5">
                        {features.map((f) => (
                            <div key={f.title} className="bg-white border border-stone-200 rounded-xl p-6 hover:shadow-md hover:-translate-y-0.5 transition-all">
                                <span className="text-2xl mb-3 block">{f.icon}</span>
                                <h3 className="text-sm font-semibold text-stone-900 mb-1.5">{f.title}</h3>
                                <p className="text-xs text-stone-500 leading-relaxed">{f.desc}</p>
                            </div>
                        ))}
                    </div>
                </div>
            </section>

            {/* ─── Live Demo Section ─── */}
            <section id="demo" className="px-8 py-20">
                <div className="max-w-6xl mx-auto flex items-start justify-between gap-16">
                    <div className="flex-1 pt-8 max-w-lg">
                        <h2 className="text-3xl font-bold text-stone-900 mb-4" style={{ fontFamily: 'Georgia, serif' }}>
                            Try it yourself
                        </h2>
                        <p className="text-sm text-stone-500 leading-relaxed mb-6 max-w-md">
                            This is a live demo of the AI Support Agent widget. Ask it anything — notice how it shows confidence scores, cites sources, and handles uncertainty.
                        </p>

                        <div className="space-y-3">
                            {[
                                'Try: "What are your API rate limits?"',
                                'Try: "I want a refund" (watch for policy enforcement)',
                                'Try: "Can I sue you?" (watch for legal topic blocking)',
                            ].map((hint) => (
                                <div key={hint} className="flex items-center gap-2.5 text-xs text-stone-500">
                                    <span className="w-1.5 h-1.5 rounded-full bg-stone-300" />
                                    <span>{hint}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    <div className="shrink-0">
                        <ChatWidget
                            agentName="AI Support"
                            greeting={"Hi there 👋\n\nYou are now speaking with AI Support. How can I help?"}
                            position="inline"
                        />
                    </div>
                </div>
            </section>

            {/* ─── CTA Section ─── */}
            <section className="px-8 py-20" style={{ background: '#1a1a2e' }}>
                <div className="max-w-xl mx-auto text-center">
                    <h2 className="text-3xl font-bold text-white mb-4" style={{ fontFamily: 'Georgia, serif' }}>
                        Ready to stop guessing?
                    </h2>
                    <p className="text-sm text-stone-400 leading-relaxed mb-8">
                        Deploy an AI agent that knows what it knows, admits what it doesn&apos;t, and gets smarter every week.
                    </p>
                    <div className="flex items-center justify-center gap-3">
                        <Link href="/sign-up" className="px-6 py-3 bg-white text-stone-900 rounded-lg text-sm font-semibold hover:bg-stone-100 transition-colors">
                            Start free trial
                        </Link>
                        <a href="#features" className="px-6 py-3 bg-transparent text-stone-400 text-sm font-medium hover:text-white transition-colors border border-stone-600 rounded-lg">
                            See features
                        </a>
                    </div>
                </div>
            </section>

            {/* ─── Footer ─── */}
            <footer className="px-8 py-8 border-t border-stone-200" style={{ background: '#fafaf9' }}>
                <div className="max-w-5xl mx-auto flex items-center justify-between">
                    <span className="text-xs text-stone-400">© 2026 AI Support Agent. Built with LangGraph, Cohere & PgVector.</span>
                    <div className="flex items-center gap-4">
                        <a href="#" className="text-xs text-stone-400 hover:text-stone-700 transition-colors">Privacy</a>
                        <a href="#" className="text-xs text-stone-400 hover:text-stone-700 transition-colors">Docs</a>
                        <a href="#" className="text-xs text-stone-400 hover:text-stone-700 transition-colors">GitHub</a>
                    </div>
                </div>
            </footer>

            {/* ─── Floating Widget ─── */}
            <ChatWidget
                agentName="AI Support"
                greeting={"Hi there 👋\n\nYou are now speaking with AI Support. How can I help?"}
                position="fixed"
            />
        </div>
    );
}
