'use client';

import { use, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Search } from '../../../../components/glyphs';
import { Input } from '@repo/ui/field';

import { agentPath } from '../../../../components/layout/agentRoute';
import { carriesShopifyOutcome } from '../../../../features/integrations/shopify';
import { IntegrationCard } from '../../../../features/integrations/IntegrationCard';
import { INTEGRATIONS, filterIntegrations } from '../../../../features/integrations/catalog';

export default function IntegrationsPage({ params }: { params: Promise<{ agentId: string }> }) {
    const { agentId } = use(params);
    const [searchQuery, setSearchQuery] = useState('');
    const router = useRouter();

    // Shopify's install can return here, so pass the query string on to the Shopify page.
    useEffect(() => {
        if (carriesShopifyOutcome(window.location.search)) {
            router.replace(`${agentPath(agentId, 'integrations', 'shopify')}${window.location.search}`);
        }
    }, [agentId, router]);

    const filteredIntegrations = filterIntegrations(INTEGRATIONS, searchQuery);

    return (
        <div className="flex flex-col">
            <div className="flex-1 w-full max-w-[1400px] mx-auto px-4 md:px-8 pb-12 pt-6 space-y-4 sm:space-y-6 animate-fade-in">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-ghost pb-6">
                    <div>
                        <h2 className="text-[14px] font-medium tracking-tight text-foreground">
                            Integrations
                        </h2>
                        <p className="text-xs sm:text-sm text-muted mt-1 font-medium">
                            Connect your AI agent with workspace apps, CRMs, and store platforms.
                        </p>
                    </div>

                    <div className="relative w-full sm:w-64">
                        <Search size={14} className="absolute left-3 top-1/2 z-10 -translate-y-1/2 text-muted" />
                        <Input
                            type="text"
                            aria-label="Search apps"
                            placeholder="Search apps..."
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            inputClassName="pl-8"
                        />
                    </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                    {filteredIntegrations.map((item) => (
                        <IntegrationCard key={item.id} item={item} agentId={agentId} />
                    ))}
                </div>
            </div>

        </div>
    );
}
