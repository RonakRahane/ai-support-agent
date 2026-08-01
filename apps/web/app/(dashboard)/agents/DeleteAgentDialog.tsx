'use client';

import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Dialog, DialogActions } from '@repo/ui/dialog';
import { errorMessage } from '../../lib/api';
import type { Agent } from '../../components/layout/AgentContext';

export function DeleteAgentDialog({ agent, onClose, onDelete }: {
    agent: Agent | null;
    onClose: () => void;
    onDelete: (id: string) => Promise<void>;
}) {
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const confirm = async () => {
        if (!agent) return;
        setBusy(true);
        setError(null);
        try {
            await onDelete(agent.id);
            onClose();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusy(false);
        }
    };

    return (
        <Dialog open={agent !== null} onClose={() => { if (!busy) onClose(); }} title={`Delete “${agent?.name ?? ''}”?`}>
            <p>
                This removes the agent and everything it holds — its conversations, knowledge
                sources, support tickets, memory and widget key. Any page still embedding its
                widget stops answering. It cannot be undone.
            </p>
            {error && <p className="mt-3 text-danger" role="alert">{error}</p>}
            <DialogActions>
                <Button variant="ghost" onClick={onClose} disabled={busy} className="border border-ghost">Keep it</Button>
                <Button variant="danger" onClick={confirm} loading={busy}>Delete agent</Button>
            </DialogActions>
        </Dialog>
    );
}
