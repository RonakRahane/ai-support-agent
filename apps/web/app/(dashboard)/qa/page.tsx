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
            <TopBar title="Q&A" subtitle="Add question-answer pairs to train your AI agent." />
            <div className="p-7 max-w-2xl flex flex-col gap-6">
                <div className="bg-white border border-stone-200 rounded-xl p-6">
                    <h2 className="text-sm font-semibold text-stone-900 mb-1">Add a Q&A pair</h2>
                    <p className="text-xs text-stone-400 mb-4 leading-relaxed">
                        Provide a question and its answer. The AI will use this for direct matching.
                    </p>
                    <div className="mb-3.5">
                        <label className="block text-xs font-medium text-stone-500 mb-1.5">Question</label>
                        <input
                            type="text"
                            placeholder="e.g., How do I cancel my subscription?"
                            value={newQ}
                            onChange={(e) => setNewQ(e.target.value)}
                            className="w-full px-3 py-2.5 border border-stone-200 rounded-lg bg-stone-50 text-[13px] outline-none transition-all focus:border-stone-400 focus:ring-2 focus:ring-stone-100 placeholder:text-stone-400"
                        />
                    </div>
                    <div className="mb-3.5">
                        <label className="block text-xs font-medium text-stone-500 mb-1.5">Answer</label>
                        <textarea
                            placeholder="Provide a clear, complete answer..."
                            value={newA}
                            onChange={(e) => setNewA(e.target.value)}
                            className="w-full px-3 py-2.5 border border-stone-200 rounded-lg bg-stone-50 text-[13px] outline-none resize-y leading-relaxed transition-all focus:border-stone-400 focus:ring-2 focus:ring-stone-100 placeholder:text-stone-400"
                            rows={4}
                        />
                    </div>
                    <div className="flex justify-end mt-1">
                        <button
                            onClick={addPair}
                            className="flex items-center gap-1.5 px-4 py-2 bg-stone-900 text-white rounded-lg text-xs font-semibold hover:bg-stone-800 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                            disabled={!newQ.trim() || !newA.trim()}
                        >
                            <Plus size={15} />
                            Add pair
                        </button>
                    </div>
                </div>

                <div className="bg-white border border-stone-200 rounded-xl p-6">
                    <div className="flex items-center justify-between mb-3">
                        <h2 className="text-sm font-semibold text-stone-900">Existing Q&A pairs</h2>
                        <span className="text-[10px] font-semibold text-stone-400 bg-stone-50 px-2.5 py-0.5 rounded-full ring-1 ring-stone-200">
                            {pairs.length} pairs
                        </span>
                    </div>
                    <div className="divide-y divide-stone-100">
                        {pairs.map((pair) => (
                            <div key={pair.id}>
                                <button
                                    className="w-full flex items-center justify-between py-3.5 text-left cursor-pointer"
                                    onClick={() => setExpandedId(expandedId === pair.id ? null : pair.id)}
                                >
                                    <span className="text-[13px] text-stone-700 font-medium">{pair.question}</span>
                                    <div className="flex items-center gap-1.5 shrink-0 ml-3">
                                        <span className="p-1 text-stone-400 rounded-md hover:bg-red-50 hover:text-red-500 transition-colors" onClick={(e) => { e.stopPropagation(); removePair(pair.id); }}>
                                            <Trash2 size={13} />
                                        </span>
                                        <ChevronDown size={15} className={`text-stone-400 transition-transform duration-200 ${expandedId === pair.id ? 'rotate-180' : ''}`} />
                                    </div>
                                </button>
                                {expandedId === pair.id && (
                                    <div className="pb-3.5 text-xs text-stone-500 leading-relaxed">{pair.answer}</div>
                                )}
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </>
    );
}
