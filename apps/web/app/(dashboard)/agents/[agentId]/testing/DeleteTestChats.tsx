'use client';

// The server decides what counts as a test chat, so customer chats are never touched.

import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Dialog } from '@repo/ui/dialog';
import { Trash2 } from '../../../../components/glyphs';
import { TypeToConfirm } from '../../../../components/TypeToConfirm';
import { TEST_CHATS_COPY } from '../../../../features/deletes/rows';
import { errorMessage, runToCompletion } from '../../../../lib/api';
import { useApi } from '../../../../lib/useApi';

export function DeleteTestChats({ agentId, disabled, onDeleted }: {
    agentId: string;
    disabled: boolean;
    onDeleted: () => void;
}) {
    const api = useApi();
    const [open, setOpen] = useState(false);
    const [removed, setRemoved] = useState<number | null>(null);
    const [error, setError] = useState<string | null>(null);
    const running = removed !== null;

    const run = async () => {
        setError(null);
        setRemoved(0);
        let total = 0;
        try {
            await runToCompletion(() => api.deleteTestChats(agentId), (page) => {
                total += page.deleted;
                setRemoved(total);
            });
            setOpen(false);
            onDeleted();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setRemoved(null);
        }
    };

    return (
        <>
            <Button
                variant="ghost"
                className="border border-ghost"
                icon={<Trash2 size={14} />}
                disabled={disabled}
                title={disabled ? 'There are no test chats to delete.' : undefined}
                onClick={() => { setError(null); setOpen(true); }}
            >
                {TEST_CHATS_COPY.label}
            </Button>
            <Dialog open={open} onClose={() => { if (!running) setOpen(false); }} title={TEST_CHATS_COPY.title}>
                <p>{TEST_CHATS_COPY.body}</p>
                {error && <p className="mt-3 text-danger" role="alert">{error}</p>}
                <div className="mt-4">
                    <TypeToConfirm
                        phrase={TEST_CHATS_COPY.phrase}
                        busy={running}
                        onCancel={() => setOpen(false)}
                        onConfirm={() => void run()}
                    />
                </div>
                {running && removed > 0 && (
                    <p className="mt-3 text-[12px] tabular-nums text-muted" aria-live="polite">
                        {removed.toLocaleString()} removed so far. Leave this page open.
                    </p>
                )}
            </Dialog>
        </>
    );
}
