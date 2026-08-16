'use client';

import { Cpu } from '../../../../components/glyphs';
import { Select } from '@repo/ui/field';
import { modelCostNote, modelOptionLabel } from '../../../../features/agents/models';
import type { AvailableModel } from '../../../../lib/api';

const ROW = 'border-t border-ghost pt-4 first:border-0 first:pt-0';

export function ModelField({ model, models, onChange }: {
    model: string;
    models: AvailableModel[];
    onChange: (patch: { model: string }) => void;
}) {
    // Keep a withdrawn model listed while the agent uses it, or the select would show the wrong model.
    const chosen = models.find((m) => m.model_id === model);
    const known = chosen !== undefined;
    const options = [
        ...(known ? [] : [{ value: '', label: `${model} (no longer offered)` }]),
        ...models.map((m) => ({ value: m.model_id, label: modelOptionLabel(m) })),
    ];

    return (
        <Select
            className={ROW}
            label={<span className="inline-flex items-center gap-1.5"><Cpu size={13} className="text-muted shrink-0" />Model</span>}
            hint={modelCostNote(chosen)}
            value={known ? model : ''}
            onChange={(e) => onChange({ model: e.target.value })}
            options={options}
        />
    );
}
