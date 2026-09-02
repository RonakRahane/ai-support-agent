'use client';

import { use } from 'react';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';

import { PageHeader } from '../../../../components/layout/PageHeader';
import { useImprovement } from '../../../../features/improvement/useImprovement';
import { DatasetFigures, DatasetPanel } from './DatasetPanel';
import { MeasurePanel } from './MeasurePanel';
import { SuggestionsPanel } from './SuggestionsPanel';

export default function ImprovementPage({
    params,
}: {
    params: Promise<{ agentId: string }>;
}) {
    const { agentId } = use(params);
    const { dataset, loading, loaded, error, load } = useImprovement(agentId);

    return (
        <div className="mx-auto max-w-[1400px] space-y-4 sm:space-y-6 px-4 pb-12 pt-6 md:px-8">
            <PageHeader
                title="Improvement"
                description="How well this agent handles customers, and what it has learned from your team."
            />

            <MeasurePanel agentId={agentId} />

            <SuggestionsPanel agentId={agentId} />

            {loading ? <Loading label="Loading what the agent has been taught" /> : (
                <>
                    {error && (
                        <ErrorState
                            title={loaded ? 'That did not work' : 'What the agent has been taught could not be loaded'}
                            message={error}
                            onRetry={loaded ? undefined : load}
                        />
                    )}

                    <DatasetFigures dataset={dataset} />

                    <DatasetPanel dataset={dataset} />
                </>
            )}
        </div>
    );
}
