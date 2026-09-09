'use client';

import { agentPath } from '../../components/layout/agentRoute';
import { StepLink } from './StepLink';

export function AnswerStep({ agentId }: { agentId: string }) {
    return (
        <div className="space-y-2.5">
            <p className="text-[13px] leading-relaxed text-muted">
                Ask it what your customers ask most. If it says it does not know, add the document
                it was missing and ask again.
            </p>
            <div className="flex flex-wrap items-center gap-2">
                <StepLink href={agentPath(agentId, 'playground')}>Open the playground</StepLink>
                <StepLink href={agentPath(agentId, 'analytics')}>See the questions behind this</StepLink>
            </div>
            <p className="text-[11px] leading-relaxed text-muted">
                Counts every answer so far, including your own tests.
            </p>
        </div>
    );
}
