'use client';

import { Dialog, DialogActions } from '@repo/ui/dialog';
import { Button } from '@repo/ui/button';

export function UnsavedChangesDialog({
    open,
    what,
    saving,
    onKeep,
    onDiscard,
    onSave,
}: {
    open: boolean;
    what: string;
    saving: boolean;
    onKeep: () => void;
    onDiscard: () => void;
    onSave?: () => void;
}) {
    return (
        <Dialog open={open} onClose={onKeep} title="You have unsaved changes">
            <p>
                The changes to {what} have not been saved. Leaving now discards them, and there is no
                way to get them back.
            </p>
            <DialogActions>
                {/* First in the DOM so it gets focus: Enter must never trigger the destructive choice. */}
                <Button onClick={onKeep}>Keep editing</Button>
                {onSave && (
                    <Button variant="primary" loading={saving} onClick={onSave}>
                        Save and leave
                    </Button>
                )}
                <Button variant="danger" onClick={onDiscard}>Discard and leave</Button>
            </DialogActions>
        </Dialog>
    );
}
