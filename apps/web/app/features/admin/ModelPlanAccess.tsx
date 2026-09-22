'use client';

import { AlertTriangle } from '../../components/glyphs';
import { ErrorState } from '@repo/ui/error-state';
import type { LLMModelAdmin } from '../../lib/api';
import { isTicked, onlyTicked, toggled, type PlanChoice } from './planAccess';

const LAST_PLAN = 'A model needs at least one plan. Disable it instead to take it away from everyone.';

// The last ticked plan cannot be unticked: the server refuses an empty list.
function PlanCheckbox({ allowed, choice, choices, label, disabled = false, onChange }: {
    allowed: string[] | null;
    choice: PlanChoice;
    choices: PlanChoice[];
    label: string;
    disabled?: boolean;
    onChange: (allowed: string[] | null) => void;
}) {
    const last = onlyTicked(allowed, choice.slug, choices);
    return (
        <input
            type="checkbox"
            className="w-4 h-4 rounded accent-foreground align-middle"
            aria-label={label}
            title={last ? LAST_PLAN : undefined}
            checked={isTicked(allowed, choice.slug)}
            disabled={disabled || last}
            onChange={() => onChange(toggled(allowed, choice.slug, choices))}
        />
    );
}

export function PlanChecklist({ allowed, choices, onChange }: {
    allowed: string[] | null;
    choices: PlanChoice[];
    onChange: (allowed: string[] | null) => void;
}) {
    return (
        <fieldset className="space-y-1.5">
            <legend className="text-[12px] font-medium text-foreground">Plans that may use it</legend>
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-[12px] text-foreground">
                {choices.map((choice) => (
                    <label key={choice.slug} className="flex items-center gap-2">
                        <PlanCheckbox allowed={allowed} choice={choice} choices={choices} label={choice.name} onChange={onChange} />
                        {choice.name}
                    </label>
                ))}
            </div>
            <p className="text-[11px] text-muted">Agents on an unticked plan cannot pick it. Platform staff can use every model.</p>
        </fieldset>
    );
}

// choices is null when the plans could not be read: the registry still lists, but access cannot be edited.
export function ModelAccessSection({ models, choices, busyId, onChange, onRetry }: {
    models: LLMModelAdmin[];
    choices: PlanChoice[] | null;
    busyId: string | null;
    onChange: (model: LLMModelAdmin, allowed: string[] | null) => void;
    onRetry: () => void;
}) {
    return (
        <div className="space-y-2 pt-2">
            <h3 className="text-[13px] font-medium text-foreground">Who can use each model</h3>
            <p className="text-[13px] text-muted leading-relaxed max-w-2xl">
                Tick the plans whose agents may use a model; each change saves at once. When a plan loses a
                model, its agents move to that plan&apos;s default model. Platform staff can use every model.
            </p>
            {choices === null ? (
                <ErrorState icon={<AlertTriangle size={15} />} message="The plans could not be read, so model access cannot be edited." onRetry={onRetry} />
            ) : (
                <ModelPlanAccess models={models} choices={choices} busyId={busyId} onChange={onChange} />
            )}
        </div>
    );
}

function ModelPlanAccess({ models, choices, busyId, onChange }: {
    models: LLMModelAdmin[];
    choices: PlanChoice[];
    busyId: string | null;
    onChange: (model: LLMModelAdmin, allowed: string[] | null) => void;
}) {
    if (choices.length === 0) {
        return <p className="text-[13px] text-muted py-2">No plan is on sale, so there is nothing to assign models to.</p>;
    }
    return (
        <div className="border border-ghost rounded-xl overflow-x-auto">
            <table className="w-full text-[12px]">
                <thead>
                    <tr className="border-b border-ghost text-muted">
                        <th scope="col" className="text-left font-medium px-3 sm:px-4 py-2.5">Model</th>
                        {choices.map((choice) => (
                            <th key={choice.slug} scope="col" className="font-medium px-2 sm:px-3 py-2.5 text-center whitespace-nowrap">{choice.name}</th>
                        ))}
                    </tr>
                </thead>
                <tbody className="divide-y divide-ghost">
                    {models.map((model) => (
                        <tr key={model.id} className={model.is_enabled ? '' : 'opacity-60'}>
                            <th scope="row" className="text-left font-normal px-3 sm:px-4 py-2.5">
                                <span className="block text-[13px] font-medium text-foreground">{model.display_name}</span>
                                <span className="hidden sm:block text-[11px] font-mono text-muted truncate max-w-[16rem]">{model.model_id}</span>
                            </th>
                            {choices.map((choice) => (
                                <td key={choice.slug} className="px-2 sm:px-3 py-2.5 text-center">
                                    <PlanCheckbox
                                        allowed={model.allowed_plans}
                                        choice={choice}
                                        choices={choices}
                                        label={`${choice.name} may use ${model.display_name}`}
                                        disabled={busyId === model.id}
                                        onChange={(allowed) => onChange(model, allowed)}
                                    />
                                </td>
                            ))}
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}
