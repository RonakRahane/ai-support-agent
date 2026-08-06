'use client';

import { Card } from '@repo/ui/card';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { FileText, Loader2, Sparkles } from '../../../../../components/glyphs';
import { Select } from '@repo/ui/field';

import {
    errorMessage,
    type ApiClient, type DocumentSummary, type QAStatus,
} from '../../../../../lib/api';
import {
    ErrorNote, POLL_MS, PRIMARY, STATUSES, STATUS_ORDER, WATCH_MS, chip,
} from './shared';

// No hand-written pairs: every pair must cite a document chunk, which the database enforces.
export function GroundingNote({ textHref }: { textHref: string }) {
    return (
        <Card className="flex gap-3">
            <FileText size={16} className="text-info shrink-0 mt-0.5" />
            <div>
                <p className="text-[13px] font-medium text-foreground">Every pair comes from one of your documents, or from your team's replies to customers.</p>
                <p className="text-[13px] text-muted mt-1.5 max-w-3xl">
                    To add an answer that is not in a document yet, paste it on <Link href={textHref} className="text-foreground underline underline-offset-2">Add text</Link> and generate pairs from it.
                </p>
            </div>
        </Card>
    );
}

export function useGenerationWatch(reload: () => Promise<void>) {
    const [until, setUntil] = useState<number | null>(null);
    useEffect(() => {
        if (until === null) return;
        const timer = setInterval(() => {
            if (Date.now() > until) { setUntil(null); return; }
            void reload();
        }, POLL_MS);
        return () => clearInterval(timer);
    }, [until, reload]);
    return { watching: until !== null, watch: () => setUntil(Date.now() + WATCH_MS) };
}

export function QueueTabs({ counts, status, onSelect }: { counts: Record<QAStatus, number>; status: QAStatus; onSelect: (s: QAStatus) => void }) {
    return (
        <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
                {STATUS_ORDER.map((key) => (
                    <button key={key} onClick={() => onSelect(key)} className={chip(status === key)}>
                        {STATUSES[key].label} <span className="text-muted">{counts[key] ?? 0}</span>
                    </button>
                ))}
            </div>
            <p className="text-[13px] text-muted max-w-3xl">{STATUSES[status].note}</p>
        </div>
    );
}

export function SourceFilter({ docs, value, onChange }: { docs: DocumentSummary[]; value: string; onChange: (v: string) => void }) {
    const cited = docs.filter((d) => d.source_type !== 'qa');
    if (cited.length === 0) return null;
    return (
        <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="qa-source-filter" className="text-xs text-muted">From document</label>
            <Select
                id="qa-source-filter"
                value={value}
                onChange={(e) => onChange(e.target.value)}
                options={[
                    { value: '', label: 'Every document' },
                    ...cited.map((d) => ({ value: d.id, label: d.title })),
                ]}
            />
        </div>
    );
}

export function GeneratePanel({ api, docs, cap, textHref, onQueued }: { api: ApiClient; docs: DocumentSummary[]; cap: number; textHref: string; onQueued: (message: string) => void }) {
    const [chosen, setChosen] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);

    // Only ready, non-Q&A sources: Q&A would feed the agent its own output, and an indexing one is about to change.
    const ready = docs.filter((d) => d.status === 'READY' && d.source_type !== 'qa');
    const processing = docs.filter((d) => d.source_type !== 'qa' && d.status !== 'READY' && d.status !== 'FAILED');
    const selected = chosen && ready.some((d) => d.id === chosen) ? chosen : ready[0]?.id ?? '';

    const submit = async () => {
        setBusy(true);
        setError(null);
        try {
            const accepted = await api.generateQAPairs(selected);
            const waiting = accepted.pending > 0 ? ` ${accepted.pending} of this document's ${accepted.cap} review slots were already taken.` : '';
            onQueued(`${accepted.message}${waiting}`);
        } catch (err) {
            setError(errorMessage(err));
        } finally { setBusy(false); }
    };

    return (
        <Card className="space-y-3">
            <div className="flex flex-wrap items-center gap-3">
                <Sparkles size={15} className="text-info" />
                <label htmlFor="qa-generate-source" className="text-[13px] font-medium text-foreground">Generate from</label>
                <Select
                    id="qa-generate-source"
                    value={selected}
                    onChange={(e) => setChosen(e.target.value)}
                    disabled={ready.length === 0}
                    options={ready.length === 0
                        ? [{ value: '', label: 'No document is ready' }]
                        : ready.map((d) => ({ value: d.id, label: d.title }))}
                />
                <button onClick={submit} disabled={busy || !selected} className={PRIMARY}>{busy ? 'Starting…' : 'Generate pairs'}</button>
                {busy && <Loader2 size={14} className="text-muted animate-spin" />}
            </div>
            <p className="text-xs text-muted max-w-3xl">
                Generates pairs from one document at a time. Up to {cap} pairs from a document can wait for review — work through them, then generate again.
                {processing.length > 0 && ` ${processing.length} ${processing.length === 1 ? 'document is' : 'documents are'} still processing.`}
            </p>
            {ready.length === 0 && (
                <p className="text-[13px] text-muted max-w-3xl">Nothing to generate from yet. Add a <Link href={textHref} className="text-foreground underline underline-offset-2">text source</Link> or upload a document, and come back once it is indexed.</p>
            )}
            {error && <ErrorNote message={error} />}
        </Card>
    );
}
