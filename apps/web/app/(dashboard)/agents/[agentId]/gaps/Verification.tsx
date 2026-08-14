'use client';

// A null verification_passed means the answer has not come back yet, not a failure.

import { CheckCircle2, XCircle } from '../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { ErrorState } from '@repo/ui/error-state';
import { Spinner } from '@repo/ui/spinner';
import type { KnowledgeGap } from '../../../../lib/api';
import { timeAgo } from '../../../../features/knowledge/gaps';

export function Verification({ gap, busy, onRecheck }: { gap: KnowledgeGap; busy: boolean; onRecheck: (id: string) => void }) {
    const note = gap.verification_note ? ` ${gap.verification_note}` : '';

    if (gap.verification_passed === null) {
        return (
            <div className="flex flex-wrap items-center gap-2.5 rounded-xl border border-ghost bg-base px-3.5 py-3 text-[13px] text-muted">
                <Spinner size={14} label={null} />
                <span>Checking the fix — the agent is being asked this question again.</span>
                <Button size="sm" variant="ghost" className="ml-auto border border-ghost" onClick={() => onRecheck(gap.id)} disabled={busy}>
                    {busy ? 'Checking…' : 'Check again'}
                </Button>
            </div>
        );
    }

    if (gap.verification_passed) {
        return (
            <div className="flex items-start gap-2.5 rounded-xl border border-success/20 bg-success/5 px-3.5 py-3 text-[13px] text-success">
                <CheckCircle2 size={15} className="mt-0.5 shrink-0" />
                <span>
                    Fix verified {timeAgo(gap.verified_at)}. We asked the question again and the agent answered it with a citation.{note}
                </span>
            </div>
        );
    }

    return (
        <ErrorState
            icon={<XCircle size={15} />}
            title="Still failing after your fix."
            message={`We asked this question again ${timeAgo(gap.verified_at)} and the agent still could not answer it.${note}`}
            onRetry={() => onRecheck(gap.id)}
            retryLabel={busy ? 'Checking…' : 'Check again'}
            retrying={busy}
        />
    );
}
