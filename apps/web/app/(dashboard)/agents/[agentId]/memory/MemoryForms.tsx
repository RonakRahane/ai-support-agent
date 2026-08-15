'use client';

import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Input, Select, Textarea } from '@repo/ui/field';
import {
    errorMessage,
    MEMORY_LIMITS,
    type AgentMemoryImportReport,
    type ApiClient,
} from '../../../../lib/api';
import { SECTIONS, type Section } from '../../../../features/memory/entries';
import { ErrorNote } from './shared';

export function CreateForm({ api, agentId, onCreated }: { api: ApiClient; agentId: string; onCreated: (title: string) => void }) {
    const [section, setSection] = useState<Section>('preference');
    const [title, setTitle] = useState('');
    const [summary, setSummary] = useState('');
    const [details, setDetails] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const submit = async () => {
        setBusy(true);
        setError(null);
        try {
            const entry = await api.createAgentMemory(agentId, {
                section, title: title.trim(), summary: summary.trim(), details_md: details.trim(),
            });
            onCreated(entry.title);
        } catch (err) { setError(errorMessage(err)); }
        finally { setBusy(false); }
    };

    return (
        <div className="border-t border-ghost pt-4 space-y-3">
            <div className="flex flex-wrap items-center gap-2">
                <label htmlFor="memory-section" className="text-[13px] font-medium text-foreground">Section</label>
                <Select
                    id="memory-section"
                    value={section}
                    onChange={(e) => setSection(e.target.value as Section)}
                    options={(Object.keys(SECTIONS) as Section[]).map((key) => ({ value: key, label: SECTIONS[key].label }))}
                />
                <span className="text-xs text-muted">{SECTIONS[section].blurb}</span>
            </div>
            <Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={MEMORY_LIMITS.title} placeholder="Title — what this entry is about" aria-label="Title" />
            <Textarea value={summary} onChange={(e) => setSummary(e.target.value)} maxLength={MEMORY_LIMITS.summary} rows={2} placeholder="Summary — one or two sentences, shown in this list" aria-label="Summary" />
            <Textarea value={details} onChange={(e) => setDetails(e.target.value)} maxLength={MEMORY_LIMITS.details} rows={6} spellCheck={false} placeholder="Instructions for the agent (markdown, optional). Behaviour only — never a fact it would need to cite." aria-label="Instructions for the agent" textareaClassName="font-mono" />
            <p className="text-[13px] text-muted max-w-3xl">This is saved as a <span className="text-foreground font-medium">proposal</span> in Needs review. It changes no answers until you approve it.</p>
            <p className="text-[13px] text-muted max-w-3xl">Guidance changes <span className="text-foreground font-medium">how</span> the agent answers, not what it knows. For a fact — a price, opening hours, a policy — write it in <span className="text-foreground font-medium">Notes</span>.</p>
            {error && <ErrorNote message={error} />}
            <Button variant="primary" onClick={submit} disabled={!title.trim() || !summary.trim()} loading={busy}>
                {busy ? 'Saving…' : 'Save as proposal'}
            </Button>
        </div>
    );
}

export function ImportPanel({ api, agentId, onImported }: { api: ApiClient; agentId: string; onImported: (report: AgentMemoryImportReport) => void }) {
    const [bundle, setBundle] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const tooLong = bundle.length > MEMORY_LIMITS.importChars;

    const pick = async (file: File | undefined) => {
        if (!file) return;
        setError(null);
        const text = await file.text();
        if (text.length > MEMORY_LIMITS.importChars) {
            // Refused, not truncated: cutting at the limit would import half an entry as if it were whole.
            setError(`That file is ${text.length.toLocaleString()} characters and the limit is ${MEMORY_LIMITS.importChars.toLocaleString()}. It was not loaded — split the bundle and import it in parts.`);
            return;
        }
        setBundle(text);
    };

    const submit = async () => {
        setBusy(true);
        setError(null);
        try { onImported(await api.importAgentMemory(agentId, bundle)); }
        catch (err) { setError(errorMessage(err)); }
        finally { setBusy(false); }
    };

    return (
        <div className="border-t border-ghost pt-4 space-y-3">
            <input type="file" accept=".md,.markdown,.txt,text/markdown,text/plain" onChange={(e) => pick(e.target.files?.[0])} className="text-xs text-muted file:mr-3 file:px-3 file:py-1.5 file:text-xs file:rounded-lg file:border file:border-ghost file:bg-surface-hover file:text-foreground file:cursor-pointer" />
            <Textarea value={bundle} onChange={(e) => setBundle(e.target.value)} rows={8} spellCheck={false} placeholder="Or paste a bundle — the markdown the export button produces." aria-label="Memory bundle" textareaClassName="font-mono" />
            <p className="text-[13px] text-muted max-w-3xl">Imported entries arrive as proposals for you to review. An entry with the same section and title as an existing one replaces its text, and the old version is kept. Up to {MEMORY_LIMITS.importEntries} entries and {MEMORY_LIMITS.importChars.toLocaleString()} characters per import.</p>
            <div className="flex flex-wrap items-center gap-3">
                <Button variant="primary" onClick={submit} disabled={!bundle.trim() || tooLong} loading={busy}>{busy ? 'Importing…' : 'Import bundle'}</Button>
                <span className="text-xs font-mono text-muted">{bundle.length.toLocaleString()} / {MEMORY_LIMITS.importChars.toLocaleString()} chars</span>
            </div>
            {tooLong && <p className="text-xs text-warning">Too long to import. Split the bundle into smaller parts.</p>}
            {error && <ErrorNote message={error} />}
        </div>
    );
}
