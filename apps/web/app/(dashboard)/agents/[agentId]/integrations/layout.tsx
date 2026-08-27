'use client';

import { SectionHeader } from '../../../../components/layout/SectionTabs';

export default function IntegrationsLayout({ children }: { children: React.ReactNode }) {
    return (
        <>
            <div className="px-4 md:px-8 pt-6 max-w-[1400px] mx-auto">
                <SectionHeader
                    title="Integrations"
                    description="Where this agent gets live data: the systems it can read from while it answers."
                />
            </div>
            {children}
        </>
    );
}
