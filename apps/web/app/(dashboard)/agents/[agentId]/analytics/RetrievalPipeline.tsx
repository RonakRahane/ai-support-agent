'use client';

import type { RagStage } from '../../../../lib/api';
import { orderedStages, stageFields } from '../../../../features/analytics/traces';

export function RetrievalPipeline({ stages }: { stages: Record<string, RagStage> | null }) {
    if (!stages) {
        return (
            <section>
                <h2 className="text-sm font-semibold mb-2">Retrieval pipeline</h2>
                <p className="text-xs text-muted rounded-lg border border-ghost p-4">
                    No search was recorded for this run — for example a greeting, a
                    clarification or a hand-off.
                </p>
            </section>
        );
    }

    return (
        <section>
            <h2 className="text-sm font-semibold mb-2">Retrieval pipeline</h2>
            <ol className="space-y-2">
                {orderedStages(stages).map(({ key, label, stage }) => (
                    <li key={key} className="rounded-lg border border-ghost p-3 flex items-start gap-3">
                        <span
                            className={`mt-[3px] w-2 h-2 rounded-full shrink-0 ${
                                stage.fired ? 'bg-success' : 'bg-ghost'
                            }`}
                            aria-hidden
                        />
                        <div className="min-w-0 flex-1">
                            <div className="flex items-baseline justify-between gap-2">
                                <p className="text-xs font-medium">{label}</p>
                                <span className="text-[10px] text-muted shrink-0">
                                    {stage.fired ? 'ran' : 'did not run'}
                                </span>
                            </div>
                            <StageFields stage={stage} />
                        </div>
                    </li>
                ))}
            </ol>
        </section>
    );
}

function StageFields({ stage }: { stage: RagStage }) {
    const fields = stageFields(stage);
    if (fields.length === 0) return null;

    return (
        <dl className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1">
            {fields.map((field) => (
                <div key={field.key} className="flex items-baseline gap-1.5">
                    <dt className="text-[10px] text-muted">{field.label}</dt>
                    <dd className="text-[11px] font-mono">{field.value}</dd>
                </div>
            ))}
        </dl>
    );
}
