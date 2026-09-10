'use client';

import { Card } from '@repo/ui/card';
import { useCallback, useState } from 'react';
import { AlertTriangle, Check, Loader2, Trash2 } from '../../components/glyphs';
import { ErrorState } from '@repo/ui/error-state';
import { useAgent, type Agent } from '../../components/layout/AgentContext';
import { errorMessage } from '../../lib/api';
import { OPERATIONS, type Operation } from './operations';
import { useAccountPurge } from './useAccountPurge';
import { useApi } from '../../lib/useApi';
import type { AgentListStatus } from '../../features/agents/useAgentList';
import { AgentsUnknown } from './AgentsUnknown';
import { TypeToConfirm } from '../../components/TypeToConfirm';

export function DangerZone({ agents, list }: {
    agents: Agent[];
    list: AgentListStatus;
}) {
    const purge = useAccountPurge();
    const agentDelete = useAgentDeletion();

    const error = purge.error ?? agentDelete.error;
    const summary = purge.done?.summary ?? agentDelete.saved;

    return (
        <section className="border border-danger/20 bg-danger/5 rounded-xl p-4 sm:p-5 space-y-4">
            <div className="flex items-center gap-2 text-danger">
                <Trash2 size={13} strokeWidth={1.5} />
                <h2 className="text-xs font-medium tracking-tight uppercase">Danger zone</h2>
            </div>

            {error && <ErrorState icon={<AlertTriangle size={15} />} message={error} />}
            {summary && <Done summary={summary} />}

            {list.state !== 'ready'
                ? <AgentsUnknown list={list} />
                : agents.length === 0
                ? <p className="text-[13px] text-muted">No agents to delete.</p>
                : agents.map((agent) => (
                    <AgentRow
                        key={agent.id} agent={agent}
                        busy={agentDelete.busyId === agent.id}
                        onDelete={() => agentDelete.remove(agent)}
                    />
                ))}

            {OPERATIONS.map((op) => (
                <BulkRow
                    key={op.kind} operation={op}
                    busy={purge.running === op.kind}
                    progress={purge.running === op.kind ? purge.progress : null}
                    disabled={purge.running !== null && purge.running !== op.kind}
                    onRun={() => purge.run(op.kind)}
                />
            ))}
        </section>
    );
}

function Done({ summary }: { summary: string }) {
    return (
        <div className="flex items-start gap-2 rounded-xl border border-success/20 bg-success/5 p-3.5 text-[13px] text-success">
            <Check size={15} className="mt-0.5 shrink-0" /><span>{summary}</span>
        </div>
    );
}

function BulkRow({ operation, busy, progress, disabled, onRun }: {
    operation: Operation;
    busy: boolean;
    progress: { removed: number; remaining: number } | null;
    disabled: boolean;
    onRun: () => void;
}) {
    const [open, setOpen] = useState(false);
    const Icon = operation.icon;

    return (
        <Card className="space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 space-y-1">
                    <h3 className="flex items-center gap-1.5 text-[13px] font-medium text-foreground">
                        <Icon size={13} strokeWidth={1.5} className="text-muted" />{operation.title}
                    </h3>
                    <p className="text-[12px] text-muted leading-relaxed max-w-xl">{operation.removes}</p>
                    <p className="text-[12px] text-muted leading-relaxed max-w-xl">{operation.keeps}</p>
                    <p className="text-[12px] text-muted leading-relaxed max-w-xl">
                        It cannot be undone and there is no export first.
                    </p>
                </div>
                {!open && !busy && (
                    <button
                        onClick={() => setOpen(true)} disabled={disabled}
                        className="px-3.5 py-2 rounded-xl border border-danger/30 text-xs font-medium text-danger hover:bg-danger/10 transition-colors shrink-0 disabled:opacity-40"
                    >
                        {operation.title}
                    </button>
                )}
            </div>

            {busy && <Progress progress={progress} />}

            {open && !busy && (
                <TypeToConfirm
                    phrase={operation.phrase} onCancel={() => setOpen(false)}
                    onConfirm={() => { setOpen(false); onRun(); }}
                />
            )}
        </Card>
    );
}

function Progress({ progress }: { progress: { removed: number; remaining: number } | null }) {
    return (
        <div className="flex items-center gap-2 border-t border-ghost pt-3 text-[12px] text-muted">
            <Loader2 size={13} className="animate-spin shrink-0" />
            <span>
                {progress
                    ? `${progress.removed.toLocaleString()} removed so far, ${progress.remaining.toLocaleString()} to go. Leave this page open.`
                    : 'Starting…'}
            </span>
        </div>
    );
}

function useAgentDeletion() {
    const api = useApi();
    const { refreshAgents } = useAgent();

    const [error, setError] = useState<string | null>(null);
    const [busyId, setBusyId] = useState<string | null>(null);
    const [saved, setSaved] = useState<string | null>(null);

    const remove = useCallback(async (agent: Agent) => {
        setBusyId(agent.id);
        setError(null);
        setSaved(null);
        try {
            await api.deleteAgent(agent.id);
            await refreshAgents();
            setSaved(`${agent.name} and everything it owned have been deleted.`);
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusyId(null);
        }
    }, [api, refreshAgents]);

    return { error, busyId, saved, remove };
}

function AgentRow({ agent, busy, onDelete }: {
    agent: Agent; busy: boolean; onDelete: () => void;
}) {
    const [open, setOpen] = useState(false);

    return (
        <Card className="space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                    <h3 className="text-[13px] font-medium text-foreground">Delete {agent.name}</h3>
                    <p className="text-[12px] text-muted leading-relaxed mt-1 max-w-xl">
                        This deletes the agent and everything attached to it:{' '}
                        {/* Stored counts, not metric counts: a delete also removes dashboard test chats. */}
                        <strong className="text-foreground font-medium">{agent.storedConversations.toLocaleString()} conversations</strong> and{' '}
                        <strong className="text-foreground font-medium">{agent.storedMessages.toLocaleString()} messages</strong>, its documents,
                        memory, any Shopify connection and its metrics history. It cannot be undone and there is no export first.
                    </p>
                </div>
                {!open && (
                    <button onClick={() => setOpen(true)} className="px-3.5 py-2 rounded-xl border border-danger/30 text-xs font-medium text-danger hover:bg-danger/10 transition-colors shrink-0">
                        Delete this agent
                    </button>
                )}
            </div>
            {open && (
                <TypeToConfirm
                    phrase={agent.name} busy={busy} onCancel={() => setOpen(false)}
                    onConfirm={() => { setOpen(false); onDelete(); }}
                />
            )}
        </Card>
    );
}
