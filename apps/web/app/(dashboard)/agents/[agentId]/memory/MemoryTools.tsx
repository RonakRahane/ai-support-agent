'use client';

import { useState } from 'react';
import { BookOpen, Download, Plus, Upload } from '../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Spinner } from '@repo/ui/spinner';
import { errorMessage, type AgentMemoryImportReport, type ApiClient } from '../../../../lib/api';
import { exportFilename, type Status } from '../../../../features/memory/entries';
import { CreateForm, ImportPanel } from './MemoryForms';
import { ImportReport } from './ImportReport';
import { ErrorNote } from './shared';

export function MemoryTools({ api, agentId, agentName, onChanged, onFocusReview, onOpenNotes }: { api: ApiClient; agentId: string; agentName: string; onChanged: () => Promise<void>; onFocusReview: () => void; onOpenNotes: () => void }) {
    const [panel, setPanel] = useState<'create' | 'import' | null>(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [report, setReport] = useState<AgentMemoryImportReport | null>(null);
    const [created, setCreated] = useState<string | null>(null);

    const download = async (status?: Status) => {
        setBusy(true);
        setError(null);
        try {
            const markdown = await api.exportAgentMemory(agentId, status);
            const url = URL.createObjectURL(new Blob([markdown], { type: 'text/markdown;charset=utf-8' }));
            const link = document.createElement('a');
            link.href = url;
            link.download = exportFilename(agentName, status);
            // Attach before click(): Firefox ignores a click on a detached anchor.
            document.body.appendChild(link);
            link.click();
            link.remove();
            // Revoked on the next tick: revoking right after click() can cancel the download in Safari.
            setTimeout(() => URL.revokeObjectURL(url), 0);
        } catch (err) { setError(errorMessage(err)); }
        finally { setBusy(false); }
    };

    const toggle = (next: 'create' | 'import') => { setPanel((p) => (p === next ? null : next)); setError(null); setCreated(null); setReport(null); };

    return (
        <Card className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
                <Button variant={panel === 'create' ? 'primary' : 'ghost'} onClick={() => toggle('create')} icon={<Plus size={13} />} className="border border-ghost">Write an entry</Button>
                <Button variant="ghost" onClick={onOpenNotes} icon={<BookOpen size={13} />} className="border border-ghost" title="Facts belong in Notes, where the agent looks them up and cites them">Add a fact</Button>
                <Button variant={panel === 'import' ? 'primary' : 'ghost'} onClick={() => toggle('import')} icon={<Upload size={13} />} className="border border-ghost">Import a bundle</Button>
                <span className="w-px h-5 bg-ghost mx-1" />
                <Button variant="ghost" onClick={() => download()} disabled={busy} icon={<Download size={13} />} className="border border-ghost">Export all</Button>
                <Button variant="ghost" onClick={() => download('active')} disabled={busy} className="border border-ghost">Export active only</Button>
                {busy && <Spinner size={14} className="text-muted" />}
            </div>
            <p className="text-xs text-muted max-w-3xl">Export downloads a markdown file you can import again. &ldquo;All&rdquo; includes archived entries.</p>
            {error && <ErrorNote message={error} />}
            {created && <p className="text-[13px] text-success">Saved &ldquo;{created}&rdquo; to <button onClick={onFocusReview} className="underline underline-offset-2">Needs review</button>. It is not in the prompt yet.</p>}
            {panel === 'create' && (
                <CreateForm
                    api={api}
                    agentId={agentId}
                    onCreated={async (title) => { setCreated(title); setPanel(null); await onChanged(); onFocusReview(); }}
                />
            )}
            {panel === 'import' && (
                <ImportPanel
                    api={api}
                    agentId={agentId}
                    onImported={async (result) => { setReport(result); setPanel(null); await onChanged(); }}
                />
            )}
            {report && <ImportReport report={report} onDismiss={() => setReport(null)} onFocusReview={onFocusReview} />}
        </Card>
    );
}
