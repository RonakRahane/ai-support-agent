'use client';

import { use } from 'react';
import { usePathname, useSearchParams } from 'next/navigation';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';

import { PageHeader } from '../../../../components/layout/PageHeader';
import { SectionTabs } from '../../../../components/layout/SectionTabs';
import { useImprovement } from '../../../../features/improvement/useImprovement';
import { DatasetFigures, DatasetPanel } from './DatasetPanel';
import { MeasurePanel } from './MeasurePanel';
import { SuggestionsPanel } from './SuggestionsPanel';

type ImprovementTab = 'suggestions' | 'taught';

export default function ImprovementPage({
    params,
}: {
    params: Promise<{ agentId: string }>;
}) {
    const { agentId } = use(params);
    const pathname = usePathname();
    const searchParams = useSearchParams();
    const tab: ImprovementTab = searchParams.get('tab') === 'taught' ? 'taught' : 'suggestions';
    const { dataset, loading, loaded, error, load } = useImprovement(agentId);

    return (
        <div className="mx-auto max-w-[1400px] space-y-4 sm:space-y-6 px-4 pb-12 pt-6 md:px-8">
            <PageHeader
                title="Improvement"
                description="Review suggested fixes and what this agent has learned from your team."
            />

            <SectionTabs
                shallow
                label="Improvement views"
                tabs={[
                    { href: `${pathname}?tab=suggestions`, label: 'Suggested fixes', active: tab === 'suggestions' },
                    { href: `${pathname}?tab=taught`, label: 'Learned Q&As', active: tab === 'taught' },
                ]}
            />

            {tab === 'suggestions' ? (
                <>
                    <MeasurePanel agentId={agentId} />
                    <SuggestionsPanel agentId={agentId} />
                </>
            ) : loading ? (
                <Loading label="Loading what the agent has been taught" />
            ) : (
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
