export type IntegrationCategory =
    | 'Communication'
    | 'E-Commerce'
    | 'Support'
    | 'CRM'
    | 'Payments';

export interface Integration {
    id: string;
    name: string;
    description: string;
    icon: string;
    badge?: string;
    built: boolean;
    availabilityNote?: string;
    category: IntegrationCategory;
}

export const INTEGRATIONS: Integration[] = [
    {
        id: 'shopify',
        name: 'Shopify',
        description:
            'Connect your store so the agent can answer order, delivery and product questions from live data — and import your policies as knowledge.',
        icon: '/icons/integrations/shopify.svg',
        built: true,
        category: 'E-Commerce',
    },
    {
        id: 'slack',
        name: 'Slack',
        description: 'Send hand-offs to a Slack channel and reply from there.',
        icon: '/icons/integrations/slack.svg',
        built: false,
        availabilityNote: 'Not available yet — escalations go to the Activity tab in the meantime.',
        category: 'Communication',
    },
    {
        id: 'gmail',
        name: 'Gmail',
        description: 'Connect your Gmail inbox to triage customer emails and draft replies.',
        icon: '/icons/integrations/gmail.svg',
        built: false,
        category: 'Communication',
    },
    {
        id: 'outlook',
        name: 'Outlook',
        description: 'Sync Microsoft Outlook mailboxes to handle customer emails and hand-offs.',
        icon: '/icons/integrations/outlook.svg',
        built: false,
        category: 'Communication',
    },
    {
        id: 'whatsapp',
        name: 'WhatsApp',
        description: 'Connect WhatsApp Business to answer customer messages directly.',
        icon: '/icons/integrations/whatsapp.svg',
        built: false,
        category: 'Communication',
    },
];

export function integrationBadgeLabel(integration: Pick<Integration, 'built' | 'badge'>): string | undefined {
    return integration.badge ?? (!integration.built ? 'Coming soon' : undefined);
}

export function filterIntegrations(integrations: Integration[], query: string): Integration[] {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return integrations;

    return integrations.filter(
        (item) =>
            item.name.toLowerCase().includes(normalized) ||
            item.description.toLowerCase().includes(normalized) ||
            item.category.toLowerCase().includes(normalized),
    );
}
