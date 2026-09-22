'use client';

import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Pencil, Plus, Star, Trash2 } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Badge } from '@repo/ui/badge';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { errorMessage, type LLMModelAdmin } from '../../lib/api';
import { ModelDialog, modelChanges } from './AddModelDialog';
import { priceText } from './modelPrice';
import { creditsPerMessage, tierLabel } from '../agents/models';
import { useApi } from '../../lib/useApi';
import { ModelAccessSection } from './ModelPlanAccess';
import { planChoices, type PlanChoice } from './planAccess';

function useRegistry() {
    const api = useApi();

    const [models, setModels] = useState<LLMModelAdmin[] | null>(null);
    // null when the plans could not be read: the models still list, but access cannot be edited.
    const [choices, setChoices] = useState<PlanChoice[] | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [busyId, setBusyId] = useState<string | null>(null);

    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [list, plans] = await Promise.all([api.listAdminModels(), api.listAdminPlans().catch(() => null)]);
            setModels(list);
            setChoices(plans ? planChoices(plans.plans) : null);
        } catch (err) {
            setError(errorMessage(err));
            setModels(null);
        } finally {
            setLoading(false);
        }
    }, [api]);

    useEffect(() => { void load(); }, [load]);

    const mutate = useCallback(async (id: string, fn: () => Promise<void>) => {
        setBusyId(id);
        setError(null);
        try {
            await fn();
            await load();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusyId(null);
        }
    }, [load]);

    return { api, models, choices, loading, error, busyId, load, mutate };
}

export function ModelRegistry() {
    const { api, models, choices, loading, error, busyId, load, mutate } = useRegistry();
    const [confirmId, setConfirmId] = useState<string | null>(null);
    const [adding, setAdding] = useState(false);
    const [editing, setEditing] = useState<LLMModelAdmin | null>(null);

    if (loading) return <Loading pad="py-12" />;
    if (!models) {
        return <ErrorState variant="block" icon={<AlertTriangle size={15} />} message={error ?? 'The model registry could not be read.'} onRetry={() => void load()} />;
    }

    return (
        <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-[13px] text-muted leading-relaxed max-w-2xl">
                    Models this deployment offers. Disabling one hides it from agent settings; agents already
                    set to it keep using it.
                </p>
                <Button icon={<Plus size={14} />} onClick={() => setAdding(true)}>Add model</Button>
            </div>

            {error && <ErrorState icon={<AlertTriangle size={15} />} message={error} />}

            {models.length === 0 ? (
                <p className="text-[13px] text-muted py-6">No models in the registry. Until one is added and enabled, no agent has a model to choose.</p>
            ) : (
                <ul className="border border-ghost rounded-xl divide-y divide-ghost overflow-hidden">
                    {models.map((model) => (
                        <ModelRow
                            key={model.id}
                            model={model}
                            busy={busyId === model.id}
                            confirming={confirmId === model.id}
                            onEdit={() => setEditing(model)}
                            onToggle={() => void mutate(model.id, async () => { await api.updateAdminModel(model.id, { is_enabled: !model.is_enabled }); })}
                            onDefault={() => void mutate(model.id, async () => { await api.updateAdminModel(model.id, { is_default: true }); })}
                            onAskDelete={() => setConfirmId(model.id)}
                            onCancelDelete={() => setConfirmId(null)}
                            onDelete={() => { setConfirmId(null); void mutate(model.id, async () => { await api.deleteAdminModel(model.id); }); }}
                        />
                    ))}
                </ul>
            )}

            {models.length > 0 && (
                <ModelAccessSection
                    models={models}
                    choices={choices}
                    busyId={busyId}
                    onRetry={() => void load()}
                    onChange={(model, allowed) => void mutate(model.id, async () => { await api.updateAdminModel(model.id, { allowed_plans: allowed }); })}
                />
            )}

            {adding && (
                <ModelDialog
                    choices={choices ?? []}
                    onClose={() => setAdding(false)}
                    onSave={async (draft) => {
                        await api.createAdminModel(draft);
                        setAdding(false);
                        await load();
                    }}
                />
            )}
            {editing && (
                <ModelDialog
                    model={editing}
                    choices={choices ?? []}
                    onClose={() => setEditing(null)}
                    onSave={async (draft) => {
                        await api.updateAdminModel(editing.id, modelChanges(draft));
                        setEditing(null);
                        await load();
                    }}
                />
            )}
        </div>
    );
}

function ModelRow({ model, busy, confirming, onEdit, onToggle, onDefault, onAskDelete, onCancelDelete, onDelete }: {
    model: LLMModelAdmin;
    busy: boolean;
    confirming: boolean;
    onEdit: () => void;
    onToggle: () => void;
    onDefault: () => void;
    onAskDelete: () => void;
    onCancelDelete: () => void;
    onDelete: () => void;
}) {
    const free = model.input_cost_per_1m === 0 && model.output_cost_per_1m === 0;
    return (
        <li className={`flex flex-wrap items-center gap-3 px-4 py-3 ${model.is_enabled ? '' : 'opacity-60'}`}>
            <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                    <span className="text-[13px] font-medium text-foreground truncate">{model.display_name}</span>
                    <Badge tone={model.tier === 'pro' ? 'info' : 'neutral'}>{tierLabel(model.tier)}</Badge>
                    {model.is_default && <Badge tone="warning">Default</Badge>}
                    {!model.is_enabled && <Badge>Disabled</Badge>}
                </div>
                <span className="text-[11px] text-muted font-mono truncate block">{model.model_id} · {model.provider}</span>
            </div>

            <div className="text-right shrink-0">
                <span className="text-[12px] font-medium text-foreground block">{creditsPerMessage(model.credits_per_message)}</span>
                <span className="text-[11px] font-mono text-muted block">
                    {free ? 'Free to us' : `$${priceText(model.input_cost_per_1m)} / $${priceText(model.output_cost_per_1m)} per 1M`}
                </span>
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
                <Button size="sm" variant="ghost" onClick={onEdit} icon={<Pencil size={13} />} aria-label={`Edit ${model.display_name}`} />
                <Button size="sm" variant="ghost" onClick={onToggle} loading={busy}>
                    {model.is_enabled ? 'Disable' : 'Enable'}
                </Button>
                <Button
                    size="sm"
                    variant="ghost"
                    onClick={onDefault}
                    disabled={model.is_default || !model.is_enabled || busy}
                    icon={<Star size={13} className={model.is_default ? 'text-warning' : 'text-muted'} />}
                    aria-label={model.is_default ? 'Current default' : 'Set as default'}
                />
                {confirming ? (
                    <>
                        <Button size="sm" variant="danger" onClick={onDelete} loading={busy}>Delete</Button>
                        <Button size="sm" variant="ghost" onClick={onCancelDelete}>Cancel</Button>
                    </>
                ) : (
                    <Button size="sm" variant="ghost" onClick={onAskDelete} icon={<Trash2 size={13} />} aria-label={`Delete ${model.display_name}`} />
                )}
            </div>
        </li>
    );
}
