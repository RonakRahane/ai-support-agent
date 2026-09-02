'use client';

import { AlertTriangle } from '../../../../components/glyphs';
import { CHECKING_LINE, CONFLICT_ADVICE, type ConflictsModel } from '../../../../features/improvement/conflicts';

export function ConflictNotice({ model, advise }: { model: ConflictsModel; advise: boolean }) {
    if (model.conflicts.length === 0) return <p className="mt-4 text-[12px] text-muted">{CHECKING_LINE}</p>;
    return (
        <div role="note" className="mt-4 space-y-3 rounded-lg border border-subtle bg-surface-hover/60 p-3.5">
            {model.conflicts.map((conflict) => (
                <div key={conflict.key} className="space-y-1.5">
                    <p className="flex items-start gap-2 text-[13px] font-medium text-foreground">
                        <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                        <span className="min-w-0 break-words">{conflict.heading}</span>
                    </p>
                    {conflict.explanation && <p className="pl-6 text-[13px] text-foreground">{conflict.explanation}</p>}
                    {conflict.excerpt && (
                        <p className="ml-6 break-words border-l-2 border-subtle pl-3 text-[13px] text-muted">{conflict.excerpt}</p>
                    )}
                </div>
            ))}
            {advise && <p className="pl-6 text-[12px] text-muted">{CONFLICT_ADVICE}</p>}
        </div>
    );
}
