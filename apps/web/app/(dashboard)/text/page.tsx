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
            <TopBar title="" subtitle="" />
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-4xl mx-auto space-y-6">
                {/* Midday Header */}
                <div className="mb-8 pt-2">
                    <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Text Data
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">Paste custom text to train your AI agent.</p>
                </div>

                <div className="bg-surface border border-ghost rounded-xl p-8 max-w-3xl">
                    <h2 className="text-sm font-medium tracking-tight text-foreground mb-1">Add text data</h2>
                    <p className="text-[13px] text-muted mb-6 leading-relaxed">
                        Paste any relevant text content such as FAQs, knowledge base articles, or support documentation.
                    </p>

                    <div className="mb-4">
                        <label className="block text-xs font-medium text-muted mb-2">Title (optional)</label>
                        <input
                            type="text"
                            placeholder="e.g., Refund Policy, Product FAQ..."
                            value={title}
                            onChange={(e) => setTitle(e.target.value)}
                            className="w-full px-3 py-2 border border-ghost rounded-xl bg-base text-[13px] text-foreground outline-none transition-all focus:border-subtle focus:bg-surface-hover placeholder:text-muted"
                        />
                    </div>

                    <textarea
                        className="w-full px-3.5 py-3 border border-ghost rounded-xl bg-base text-[13px] text-foreground outline-none resize-y leading-relaxed transition-colors focus:border-subtle focus:bg-surface-hover placeholder:text-muted"
                        placeholder="Paste your text here..."
                        value={text}
                        onChange={(e) => setText(e.target.value)}
                        rows={14}
                    />

                    <div className="flex items-center justify-between mt-4 border-t border-ghost pt-4">
                        <span className="text-[12px] text-muted">{text.length} characters</span>
                        <button
                            onClick={handleSave}
                            className="flex items-center gap-1.5 px-4 py-2 bg-button text-button-text rounded-xl text-[13px] font-medium hover:opacity-90 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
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
                        <div className={`mt-3 px-3 py-2 rounded-xl text-xs ${status.type === 'success'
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
