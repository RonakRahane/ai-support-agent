'use client';

// A conflicting save never touches the draft; background re-reads skip an editor holding changes.

import { useCallback, useEffect, useState } from 'react';
import { Loading } from '@repo/ui/spinner';
import { ApiError, errorMessage, type AgentNotes, type ApiClient } from '../../../../lib/api';
import { NotesEditor } from './NotesEditor';
import { RememberBox } from './RememberBox';
import { ErrorNote } from './shared';
import { useQuietReread } from '../../../../lib/useLiveRefresh';

function useLeaveWarning(active: boolean) {
    useEffect(() => {
        if (!active) return;
        const keep = (event: BeforeUnloadEvent) => { event.preventDefault(); };
        window.addEventListener('beforeunload', keep);
        return () => window.removeEventListener('beforeunload', keep);
    }, [active]);
}

export function NotesPanel({ api, agentId, refreshSignal }: { api: ApiClient; agentId: string; refreshSignal: number }) {
    const [notes, setNotes] = useState<AgentNotes | null>(null);
    const [draft, setDraft] = useState('');
    const [loadError, setLoadError] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);
    const [saveError, setSaveError] = useState<string | null>(null);
    const [conflict, setConflict] = useState<AgentNotes | null>(null);

    const dirty = notes !== null && draft !== notes.content_md;

    const accept = useCallback((next: AgentNotes) => {
        setNotes(next);
        setDraft(next.content_md);
        setConflict(null);
        setSaveError(null);
    }, []);

    const load = useCallback(async (fresh = false) => {
        setLoadError(null);
        try { accept(await api.getAgentNotes(agentId, { fresh })); }
        catch (err) { setLoadError(errorMessage(err)); }
    }, [api, agentId, accept]);

    useEffect(() => { void load(); }, [load]);

    // Reload when guidance moves into the notes, unless the merchant is mid-edit.
    useEffect(() => {
        if (refreshSignal > 0 && !dirty) void load(true);
        // eslint-disable-next-line react-hooks/exhaustive-deps -- only a new signal reloads, never a keystroke
    }, [refreshSignal]);

    useQuietReread(agentId, (id) => api.getAgentNotes(id, { fresh: true }), accept, () => !dirty && !saving && conflict === null, { poll: true });
    useLeaveWarning(dirty);

    const save = useCallback(async (baseVersion: number) => {
        setSaving(true);
        setSaveError(null);
        try {
            accept(await api.saveAgentNotes(agentId, draft, baseVersion));
        } catch (err) {
            if (err instanceof ApiError && err.isConflict) {
                const latest = await api.getAgentNotes(agentId, { fresh: true }).catch(() => null);
                if (latest) setConflict(latest);
                else setSaveError('These notes were changed after you opened them. Reload the page to see the saved version.');
            } else {
                setSaveError(errorMessage(err));
            }
        } finally {
            setSaving(false);
        }
    }, [api, agentId, draft, accept]);

    if (loadError && !notes) return <ErrorNote message={loadError} onRetry={() => void load(true)} />;
    if (!notes) return <Loading />;

    return (
        <div className="grid grid-cols-1 gap-4 sm:gap-6 lg:grid-cols-[minmax(0,1fr)_320px] lg:items-start">
            <NotesEditor
                notes={notes}
                draft={draft}
                onDraft={setDraft}
                dirty={dirty}
                saving={saving}
                error={saveError}
                conflict={conflict}
                onSave={() => void save(notes.version)}
                onDiscard={() => accept(notes)}
                onKeepMine={() => conflict && void save(conflict.version)}
                onUseSaved={() => conflict && accept(conflict)}
            />
            <div className="order-first lg:order-none">
                <RememberBox
                    disabled={dirty || saving || conflict !== null}
                    onRemember={async (text) => { accept(await api.rememberAgentNote(agentId, text)); }}
                />
            </div>
        </div>
    );
}
