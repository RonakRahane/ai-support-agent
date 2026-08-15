'use client';

// Delete erases every version, so it is refused while the entry is active.

import { useEffect, useState } from 'react';
import { Button } from '@repo/ui/button';
import { Input, Textarea } from '@repo/ui/field';
import { Spinner } from '@repo/ui/spinner';
import {
    errorMessage,
    MEMORY_LIMITS,
    type AgentMemoryDetail,
    type AgentMemoryEntry,
    type ApiClient,
} from '../../../../lib/api';
import { whenLabel } from '../../../../features/memory/entries';
import { ErrorNote } from './shared';

export function DeleteConfirm({ entry, busy, onCancel, onDelete }: { entry: AgentMemoryEntry; busy: boolean; onCancel: () => void; onDelete: () => Promise<void> }) {
    const [error, setError] = useState<string | null>(null);
    const active = entry.status === 'active';

    return (
        <div className="rounded-lg border border-danger/20 bg-danger/5 p-3.5 space-y-2 text-[13px]">
            <p className="font-medium text-foreground">Delete &ldquo;{entry.title}&rdquo; permanently?</p>
            <p className="text-muted max-w-3xl">This deletes the entry and its history, and cannot be undone. To retire it and keep the history, use Archive instead.</p>
            {active && <p className="text-warning max-w-3xl">This entry is active, so it cannot be deleted. Archive it first.</p>}
            <div className="flex flex-wrap items-center gap-2">
                <Button
                    variant="danger"
                    onClick={() => { setError(null); onDelete().catch((err: unknown) => setError(errorMessage(err))); }}
                    disabled={busy || active}
                >Delete permanently</Button>
                <Button variant="ghost" onClick={onCancel} disabled={busy} className="border border-ghost">Keep it</Button>
            </div>
            {error && <p className="text-danger max-w-3xl">{error}</p>}
        </div>
    );
}

export function DetailsPanel({ api, agentId, entry, busy, onSave }: { api: ApiClient; agentId: string; entry: AgentMemoryEntry; busy: boolean; onSave: (details: string, reason: string) => void }) {
    const [detail, setDetail] = useState<AgentMemoryDetail | null>(null);
    const [details, setDetails] = useState('');
    const [reason, setReason] = useState('');
    const [error, setError] = useState<string | null>(null);
    const editable = entry.status !== 'archived';

    // The list omits details_md, so refetch when updated_at changes.
    useEffect(() => {
        let cancelled = false;
        api.getAgentMemory(agentId, entry.id)
            .then((d) => { if (!cancelled) { setDetail(d); setDetails(d.details_md); } })
            .catch((err: unknown) => { if (!cancelled) setError(errorMessage(err)); });
        return () => { cancelled = true; };
    }, [api, agentId, entry.id, entry.updated_at]);

    if (error) return <div className="border-t border-ghost pt-3"><ErrorNote message={error} /></div>;
    if (!detail) return <div className="border-t border-ghost pt-3"><Spinner size={14} className="text-muted" /></div>;

    return (
        <div className="border-t border-ghost pt-3 space-y-2.5">
            {/* Shown as written: this is the literal text the model reads, and rendering it would hide that. */}
            {editable ? (
                <Textarea value={details} onChange={(e) => setDetails(e.target.value)} rows={8} maxLength={MEMORY_LIMITS.details} spellCheck={false} aria-label="Instructions for the agent" textareaClassName="font-mono" />
            ) : (
                <pre className="font-mono text-[12px] bg-base border border-ghost rounded-lg p-3 overflow-x-auto whitespace-pre-wrap">{detail.details_md}</pre>
            )}
            <p className="text-[11px] text-muted">Instructions for the agent — never a source it can quote.</p>
            {detail.versions.length > 0 && (
                <details className="text-[11px] text-muted">
                    <summary className="cursor-pointer">{detail.versions.length} earlier {detail.versions.length === 1 ? 'version' : 'versions'} — kept for as long as the entry exists</summary>
                    <ul className="mt-2 space-y-1">
                        {detail.versions.map((v) => (
                            <li key={v.version}>v{v.version} · {v.changed_by} · {whenLabel(v.created_at)}{v.change_reason ? ` · ${v.change_reason}` : ''}</li>
                        ))}
                    </ul>
                </details>
            )}
            {editable && (
                <div className="flex flex-wrap items-center gap-2">
                    <Input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} placeholder="Why this change (kept with the entry)" aria-label="Why this change" className="flex-1 min-w-[220px]" />
                    <Button variant="primary" onClick={() => onSave(details, reason)} disabled={busy || details === detail.details_md}>Save changes</Button>
                </div>
            )}
        </div>
    );
}
