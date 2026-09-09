'use client';

import { useCallback, useEffect, useState } from 'react';
import { Check, Loader2 } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Input } from '@repo/ui/field';

import { errorMessage, type Viewer } from '../../lib/api';
import { MAX_NAME_LENGTH, checkName, workspacePatch } from '../../features/account/workspace';
import { UnsavedChangesDialog } from '../../components/UnsavedChangesDialog';
import { useUnsavedChanges } from '../../features/unsavedChanges';
import { useApi } from '../../lib/useApi';

const COMMON_ZONES = [
    'UTC', 'Europe/London', 'Europe/Berlin', 'America/New_York', 'America/Chicago',
    'America/Los_Angeles', 'Asia/Kolkata', 'Asia/Singapore', 'Asia/Tokyo',
    'Australia/Sydney',
];

export function WorkspaceIdentity() {
    const api = useApi();

    const [viewer, setViewer] = useState<Viewer | null>(null);
    const [name, setName] = useState('');
    const [zone, setZone] = useState('');
    const [saving, setSaving] = useState(false);
    const [saved, setSaved] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [loadError, setLoadError] = useState<string | null>(null);

    const adopt = useCallback((row: Viewer) => {
        setViewer(row);
        setName(row.workspace_name ?? '');
        setZone(row.display_timezone);
    }, []);

    useEffect(() => {
        let cancelled = false;
        api.getViewer()
            .then((row) => { if (!cancelled) adopt(row); })
            .catch((err: unknown) => { if (!cancelled) setLoadError(errorMessage(err)); });
        return () => { cancelled = true; };
    }, [api, adopt]);

    const verdict = checkName(name);
    const patch = workspacePatch(name, zone, viewer);
    const changed = patch !== null;
    const leaving = useUnsavedChanges(changed);

    const save = async () => {
        if (!patch) return;
        setSaving(true);
        setError(null);
        setSaved(false);
        try {
            const updated = await api.updateWorkspace(patch);
            adopt(updated);
            setSaved(true);
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setSaving(false);
        }
    };

    if (loadError) {
        return (
            <p className="text-[12px] text-danger">
                Your workspace settings could not be loaded: {loadError}. Reload the page to try again.
            </p>
        );
    }

    return (
        <div className="space-y-4">
            <Input
                label="Workspace name"
                hint={
                    verdict.save && verdict.note
                        ? verdict.note
                        : `What this account is called in the sidebar. Up to ${MAX_NAME_LENGTH} characters.`
                }
                error={verdict.save ? undefined : verdict.reason}
                value={name}
                onChange={(event) => { setName(event.target.value); setSaved(false); }}
                placeholder={viewer?.email ?? 'Your company'}
                disabled={viewer === null}
            />

            <Input
                label="Display timezone"
                hint="Dashboard days start at midnight in this timezone."
                list="workspace-timezones"
                value={zone}
                onChange={(event) => { setZone(event.target.value); setSaved(false); }}
                placeholder="UTC"
                disabled={viewer === null}
            />
            <datalist id="workspace-timezones">
                {COMMON_ZONES.map((z) => <option key={z} value={z} />)}
            </datalist>

            {error && <p className="text-[12px] text-danger">{error}</p>}

            <div className="flex items-center gap-3">
                <Button
                    variant="primary"
                    onClick={() => void save()}
                    disabled={!changed || !verdict.save || saving || viewer === null}
                    loading={saving}
                >
                    Save changes
                </Button>
                {saving && <Loader2 size={13} className="animate-spin text-muted" />}
                {saved && !changed && (
                    <span className="flex items-center gap-1.5 text-[12px] text-success">
                        <Check size={13} /> Saved
                    </span>
                )}
            </div>

            <UnsavedChangesDialog
                open={leaving.pending !== null}
                what="the workspace name and timezone"
                saving={saving}
                onKeep={leaving.keep}
                onDiscard={leaving.discard}
                onSave={verdict.save ? () => void save() : undefined}
            />
        </div>
    );
}
