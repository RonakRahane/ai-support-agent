'use client';

import { Panel } from '@repo/ui/card';
import { Stat, StatGrid } from '@repo/ui/stat';

import {
    datasetHealth, MIN_USEFUL_PAIRS, signalLabel, signalRows,
} from '../../../../features/improvement/preferences';
import type { PreferenceDataset } from '../../../../lib/api';

export function DatasetFigures({ dataset }: { dataset: PreferenceDataset | null }) {
    const health = datasetHealth(dataset);
    if (!health) return null;

    const keptNote = health.keptPct === null
        ? 'Nothing considered yet, so there is no rate.'
        : `${health.keptPct}% of what was considered.`;

    return (
        <StatGrid columns={4}>
            <Stat className="p-5" label="Considered" value={health.considered} note="Decisions a person recorded that could become a pair." />
            <Stat className="p-5" label="Kept" value={health.emitted} note={keptNote} />
            <Stat className="p-5" label="Dropped · personal data" value={health.droppedPii} note="Quoted a customer's own details; removed before anything reads them." />
            <Stat className="p-5" label="Dropped · empty" value={health.droppedEmpty} note="Carried no correction the agent could learn from." />
        </StatGrid>
    );
}

export function DatasetPanel({ dataset }: { dataset: PreferenceDataset | null }) {
    const health = datasetHealth(dataset);
    if (!health) return null;

    const rows = signalRows(dataset);
    const recent = dataset?.pairs.slice(0, 5) ?? [];

    return (
        <Panel
            title="What the agent has been taught"
            hint="Built from memory approvals and edits, customer ratings, and answers a person rewrote."
            meta={dataset ? `${dataset.total} ${dataset.total === 1 ? 'pair' : 'pairs'}` : undefined}
        >
            {health.tooSmall && (
                <p className="mb-5 rounded-lg border border-warning/30 bg-warning/5 px-4 py-3 text-[13px] leading-relaxed text-foreground">
                    Fewer than {MIN_USEFUL_PAIRS} pairs — too few to draw a conclusion from.
                </p>
            )}

            <div className="grid grid-cols-1 gap-5 sm:gap-8 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
                <SignalList rows={rows} />

                <div>
                    <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted">
                        Most recent{dataset ? ` — ${Math.min(recent.length, dataset.returned)} of ${dataset.total}` : ''}
                    </p>
                    {recent.length === 0 ? (
                        <p className="mt-3 text-[13px] text-muted">No pairs yet.</p>
                    ) : (
                        <ul className="mt-2 divide-y">
                            {recent.map((pair, index) => (
                                <li key={`${pair.occurred_at ?? 'unknown'}-${index}`} className="py-3 first:pt-2">
                                    <p className="text-[11px] text-muted">
                                        {signalLabel(pair.signal)}
                                        {pair.reason ? ` — ${pair.reason}` : ''}
                                    </p>
                                    <p className="mt-1 text-[13px] leading-relaxed text-foreground line-clamp-2">
                                        {pair.prompt}
                                    </p>
                                </li>
                            ))}
                        </ul>
                    )}
                </div>
            </div>
        </Panel>
    );
}

function SignalList({ rows }: { rows: ReturnType<typeof signalRows> }) {
    return (
        <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted">Where the pairs come from</p>
            <dl className="mt-2 divide-y">
                {rows.map((row) => (
                    <div key={row.signal} className="flex items-baseline justify-between gap-4 sm:gap-6 py-3 first:pt-2">
                        <div className="min-w-0">
                            <dt className="text-[13px] font-medium text-foreground">{row.label}</dt>
                            <dd className="mt-0.5 text-[12px] leading-relaxed text-muted">{row.strength}</dd>
                        </div>
                        <dd className="shrink-0 text-[14px] font-semibold tabular-nums text-foreground">
                            {row.count}
                        </dd>
                    </div>
                ))}
            </dl>
        </div>
    );
}
