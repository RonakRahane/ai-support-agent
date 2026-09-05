import type { PreferenceDataset, PreferenceSignal } from '../../lib/api';

const asCount = (value: unknown): number =>
    typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : 0;

export interface DatasetHealth {
    considered: number;
    emitted: number;
    droppedPii: number;
    droppedEmpty: number;
    // null, not 0, when nothing was considered: 0% would mean everything was dropped.
    keptPct: number | null;
    tooSmall: boolean;
}

// Not a statistical threshold: below 20 pairs the chart is mostly empty bars.
export const MIN_USEFUL_PAIRS = 20;

export function datasetHealth(dataset: PreferenceDataset | null): DatasetHealth | null {
    if (!dataset) return null;
    const summary = dataset.summary ?? {};

    const considered = asCount(summary['considered']);
    const emitted = asCount(summary['emitted']);
    const droppedPii = asCount(summary['dropped_pii_total']);
    const droppedEmpty = asCount(summary['dropped_empty']);

    return {
        considered,
        emitted,
        droppedPii,
        droppedEmpty,
        keptPct: considered > 0 ? Math.round((emitted / considered) * 100) : null,
        tooSmall: emitted < MIN_USEFUL_PAIRS,
    };
}

export interface SignalRow {
    signal: PreferenceSignal;
    label: string;
    count: number;
    strength: string;
}

const SIGNAL_META: { signal: PreferenceSignal; label: string; strength: string }[] = [
    {
        signal: 'inbox_human_reply',
        label: 'Human reply',
        strength: 'A person wrote the answer the agent should have given.',
    },
    {
        signal: 'memory_edited_then_approved',
        label: 'Memory corrected',
        strength: 'A person edited what the agent had learned, then approved the edit.',
    },
    {
        signal: 'memory_rejected',
        label: 'Memory rejected',
        strength: 'A person threw out what the agent had learned, without replacing it.',
    },
    {
        signal: 'memory_approved',
        label: 'Memory approved',
        strength: 'A person accepted what the agent had learned, unchanged.',
    },
    {
        signal: 'answer_thumbs_down',
        label: 'Thumbs down',
        strength: 'A complaint with no stated alternative — the weakest signal here.',
    },
];

export function signalRows(dataset: PreferenceDataset | null): SignalRow[] {
    const bySignal = (dataset?.summary?.['by_signal'] ?? {}) as Record<string, unknown>;
    return SIGNAL_META.map((meta) => ({
        ...meta,
        count: asCount(bySignal[meta.signal]),
    }));
}

export function signalLabel(signal: string): string {
    return SIGNAL_META.find((meta) => meta.signal === signal)?.label ?? signal;
}
