'use client';

import type { ImpactModel } from '../../../../features/improvement/impact';

const LABEL = 'text-[11px] font-medium uppercase tracking-[0.08em] text-muted';

export function ImpactBlock({ model }: { model: ImpactModel }) {
    const meta = [model.applied, model.withoutProof ? 'Applied without a passing test' : null].filter(Boolean);
    return (
        <div className="mt-4 space-y-1 border-t border-ghost pt-4">
            {(model.verdict || model.rolledBack || model.uses) && <p className={`${LABEL} pb-0.5`}>Result</p>}
            {model.uses && <p className="text-[13px] text-foreground">{model.uses}</p>}
            {model.rolledBack && <p className="text-[13px] font-medium text-foreground">{model.rolledBack}</p>}
            {model.reason && (
                <p className="border-l-2 border-ghost pl-3 text-[13px] text-muted">&ldquo;{model.reason}&rdquo;</p>
            )}
            {model.verdict && (
                <p className={`text-[13px] ${model.rolledBack ? 'text-muted' : 'font-medium text-foreground'}`}>{model.verdict}</p>
            )}
            {model.rates && <p className="text-[13px] text-muted">{model.rates}</p>}
            {model.measured && <p className="text-[12px] text-muted">{model.measured}</p>}
            {meta.length > 0 && <p className="text-[12px] text-muted">{meta.join(' · ')}</p>}
            {model.truncated && <p className="text-[12px] text-muted">Counted from the most recent answers only.</p>}
        </div>
    );
}
