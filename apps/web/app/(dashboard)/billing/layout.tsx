'use client';

import { SectionHeader } from '../../components/layout/SectionTabs';

export default function BillingLayout({ children }: { children: React.ReactNode }) {
    return (
        <>
            <div className="mx-auto max-w-[1400px] px-4 pt-6 md:px-8">
                <SectionHeader
                    title="Billing"
                    description="Your plan, your credits, and what used them."
                />
            </div>
            {children}
        </>
    );
}
