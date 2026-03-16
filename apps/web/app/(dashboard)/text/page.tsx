'use client';

import { useState } from 'react';
import { useAuth } from '@clerk/nextjs';
import { Loader2, Check } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export default function TextPage() {
    const { getToken } = useAuth();
    const [text, setText] = useState('');
    const [title, setTitle] = useState('');
    const [saving, setSaving] = useState(false);
    const [status, setStatus] = useState<{ type: 'success' | 'error'; message: string } | null>(null);

    const handleSave = async () => {
        if (!text.trim()) return;

        setSaving(true);
        setStatus(null);

        try {
            const token = await getToken();
            const formData = new FormData();
            formData.append('text', text);
            formData.append('title', title.trim() || 'Pasted Text');

            const res = await fetch(`${API_URL}/api/v1/documents/text`, {
                method: 'POST',
                headers: {
                    Authorization: `Bearer ${token}`,
                },
                body: formData,
            });

            if (res.ok) {
                const data = await res.json();
                setStatus({ type: 'success', message: `✓ Saved "${data.title}" — ${data.chunks_created} chunks created and embedded` });
                setText('');
                setTitle('');
            } else {
                const err = await res.json();
                setStatus({ type: 'error', message: err.detail || 'Failed to save' });
            }
        } catch (err) {
            setStatus({ type: 'error', message: 'Network error — is the API running?' });
        }

        setSaving(false);
    };

    return (
        <>
            <TopBar title="Text" subtitle="Paste custom text to train your AI agent." />
            <div className="p-7 max-w-2xl">
                <div className="bg-white border border-stone-200 rounded-xl p-6">
                    <h2 className="text-sm font-semibold text-stone-900 mb-1">Add text data</h2>
                    <p className="text-xs text-stone-400 mb-4 leading-relaxed">
                        Paste any relevant text content such as FAQs, knowledge base articles, or support documentation.
                    </p>

                    <div className="mb-3.5">
                        <label className="block text-xs font-medium text-stone-500 mb-1.5">Title (optional)</label>
                        <input
                            type="text"
                            placeholder="e.g., Refund Policy, Product FAQ..."
                            value={title}
                            onChange={(e) => setTitle(e.target.value)}
                            className="w-full px-3 py-2.5 border border-stone-200 rounded-lg bg-stone-50 text-[13px] outline-none transition-all focus:border-stone-400 focus:ring-2 focus:ring-stone-100 placeholder:text-stone-400"
                        />
                    </div>

                    <textarea
                        className="w-full px-3.5 py-3 border border-stone-200 rounded-lg bg-stone-50 text-[13px] text-stone-800 outline-none resize-y leading-relaxed transition-colors focus:border-stone-400 focus:ring-2 focus:ring-stone-100 placeholder:text-stone-400"
                        placeholder="Paste your text here..."
                        value={text}
                        onChange={(e) => setText(e.target.value)}
                        rows={14}
                    />

                    <div className="flex items-center justify-between mt-3">
                        <span className="text-[11px] text-stone-400">{text.length} characters</span>
                        <button
                            onClick={handleSave}
                            className="flex items-center gap-1.5 px-5 py-2 bg-stone-900 text-white rounded-lg text-xs font-semibold hover:bg-stone-800 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                            disabled={!text.trim() || saving}
                        >
                            {saving ? (
                                <>
                                    <Loader2 size={13} className="animate-spin" />
                                    Processing...
                                </>
                            ) : (
                                'Save & Train'
                            )}
                        </button>
                    </div>

                    {status && (
                        <div className={`mt-3 px-3 py-2 rounded-lg text-xs ${status.type === 'success'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : 'bg-red-50 text-red-700 border border-red-200'
                            }`}>
                            {status.message}
                        </div>
                    )}
                </div>
            </div>
        </>
    );
}
