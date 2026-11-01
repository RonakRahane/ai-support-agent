'use client';

import { useState } from 'react';
import { X } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Dialog } from '@repo/ui/dialog';
import { Input, Select } from '@repo/ui/field';
import { MODEL_TIERS, tierLabel } from '../agents/models';
import { errorMessage, type LLMModelAdmin } from '../../lib/api';
import { parsePrice, priceText } from './modelPrice';
import { PlanChecklist } from './ModelPlanAccess';
import type { PlanChoice } from './planAccess';

export type NewModel = Omit<LLMModelAdmin, 'id' | 'created_at' | 'updated_at'>;

// Prices stay as typed text while editing; a number would turn a half-typed 0.0 back into 0.
type PriceText = { input: string; output: string };

export const BLANK: NewModel = {
    model_id: '',
    display_name: '',
    provider: 'openrouter',
    description: '',
    input_cost_per_1m: 0,
    output_cost_per_1m: 0,
    is_enabled: true,
    is_default: false,
    sort_order: 0,
    tier: 'basic',
    credits_per_message: 2,
    allowed_plans: null,
    reasoning_effort: null,
};

const PROVIDERS = ['openrouter', 'openai', 'anthropic', 'gemini', 'ollama']
    .map((value) => ({ value, label: value }));
const TIERS = MODEL_TIERS.map((value) => ({ value, label: tierLabel(value) }));

// Mirrors MAX_CREDITS_PER_MESSAGE in apps/api routes/admin.py.
const MAX_CREDITS_PER_MESSAGE = 1000;

function validCredits(credits: number): boolean {
    return Number.isInteger(credits) && credits >= 0 && credits <= MAX_CREDITS_PER_MESSAGE;
}

function without<T extends object>(source: T, keys: readonly string[]): Partial<T> {
    return Object.fromEntries(Object.entries(source).filter(([key]) => !keys.includes(key))) as Partial<T>;
}

function draftOf(model: LLMModelAdmin | undefined): NewModel {
    if (!model) return BLANK;
    const fields = without(model, ['id', 'created_at', 'updated_at']) as NewModel;
    return { ...fields, description: fields.description ?? '' };
}

export function modelChanges(draft: NewModel): Partial<NewModel> {
    return without(draft, ['model_id']);
}

export function ModelDialog({ model, choices, onClose, onSave }: {
    model?: LLMModelAdmin;
    choices: PlanChoice[];
    onClose: () => void;
    onSave: (draft: NewModel) => Promise<void>;
}) {
    const editing = model !== undefined;
    const title = editing ? `Edit ${model.display_name}` : 'Add a model to the registry';
    const [draft, setDraft] = useState<NewModel>(() => draftOf(model));
    const [prices, setPrices] = useState<PriceText>(() => ({
        input: priceText(draftOf(model).input_cost_per_1m),
        output: priceText(draftOf(model).output_cost_per_1m),
    }));
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const set = (patch: Partial<NewModel>) => setDraft((d) => ({ ...d, ...patch }));
    const inputPrice = parsePrice(prices.input);
    const outputPrice = parsePrice(prices.output);
    const ready = draft.model_id.trim() !== '' && draft.display_name.trim() !== ''
        && validCredits(draft.credits_per_message) && inputPrice !== null && outputPrice !== null;

    const submit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!ready || inputPrice === null || outputPrice === null) return;
        setBusy(true);
        setError(null);
        try {
            await onSave({
                ...draft,
                model_id: draft.model_id.trim(),
                display_name: draft.display_name.trim(),
                input_cost_per_1m: inputPrice,
                output_cost_per_1m: outputPrice,
            });
        } catch (err) {
            setError(errorMessage(err));
            setBusy(false);
        }
    };

    return (
        <Dialog
            open
            onClose={onClose}
            title={title}
            bare
            className="bg-black/50"
            panelClassName="max-w-lg max-h-[90vh] overflow-y-auto shadow-xl"
        >
                <div className="flex items-center justify-between px-6 py-4 border-b border-ghost">
                    <h3 className="text-[13px] font-medium text-foreground">{title}</h3>
                    <button onClick={onClose} className="text-muted hover:text-foreground" aria-label="Close"><X size={16} /></button>
                </div>
                <form onSubmit={submit} className="px-6 py-5 space-y-4">
                    <ModelFields draft={draft} set={set} prices={prices} setPrices={setPrices} editing={editing} />
                    {choices.length > 0 && (
                        <PlanChecklist allowed={draft.allowed_plans} choices={choices} onChange={(allowed_plans) => set({ allowed_plans })} />
                    )}
                    {error && <p className="text-[12px] text-danger">{error}</p>}
                    <div className="pt-4 flex items-center justify-end gap-2 border-t border-ghost">
                        <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
                        <Button type="submit" variant="primary" loading={busy} disabled={!ready}>
                            {editing ? 'Save changes' : 'Add model'}
                        </Button>
                    </div>
                </form>
        </Dialog>
    );
}

