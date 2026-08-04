'use client';

import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Dialog, DialogActions } from '@repo/ui/dialog';
import { errorMessage, type DocumentSummary } from '../../lib/api';

export function DeleteDocumentDialog({ doc, onClose, onDelete }: {
    doc: DocumentSummary | null;
    onClose: () => void;
    onDelete: (id: string) => Promise<void>;
}) {
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const confirm = async () => {
        if (!doc) return;
        setBusy(true);
        setError(null);
        try {
            await onDelete(doc.id);
            onClose();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusy(false);
        }
    };

    const indexed = doc?.chunk_count ?? 0;

    return (
        <Dialog open={doc !== null} onClose={() => { if (!busy) onClose(); }} title={`Remove “${doc?.title ?? ''}”?`}>
            <p>
                {indexed > 0
                    ? `The agent stops answering from its ${indexed} indexed ${indexed === 1 ? 'section' : 'sections'} immediately, and any Q&A pairs generated from it are removed with it.`
                    : 'The source and anything generated from it are removed.'}{' '}
                Re-adding it later means indexing it again. This cannot be undone.
            </p>
            {error && <p className="mt-3 text-danger" role="alert">{error}</p>}
            <DialogActions>
                <Button variant="ghost" onClick={onClose} disabled={busy} className="border border-ghost">Keep it</Button>
                <Button variant="danger" onClick={confirm} loading={busy}>Remove source</Button>
            </DialogActions>
        </Dialog>
    );
}
