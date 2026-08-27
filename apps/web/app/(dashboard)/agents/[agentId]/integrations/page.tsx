'use client';

import { Card } from '@repo/ui/card';
import { use, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Search } from '../../../../components/glyphs';
import { Input } from '@repo/ui/field';

import { agentPath } from '../../../../components/layout/agentRoute';
import { carriesShopifyOutcome } from '../../../../features/integrations/shopify';

interface Integration {
    id: string;
    name: string;
    description: string;
    icon: string;
    badge?: string;
    built: boolean;
    category: 'Communication' | 'E-Commerce' | 'Support' | 'CRM' | 'Payments';
}

const INTEGRATIONS: Integration[] = [
    {
        id: 'shopify',
        name: 'Shopify',
        description: 'Connect your store so the agent can answer order, delivery and product questions from live data — and import your policies as knowledge.',
        icon: 'https://cdn.svgporn.com/logos/shopify.svg',
        built: true,
        category: 'E-Commerce',
    },
    {
        id: 'slack',
        name: 'Slack',
        description: 'Send hand-offs to a Slack channel and reply from there.',
        icon: 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/slack/slack-original.svg',
        built: false,
        category: 'Communication',
    },
];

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

    const filteredIntegrations = INTEGRATIONS.filter((item) =>
        item.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        item.description.toLowerCase().includes(searchQuery.toLowerCase())
    );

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

function IntegrationCard({ item, agentId }: { item: Integration; agentId: string }) {
    return (
        <Card className="flex flex-col justify-between shadow-sm transition-all duration-200 hover:border-subtle">
            <div>
                <div className="w-10 h-10 rounded-lg bg-surface-hover border border-ghost flex items-center justify-center mb-3.5 p-2">
                    <img src={item.icon} alt={item.name} className="w-full h-full object-contain" />
                </div>
                <h3 className="text-sm font-semibold text-foreground mb-1">{item.name}</h3>
                <p className="text-xs text-muted leading-relaxed line-clamp-3 mb-5 font-normal">
                    {item.description}
                </p>
            </div>
            <div className="pt-2 border-t border-ghost/40">
                {item.built ? (
                    <Link
                        href={`${agentPath(agentId, 'integrations')}/${item.id}`}
                        className="block w-full py-1.5 px-3 rounded-lg border border-ghost bg-surface-hover hover:bg-surface-hover/60 text-foreground text-xs font-semibold transition-colors text-center"
                    >
                        Install
                    </Link>
                ) : (
                    <p className="text-[11px] text-muted text-center py-1.5">
                        Not available yet — escalations go to the Activity tab in the meantime.
                    </p>
                )}
            </div>
        </Card>
    );
}