function ModelFields({ draft, set, prices, setPrices, editing }: {
    draft: NewModel;
    set: (patch: Partial<NewModel>) => void;
    prices: PriceText;
    setPrices: (update: (current: PriceText) => PriceText) => void;
    editing: boolean;
}) {
    return (
        <>
            <Input
                label="Model id"
                required
                hint={editing
                    ? 'Fixed once added: agents and past runs refer to it.'
                    : 'The exact identifier sent to the provider, e.g. google/gemma-3n-e2b-it:free.'}
                value={draft.model_id}
                disabled={editing}
                inputClassName="font-mono"
                onChange={(e) => set({ model_id: e.target.value })}
            />
            <Input
                label="Display name"
                required
                hint="What a merchant sees in the dropdown."
                value={draft.display_name}
                onChange={(e) => set({ display_name: e.target.value })}
            />
            <Select
                label="Provider"
                value={draft.provider}
                options={PROVIDERS}
                onChange={(e) => set({ provider: e.target.value })}
            />
            <PriceFields draft={draft} set={set} prices={prices} setPrices={setPrices} />
            <ReasoningEffortField value={draft.reasoning_effort} onChange={(reasoning_effort) => set({ reasoning_effort })} />
            <div className="flex items-center gap-5 pt-1 text-[12px] text-foreground">
                <label className="flex items-center gap-2">
                    <input type="checkbox" checked={draft.is_enabled} onChange={(e) => set({ is_enabled: e.target.checked })} className="w-4 h-4 rounded accent-foreground" />
                    Enabled
                </label>
                <label className="flex items-center gap-2">
                    <input type="checkbox" checked={draft.is_default} onChange={(e) => set({ is_default: e.target.checked })} className="w-4 h-4 rounded accent-foreground" />
                    Make it the default
                </label>
            </div>
        </>
    );
}

// Preset options shown in the select; anything not in this list is treated as a custom value.
const EFFORT_PRESETS = ['none', 'low', 'medium', 'high', 'xhigh', 'max'] as const;

function effortPreset(value: string | null): string {
    if (value === null) return '';
    return (EFFORT_PRESETS as readonly string[]).includes(value) ? value : '__custom__';
}

function ReasoningEffortField({ value, onChange }: {
    value: string | null;
    onChange: (value: string | null) => void;
}) {
    const preset = effortPreset(value);
    const isCustom = preset === '__custom__';

    return (
        <div className="space-y-2">
            <Select
                label="Thinking / Reasoning effort"
                value={preset}
                hint="Controls how much reasoning OpenRouter sends to the model. 'Server default' follows the deployment's global LLM_REASONING_EFFORT setting."
                options={[
                    { value: '', label: 'Server default' },
                    { value: 'none', label: 'Off' },
                    { value: 'low', label: 'Low' },
                    { value: 'medium', label: 'Medium' },
                    { value: 'high', label: 'High' },
                    { value: 'xhigh', label: 'Extra High' },
                    { value: 'max', label: 'Max' },
                    { value: '__custom__', label: 'Custom…' },
                ]}
                onChange={(e) => {
                    const v = e.target.value;
                    if (v === '') onChange(null);
                    else if (v === '__custom__') onChange(value && isCustom ? value : '');
                    else onChange(v);
                }}
            />
            {isCustom && (
                <input
                    type="text"
                    value={value ?? ''}
                    placeholder="e.g. thinking-high"
                    className="w-full rounded-md border border-ghost bg-transparent px-3 py-1.5 text-[12px] font-mono text-foreground placeholder:text-muted focus:outline-none focus:ring-1 focus:ring-foreground"
                    onChange={(e) => onChange(e.target.value || null)}
                />
            )}
        </div>
    );
}

// What a message on the model costs the merchant (tier, credits) and what it costs us (provider rates).
function PriceFields({ draft, set, prices, setPrices }: {
    draft: NewModel;
    set: (patch: Partial<NewModel>) => void;
    prices: PriceText;
    setPrices: (update: (current: PriceText) => PriceText) => void;
}) {
    const invalid = 'A number of 0 or more, e.g. 0.0003.';
    return (
        <>
            <div className="grid grid-cols-2 gap-4">
                <Select
                    label="Tier"
                    value={draft.tier}
                    options={TIERS}
                    hint="The label merchants see beside the model."
                    onChange={(e) => set({ tier: e.target.value === 'pro' ? 'pro' : 'basic' })}
                />
                <Input
                    label="Credits / message"
                    type="number"
                    step={1}
                    min={0}
                    max={MAX_CREDITS_PER_MESSAGE}
                    hint="Taken from the merchant's balance for each answered message. 0 makes it free."
                    error={validCredits(draft.credits_per_message) ? undefined : `A whole number from 0 to ${MAX_CREDITS_PER_MESSAGE}.`}
                    value={String(draft.credits_per_message)}
                    inputClassName="font-mono"
                    onChange={(e) => set({ credits_per_message: e.target.value === '' ? Number.NaN : Number(e.target.value) })}
                />
            </div>
            <div className="grid grid-cols-2 gap-4">
                <Input
                    label="Input $ / 1M"
                    inputMode="decimal"
                    hint="What the provider charges. Recorded as each run's cost; merchants pay in credits."
                    error={parsePrice(prices.input) === null ? invalid : undefined}
                    value={prices.input}
                    inputClassName="font-mono"
                    onChange={(e) => { const input = e.target.value; setPrices((p) => ({ ...p, input })); }}
                />
                <Input
                    label="Output $ / 1M"
                    inputMode="decimal"
                    error={parsePrice(prices.output) === null ? invalid : undefined}
                    value={prices.output}
                    inputClassName="font-mono"
                    onChange={(e) => { const output = e.target.value; setPrices((p) => ({ ...p, output })); }}
                />
            </div>
        </>
    );
}
