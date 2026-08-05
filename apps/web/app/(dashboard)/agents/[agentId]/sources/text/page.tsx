'use client';

import { Card } from '@repo/ui/card';
import { useState } from 'react';
import { Loader2 } from '../../../../../components/glyphs';
import { Input, Textarea } from '@repo/ui/field';
import { useActiveAgentId } from '../../../../../components/layout/AgentContext';
import { IngestionProgressLine } from '../../../../../components/IngestionProgressLine';
import { errorMessage } from '../../../../../lib/api';
import { useApi } from '../../../../../lib/useApi';
import { indexingCostNote } from '../../../../../features/knowledge/prices';
import { useKnowledgePrices } from '../../../../../features/knowledge/useKnowledgePrices';

export default function TextPage() {
    const api = useApi();
    const activeAgentId = useActiveAgentId();
    const [text, setText] = useState('');
    const [title, setTitle] = useState('');
    const [saving, setSaving] = useState(false);
    const prices = useKnowledgePrices();
    const [status, setStatus] = useState<{ type: 'success' | 'error' | 'info'; message: string } | null>(null);
    const [trackedSourceId, setTrackedSourceId] = useState<string | null>(null);

    const handleSave = async () => {
        if (!text.trim()) return;

        setSaving(true);
        setStatus(null);

        try {
            const data = await api.createTextSource(
                activeAgentId ?? '', title.trim() || 'Pasted Text', text,
            );
            setStatus({
                type: 'info',
                message: `Saved "${data.title}". Indexing it now — this page will say when it is searchable.`,
            });
            setTrackedSourceId(data.source_id ?? null);
            setText('');
            setTitle('');
        } catch (err) {
            setStatus({ type: 'error', message: errorMessage(err) });
        }

        setSaving(false);
    };

    return (
        <>
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-[900px] mx-auto space-y-4 sm:space-y-6">
                <div className="mb-8 pt-2">
                    <h2 className="text-[14px] font-medium tracking-tight text-foreground">
                        Text Data
                    </h2>
                    <p className="text-[13px] text-muted mt-1 font-medium">Paste anything the agent should know: a policy, opening hours, a price list.</p>
                </div>

                <Card padding="lg" className="max-w-3xl">
                    <h2 className="text-sm font-medium tracking-tight text-foreground mb-1">Add text data</h2>
                    <p className="text-[13px] text-muted mb-6 leading-relaxed">
                        Paste any relevant text content such as FAQs, knowledge base articles, or support documentation.
                        {prices && <> {indexingCostNote(prices)}</>}
                    </p>

                    <Input
                        className="mb-4"
                        label="Title (optional)"
                        placeholder="e.g. Refund Policy, Product FAQ…"
                        value={title}
                        onChange={(e) => setTitle(e.target.value)}
                    />

                    <Textarea
                        label="Content"
                        placeholder="Paste your text here…"
                        value={text}
                        onChange={(e) => setText(e.target.value)}
                        rows={14}
                        textareaClassName="leading-relaxed"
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
                            : status.type === 'info'
                                ? 'bg-slate-50 text-slate-700 border border-slate-200'
                                : 'bg-red-50 text-red-700 border border-red-200'
                            }`}>
                            {status.message}
                        </div>
                    )}

                    {trackedSourceId && (
                        // No onDone that clears the id: it would hide the outcome the moment indexing finishes.
                        <IngestionProgressLine sourceId={trackedSourceId} />
                    )}
                </Card>
            </div>
        </>
    );
}
