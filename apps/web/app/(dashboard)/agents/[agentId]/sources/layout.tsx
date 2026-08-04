'use client';

import { use } from 'react';
import { SectionHeader } from '../../../../components/layout/SectionTabs';
import { agentPath } from '../../../../components/layout/agentRoute';
import { StorageMeter } from './StorageMeter';

export default function SourcesLayout({
    children,
    params,
}: {
    children: React.ReactNode;
    params: Promise<{ agentId: string }>;
}) {
    const { agentId } = use(params);
    const base = agentPath(agentId, 'sources');

    return (
        <>
            <div className="px-4 md:px-8 pt-6 max-w-[1400px] mx-auto">
                <SectionHeader
                    title="Sources"
                    description="What this agent knows. Everything it answers with has to come from something here."
                    tabs={[
                        { href: base, label: 'Files', exact: true },
                        { href: `${base}/text`, label: 'Text' },
                        { href: `${base}/website`, label: 'Website' },
                        { href: `${base}/qa`, label: 'Q&A' },
                    ]}
                >
                    <StorageMeter />
                </SectionHeader>
            </div>
            {children}
        </>
    );
}
