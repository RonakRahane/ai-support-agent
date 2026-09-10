'use client';

import { useEffect, useState, type ReactNode } from 'react';
import { Button } from '@repo/ui/button';
import { Dialog, DialogActions } from '@repo/ui/dialog';
import { DELETE_COPY, type DeleteKind } from '../../features/deletes/rows';
import { useRowDelete, type RowDeleteFlow, type RowDeleteHandlers } from '../../features/deletes/useRowDelete';
import { errorMessage } from '../../lib/api';

export function ConfirmDelete({ kind, target, onClose, onConfirm }: {
    kind: DeleteKind;
    target: string | null;
    onClose: () => void;
    onConfirm: () => Promise<void>;
}) {
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const copy = DELETE_COPY[kind];
    const open = target !== null;

    useEffect(() => { if (open) setError(null); }, [open]);

    const confirm = async () => {
        setBusy(true);
        setError(null);
        try {
            await onConfirm();
            onClose();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusy(false);
        }
    };

    return (
        <Dialog open={open} onClose={() => { if (!busy) onClose(); }} title={copy.title(target ?? undefined)}>
            <p>{copy.body}</p>
            {error && <p className="mt-3 text-danger" role="alert">{error}</p>}
            <DialogActions>
                <Button variant="ghost" onClick={onClose} disabled={busy} className="border border-ghost">Keep it</Button>
                <Button variant="danger" onClick={confirm} loading={busy}>{copy.confirm}</Button>
            </DialogActions>
        </Dialog>
    );
}

// A list's delete flow with its confirm dialog; render `dialog` once on the page.
export function useConfirmDelete(
    kind: DeleteKind,
    remove: (id: string) => Promise<unknown>,
    handlers: RowDeleteHandlers,
): RowDeleteFlow & { dialog: ReactNode } {
    const flow = useRowDelete(remove, handlers);
    const dialog = <ConfirmDelete kind={kind} target={flow.target} onClose={flow.cancel} onConfirm={flow.confirm} />;
    return { ...flow, dialog };
}
