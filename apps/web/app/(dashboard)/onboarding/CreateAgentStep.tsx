'use client';

// Sends no model, so the server picks its default.

import { useCallback, useEffect, useState } from 'react';
import { Button } from '@repo/ui/button';
import { Input } from '@repo/ui/field';

import { agentRoom, type AgentRoom } from '../../features/billing/agentRoom';
import { errorMessage } from '../../lib/api';
import { Problem } from './Problem';
import { StepLink } from './StepLink';
import { useApi } from '../../lib/useApi';

// A failed plan read keeps the form; the server still enforces the plan.
function useAgentRoom(agentCount: number): { room: AgentRoom | null; failed: boolean } {
    const api = useApi();
    const [read, setRead] = useState<{ room: AgentRoom | null; failed: boolean }>({ room: null, failed: false });
    const needed = agentCount > 0;

    useEffect(() => {
        if (!needed) return;
        let live = true;
        api.getSubscription()
            .then((subscription) => { if (live) setRead({ room: agentRoom(subscription, agentCount), failed: false }); })
            .catch(() => { if (live) setRead({ room: null, failed: true }); });
        return () => { live = false; };
    }, [api, agentCount, needed]);

    return read;
}

function offer(agentCount: number, room: AgentRoom | null, failed: boolean): string | null {
    if (agentCount === 0) {
        return 'Name it after the store or the queue it answers for. The model, tone and system prompt all have defaults you can change later.';
    }
    if (failed) return 'Another agent keeps its own knowledge, memory, metrics and registered domains.';
    if (!room) return null;
    if (room.kind === 'open') {
        return 'You can run more than one. Another agent keeps its own knowledge, memory, metrics and registered domains.';
    }
    if (room.kind === 'room') {
        return `Your ${room.plan} plan allows ${room.limit} agents and this account has ${agentCount}. Another keeps its own knowledge, memory, metrics and registered domains.`;
    }
    return null;
}

export function CreateAgentStep({ agentCount, onCreated }: {
    agentCount: number;
    onCreated: () => Promise<void> | void;
}) {
    const api = useApi();
    const [name, setName] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const { room, failed } = useAgentRoom(agentCount);

    const create = useCallback(async (event: React.FormEvent) => {
        event.preventDefault();
        setBusy(true);
        setError(null);
        try {
            await api.createAgent({ name: name.trim() });
            setName('');
            await onCreated();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusy(false);
        }
    }, [api, name, onCreated]);

    if (room?.kind === 'full' && agentCount > 0) {
        return (
            <div className="space-y-2.5">
                <p className="text-[13px] leading-relaxed text-muted">
                    Your {room.plan} plan includes {room.limit === 1 ? 'one agent' : `${room.limit} agents`}, and
                    this account has {agentCount === 1 ? 'it' : agentCount}. Another agent needs a bigger plan.
                </p>
                <StepLink href="/billing">See plans</StepLink>
            </div>
        );
    }

    const sentence = offer(agentCount, room, failed);
    if (!sentence) return <p className="text-[13px] text-muted">Checking whether your plan has room for another agent…</p>;

    return (
        <form onSubmit={create} className="space-y-2.5">
            <p className="text-[13px] leading-relaxed text-muted">{sentence}</p>
            <div className="flex flex-wrap items-end gap-2">
                <Input
                    label="Agent name"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                    placeholder="Support agent"
                    className="min-w-[200px] flex-1"
                />
                <Button type="submit" variant="primary" loading={busy} disabled={busy || name.trim().length === 0}>
                    Create agent
                </Button>
            </div>
            {error ? <Problem message={error} /> : null}
        </form>
    );
}
