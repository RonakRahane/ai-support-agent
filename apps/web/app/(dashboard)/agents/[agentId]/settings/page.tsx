'use client';

// Only changed fields are sent, so edits made elsewhere are not overwritten.

import { useCallback, useEffect, useState } from 'react';
import { use } from 'react';
import Link from 'next/link';
import { AlertTriangle, ArrowRight, Brain, Check, Layers, Loader2 } from '../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { ErrorState } from '@repo/ui/error-state';
import { Input, Textarea } from '@repo/ui/field';
import { Loading } from '@repo/ui/spinner';
import { useAgent } from '../../../../components/layout/AgentContext';
import { agentPath } from '../../../../components/layout/agentRoute';
import { errorMessage, type ApiAgent, type AvailableModel } from '../../../../lib/api';
import type { GuardrailSettings } from '../../../../features/agents/guardrails';
import { AnswerControls } from './AnswerControls';
import { ModelField } from './ModelField';
import { SupportAvailability } from './SupportAvailability';
import { EscalationAlerts } from './EscalationAlerts';
import { Guardrails } from './Guardrails';
import { UnsavedChangesDialog } from '../../../../components/UnsavedChangesDialog';
import { useUnsavedChanges } from '../../../../features/unsavedChanges';
import { useApi } from '../../../../lib/useApi';
import { useQuietReread } from '../../../../lib/useLiveRefresh';

interface Draft {
    name: string;
    description: string;
    model: string;
    system_prompt: string;
    temperature: number;
    escalation_threshold: number;
    support_available: boolean;
    escalation_alerts_enabled: boolean;
    escalation_email: string;
    guardrails: GuardrailSettings;
}

const draftOf = (agent: ApiAgent): Draft => ({
    name: agent.name,
    description: agent.description ?? '',
    model: agent.model,
    system_prompt: agent.system_prompt ?? '',
    temperature: agent.temperature,
    escalation_threshold: agent.escalation_threshold,
    support_available: agent.support_available ?? false,
    escalation_alerts_enabled: agent.escalation_alerts_enabled ?? true,
    escalation_email: agent.escalation_email ?? '',
    guardrails: agent.guardrails ?? {},
});

// Send only the changed fields, so a teammate's later edit is not overwritten.
function changedFields(draft: Draft, base: Draft): Partial<Draft> {
    const keys = (Object.keys(draft) as (keyof Draft)[])
        .filter((key) => JSON.stringify(draft[key]) !== JSON.stringify(base[key]));
    return Object.fromEntries(keys.map((key) => [key, draft[key]])) as Partial<Draft>;
}

function useAgentDraft(agentId: string) {
    const api = useApi();
    const { refreshAgents } = useAgent();

    const [saved, setSaved] = useState<ApiAgent | null>(null);
    const [models, setModels] = useState<AvailableModel[]>([]);
    const [draft, setDraft] = useState<Draft | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [busy, setBusy] = useState(false);
    const [notice, setNotice] = useState<string | null>(null);

    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [agent, available] = await Promise.all([api.getAgent(agentId), api.listAvailableModels()]);
            setSaved(agent);
            setDraft(draftOf(agent));
            setModels(available);
        } catch (err) {
            setError(errorMessage(err));
            setSaved(null);
        } finally {
            setLoading(false);
        }
    }, [api, agentId]);

    useEffect(() => { void load(); }, [load]);

    const save = useCallback(async () => {
        if (!draft) return;
        setBusy(true);
        setError(null);
        setNotice(null);
        try {
            const updated = await api.updateAgent(agentId, saved ? changedFields(draft, draftOf(saved)) : draft);
            setSaved(updated);
            setDraft(draftOf(updated));
            await refreshAgents();
            setNotice('Saved. This takes effect on the next answer.');
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusy(false);
        }
    }, [api, agentId, draft, saved, refreshAgents]);

    const dirty = saved !== null && draft !== null && JSON.stringify(draft) !== JSON.stringify(draftOf(saved));

    // Only an untouched page follows the server; a draft in progress is the merchant's until saved or discarded.
    useQuietReread(
        agentId, (id) => api.getAgent(id, { fresh: true }),
        (agent) => { setSaved(agent); setDraft(draftOf(agent)); },
        () => saved !== null && !dirty && !busy, { onReturn: true },
    );

    return { saved, models, draft, setDraft, loading, error, busy, notice, dirty, load, save };
}

