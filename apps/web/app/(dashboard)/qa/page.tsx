'use client';

import { useState } from 'react';
import { Plus, Trash2, ChevronDown } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

interface QAPair {
    id: string;
    question: string;
    answer: string;
}

const mockQA: QAPair[] = [
    { id: '1', question: 'What are your business hours?', answer: 'We are available Monday to Friday, 9 AM to 6 PM EST.' },
    { id: '2', question: 'How do I reset my password?', answer: 'Go to Settings > Account > Reset Password, or click "Forgot Password" on the login screen.' },
    { id: '3', question: 'What payment methods do you accept?', answer: 'We accept Visa, Mastercard, American Express, and PayPal.' },
];

export default function QAPage() {
    const [pairs, setPairs] = useState<QAPair[]>(mockQA);
    const [newQ, setNewQ] = useState('');
    const [newA, setNewA] = useState('');
    const [expandedId, setExpandedId] = useState<string | null>(null);

    const addPair = () => {
        if (!newQ.trim() || !newA.trim()) return;
        setPairs([...pairs, { id: Date.now().toString(), question: newQ, answer: newA }]);
        setNewQ('');
        setNewA('');
    };

    const removePair = (id: string) => setPairs(pairs.filter((p) => p.id !== id));

    return (
        <>
            <TopBar title="" subtitle="" />
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-4xl mx-auto flex flex-col gap-6">
                {/* Midday Header */}
                <div className="mb-6 pt-2">
                    <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Q&A Data
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">Add question-answer pairs to train your AI agent.</p>
                </div>

                <div className="bg-surface border border-ghost rounded-xl p-8 max-w-3xl">
                    <h2 className="text-sm font-medium tracking-tight text-foreground mb-1">Add a Q&A pair</h2>
                    <p className="text-[13px] text-muted mb-6 leading-relaxed">
                        Provide a question and its answer. The AI will use this for direct matching.
                    </p>
                    <div className="mb-4">
                        <label className="block text-xs font-medium text-muted mb-2">Question</label>
                        <input
                            type="text"
                            placeholder="e.g., How do I cancel my subscription?"
                            value={newQ}
                            onChange={(e) => setNewQ(e.target.value)}
                            className="w-full px-3 py-2 border border-ghost rounded-xl bg-base text-[13px] text-foreground outline-none transition-all focus:border-subtle focus:bg-surface-hover placeholder:text-muted"
                        />
                    </div>
                    <div className="mb-4">
                        <label className="block text-xs font-medium text-muted mb-2">Answer</label>
                        <textarea
                            placeholder="Provide a clear, complete answer..."
                            value={newA}
                            onChange={(e) => setNewA(e.target.value)}
                            className="w-full px-3.5 py-3 border border-ghost rounded-xl bg-base text-[13px] text-foreground outline-none resize-y leading-relaxed transition-all focus:border-subtle focus:bg-surface-hover placeholder:text-muted"
                            rows={4}
                        />
                    </div>
                    <div className="flex justify-end mt-4">
                        <button
                            onClick={addPair}
                            className="flex items-center gap-1.5 px-4 py-2 bg-button text-button-text rounded-xl text-[13px] font-medium hover:opacity-90 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                            disabled={!newQ.trim() || !newA.trim()}
                        >
                            <Plus size={15} />
                            Add pair
                        </button>
                    </div>
                </div>

                <div className="bg-surface border border-ghost rounded-xl p-8 max-w-3xl">
                    <div className="flex items-center justify-between mb-4">
                        <h2 className="text-sm font-medium tracking-tight text-foreground">Existing Q&A pairs</h2>
                        <span className="text-[11px] font-medium text-muted bg-surface-hover/50 px-2.5 py-0.5 rounded-xl">
                            {pairs.length} pairs
                        </span>
                    </div>
                    <div className="divide-y divide-ghost border-t border-ghost">
                        {pairs.map((pair) => (
                            <div key={pair.id} className="group">
                                <button
                                    className="w-full flex items-center justify-between py-4 text-left cursor-pointer hover:bg-surface-hover/50 transition-colors px-2 -mx-2 rounded-xl"
                                    onClick={() => setExpandedId(expandedId === pair.id ? null : pair.id)}
                                >
                                    <span className="text-[13px] text-foreground font-medium">{pair.question}</span>
                                    <div className="flex items-center gap-2 shrink-0 ml-3">
                                        <span className="p-1.5 text-muted rounded-xl hover:bg-red-500/10 hover:text-red-500 transition-colors opacity-0 group-hover:opacity-100" onClick={(e) => { e.stopPropagation(); removePair(pair.id); }}>
                                            <Trash2 size={14} />
                                        </span>
                                        <ChevronDown size={14} className={`text-muted transition-transform duration-200 ${expandedId === pair.id ? 'rotate-180' : ''}`} />
                                    </div>
                                </button>
                                {expandedId === pair.id && (
                                    <div className="pb-4 pt-1 px-2 text-[13px] text-muted leading-relaxed">{pair.answer}</div>
                                )}
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </>
    );
}
