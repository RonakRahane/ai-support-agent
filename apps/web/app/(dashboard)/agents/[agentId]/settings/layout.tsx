'use client';

import { use } from 'react';
import { SectionHeader } from '../../../../components/layout/SectionTabs';
import { agentPath } from '../../../../components/layout/agentRoute';

export default function AgentSettingsLayout({
    children,
    params,
}: {
    children: React.ReactNode;
    params: Promise<{ agentId: string }>;
}) {
    const { agentId } = use(params);
    const base = agentPath(agentId, 'settings');

    return (
        <>
            <div className="mx-auto max-w-[900px] px-4 pt-6 md:px-8">
                <SectionHeader
                    title="Settings"
                    description="How this agent answers, and where it is installed."
                    tabs={[
                        { href: base, label: 'Agent', exact: true },
                        { href: `${base}/deploy`, label: 'Deploy' },
                    ]}
                />
            </div>
            {children}
        </>
    );
}
