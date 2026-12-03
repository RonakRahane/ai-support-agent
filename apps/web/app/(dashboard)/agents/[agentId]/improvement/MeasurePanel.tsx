'use client';

import { Card } from '@repo/ui/card';
import { ErrorState } from '@repo/ui/error-state';
import { Skeleton } from '@repo/ui/skeleton';

import { CollapsibleSection } from '../../../../components/CollapsibleSection';
import { AlertTriangle } from '../../../../components/glyphs';
import { useMeasure } from '../../../../features/improvement/useMeasure';
import { useThreshold } from '../../../../features/improvement/useThreshold';
import { ConfidencePanel } from './ConfidenceCheck';
import { FailingQuestionsPanel } from './FailingQuestions';
import { StaleNotice } from '../../../../components/StaleNotice';
import { HandledPanel } from './HandledPanel';
import { ProofPanel } from './ProofPanel';
import { ThresholdNotice } from './ThresholdNotice';

export function MeasurePanel({ agentId }: { agentId: string }) {
    const { data, loading, error, reload, freshness } = useMeasure(agentId);
    const threshold = useThreshold(agentId);

    if (!data) {
        return error ? (
            <ErrorState
                icon={<AlertTriangle size={15} />}
                title="How the agent is doing could not be loaded"
                message={error}
                onRetry={reload}
                retrying={loading}
            />
        ) : (
            <MeasureSkeleton />
        );
    }

    return (
        <section aria-label="How the agent is doing" className="space-y-4 sm:space-y-6">
            <StaleNotice freshness={freshness} />
            {data.computed_at && (
                <p className="text-[11px] text-muted">
                    Figures as of {new Date(data.computed_at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}
                </p>
            )}
            <HandledPanel handled={data.handled} />
            <ProofPanel proof={data.proof} learning={data.learning} />
            <CollapsibleSection
                title="Failing questions & confidence details"
                summary="Questions & calibration"
            >
                <div className="space-y-4">
                    <FailingQuestionsPanel questions={data.questions} agentId={agentId} learning={data.learning} />
                    <ConfidencePanel calibration={data.calibration}>
                        {(threshold.suggestion || threshold.applied) && <ThresholdNotice state={threshold} />}
                    </ConfidencePanel>
                </div>
            </CollapsibleSection>
        </section>
    );
}

function MeasureSkeleton() {
    return (
        <div role="status" aria-label="Loading how the agent is doing" className="space-y-4 sm:space-y-6">
            <Card>
                <Skeleton width={128} height={16} />
                <Skeleton className="mt-2" width={280} />
                <div className="mt-6 grid grid-cols-1 gap-5 sm:gap-8 lg:grid-cols-[minmax(0,13rem)_minmax(0,1fr)]">
                    <div className="space-y-3">
                        <Skeleton width={88} height={32} />
                        <Skeleton width={180} />
                    </div>
                    <Skeleton height={180} rounded="rounded-xl" />
                </div>
            </Card>
            <Card>
                <Skeleton width={200} height={16} />
                <div className="mt-6 space-y-4">
                    {[0, 1, 2].map((row) => <Skeleton key={row} />)}
                </div>
            </Card>
        </div>
    );
}
