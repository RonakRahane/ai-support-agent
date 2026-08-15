'use client';

import { Card } from '@repo/ui/card';
import { useState } from 'react';
import { FilePen, Trash2 } from '../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Spinner } from '@repo/ui/spinner';
import type { AgentMemoryEntry, ApiClient } from '../../../../lib/api';
import { SECTIONS, whenLabel } from '../../../../features/memory/entries';
import { DeleteConfirm, DetailsPanel } from './MemoryDetails';

function ProvenanceLine({ entry }: { entry: AgentMemoryEntry }) {
    if (entry.provenance?.kind === 'manual') {
        return <span title="Typed by a person, not learned from a conversation">Written by {entry.provenance.author || 'a teammate'}</span>;
    }
    const thread = entry.provenance?.thread_id;
    return <span title={thread ?? undefined}>Learned from conversation {thread ? thread.slice(0, 8) : 'unknown'}</span>;
}

const TAG = 'text-[11px] font-medium px-2 py-0.5 rounded-full border border-ghost bg-base text-muted';

export function MemoryCard({ api, agentId, entry, busy, onActivate, onArchive, onMoveToNotes, onDelete, onSave }: { api: ApiClient; agentId: string; entry: AgentMemoryEntry; busy: boolean; onActivate: () => void; onArchive: () => void; onMoveToNotes: () => void; onDelete: () => Promise<void>; onSave: (details: string, reason: string) => void }) {
    const [open, setOpen] = useState(false);
    const [confirming, setConfirming] = useState(false);
    const meta = SECTIONS[entry.section];

    return (
        <Card as="li" className="space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                        <span title={meta.blurb} className={TAG}>{meta.label}</span>
                        {entry.provenance?.kind === 'manual' && <span className={TAG}>Written by hand</span>}
                        <h3 className="text-[14px] font-medium text-foreground">{entry.title}</h3>
                    </div>
                    <p className="text-[13px] text-muted mt-1.5 max-w-3xl">{entry.summary}</p>
                </div>
                <span className="text-xs font-mono text-muted shrink-0">{entry.token_estimate} tok</span>
            </div>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-muted">
                <ProvenanceLine entry={entry} />
                <span>Confidence {(entry.confidence * 100).toFixed(0)}%</span>
                <span>In {entry.included_count} prompts</span>
                <span>Last included {whenLabel(entry.last_included_at)}</span>
                {entry.activated_by && <span>Approved by {entry.activated_by}</span>}
            </div>
            <div className="flex flex-wrap items-center gap-2">
                {entry.status === 'proposed' && (
                    <Button variant="primary" onClick={onActivate} disabled={busy}>Approve &amp; activate</Button>
                )}
                {entry.status !== 'archived' && <Button variant="ghost" onClick={onArchive} disabled={busy} className="border border-ghost">Archive</Button>}
                {entry.status !== 'archived' && (
                    <Button variant="ghost" onClick={onMoveToNotes} disabled={busy} className="border border-ghost" icon={<FilePen size={13} />}
                        title="Makes this a notes section the agent can cite, and takes it out of every prompt">Move to notes</Button>
                )}
                <Button variant="ghost" onClick={() => setOpen((v) => !v)} className="border border-ghost">{open ? 'Hide details' : 'Details'}</Button>
                <Button variant="ghost" onClick={() => setConfirming((v) => !v)} disabled={busy} className="border border-ghost hover:text-danger" icon={<Trash2 size={13} />}>Delete</Button>
                {busy && <Spinner size={14} className="text-muted" />}
            </div>
            {confirming && <DeleteConfirm entry={entry} busy={busy} onCancel={() => setConfirming(false)} onDelete={onDelete} />}
            {open && <DetailsPanel api={api} agentId={agentId} entry={entry} busy={busy} onSave={onSave} />}
        </Card>
    );
}