export default function AgentSettingsPage({ params }: { params: Promise<{ agentId: string }> }) {
    const { agentId } = use(params);
    const { saved, models, draft, setDraft, loading, error, busy, notice, dirty, load, save } = useAgentDraft(agentId);
    const leaving = useUnsavedChanges(dirty);

    if (loading) return <Loading size={22} pad="py-24" />;
    if (!saved || !draft) {
        return (
            <div className="px-4 md:px-8 pb-12 pt-6 w-full max-w-[900px]">
                <ErrorState variant="block" icon={<AlertTriangle size={15} />} message={error ?? 'This agent could not be loaded.'} onRetry={() => void load()} />
            </div>
        );
    }

    return (
        <div className="px-4 md:px-8 pb-12 pt-6 w-full max-w-[900px] space-y-4 sm:space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
                <p className="text-[13px] text-muted">
                    {notice && !dirty
                        ? <span className="flex items-center gap-2 text-success"><Check size={15} />{notice}</span>
                        : <>Account-wide settings, and deleting an agent, are on <span className="text-foreground">Settings</span> in the account menu.</>}
                </p>
                <Button onClick={() => void save()} loading={busy} disabled={!dirty} variant="primary">
                    {dirty ? 'Save changes' : 'Saved'}
                </Button>
            </div>

            {error && <ErrorState icon={<AlertTriangle size={15} />} message={error} />}

            <AgentForm draft={draft} saved={saved} models={models} busy={busy} onChange={(patch) => setDraft({ ...draft, ...patch })} />
            <ConfiguredElsewhere agentId={agentId} />

            <UnsavedChangesDialog
                open={leaving.pending !== null}
                what="this agent's settings"
                saving={busy}
                onKeep={leaving.keep}
                onDiscard={leaving.discard}
                onSave={() => void save()}
            />
        </div>
    );
}

function ConfiguredElsewhere({ agentId }: { agentId: string }) {
    const rows = [
        {
            href: agentPath(agentId, 'sources'),
            icon: <Layers size={13} className="text-muted shrink-0" />,
            title: 'Knowledge sources',
            detail: 'The documents, pages and Q&A pairs this agent answers from.',
        },
        {
            href: agentPath(agentId, 'memory'),
            icon: <Brain size={13} className="text-muted shrink-0" />,
            title: 'Memory',
            detail: 'What this agent has learned about how to answer. Entries take effect only after you approve them.',
        },
    ];

    return (
        <Card className="space-y-3">
            <h2 className="text-[13px] font-medium text-foreground">Configured elsewhere</h2>
            {rows.map((row) => (
                <Link
                    key={row.href}
                    href={row.href}
                    className="flex items-start gap-2 rounded-xl border border-ghost p-3.5 transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-subtle"
                >
                    <span className="mt-0.5">{row.icon}</span>
                    <span className="min-w-0 flex-1">
                        <span className="block text-[13px] font-medium text-foreground">{row.title}</span>
                        <span className="mt-0.5 block text-[12px] leading-relaxed text-muted">{row.detail}</span>
                    </span>
                    <ArrowRight size={13} className="mt-0.5 shrink-0 text-muted" />
                </Link>
            ))}
        </Card>
    );
}

const ROW = 'border-t border-ghost pt-4 first:border-0 first:pt-0';

function AgentForm({ draft, saved, models, busy, onChange }: {
    draft: Draft;
    saved: ApiAgent;
    models: AvailableModel[]; busy: boolean; onChange: (patch: Partial<Draft>) => void;
}) {
    return (
        <Card className="space-y-4">
            <Input
                className={ROW}
                label="Name"
                hint="Shown in the sidebar, the agent switcher and nowhere a customer can see."
                value={draft.name}
                onChange={(e) => onChange({ name: e.target.value })}
            />
            <Input
                className={ROW}
                label="Description"
                hint="For your own reference. It is not sent to the model."
                value={draft.description}
                onChange={(e) => onChange({ description: e.target.value })}
            />
            <ModelField model={draft.model} models={models} onChange={onChange} />
            <Textarea
                className={ROW}
                label="System prompt"
                hint="Instructions the agent follows in every conversation. It still hands a question to you when your sources cannot answer it."
                value={draft.system_prompt}
                onChange={(e) => onChange({ system_prompt: e.target.value })}
                rows={10}
                textareaClassName="leading-relaxed"
            />
            <AnswerControls
                temperature={draft.temperature}
                escalationThreshold={draft.escalation_threshold}
                onChange={onChange}
            />
            <SupportAvailability
                available={draft.support_available}
                savedAvailable={saved.support_available ?? null}
                since={saved.support_available_at ?? null}
                onChange={(support_available) => onChange({ support_available })}
            />
            <EscalationAlerts
                enabled={draft.escalation_alerts_enabled}
                email={draft.escalation_email}
                onChange={onChange}
            />
            <Guardrails
                settings={draft.guardrails}
                onChange={(guardrails) => onChange({ guardrails })}
            />
            {busy && <p className="flex items-center gap-2 text-[12px] text-muted"><Loader2 size={13} className="animate-spin" />Saving…</p>}
        </Card>
    );
}
