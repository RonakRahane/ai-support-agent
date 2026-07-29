import {
    ActivityIcon,
    AgentsIcon,
    AnalyticsIcon,
    BillingIcon,
    DashboardIcon,
    GapsIcon,
    type IconComponent,
    ImprovementIcon,
    IntegrationsIcon,
    MemoryIcon,
    PlatformIcon,
    PlaygroundIcon,
    RocketIcon,
    SettingsIcon,
    SourcesIcon,
    TestingIcon,
    UsageIcon,
} from '../icons';

import { AGENT_SECTIONS, type AgentSection } from './agentRoute';
import { atLeast } from '../../lib/roles';

export interface AccountNavItem {
    href: string;
    label: string;
    icon: IconComponent;
}

export interface AgentNavItem {
    section: AgentSection;
    label: string;
    icon: IconComponent;
}

export const ACCOUNT_NAV: AccountNavItem[] = [
    { href: '/onboarding', label: 'Get started', icon: RocketIcon },
    { href: '/', label: 'Dashboard', icon: DashboardIcon },
    { href: '/agents', label: 'Agents', icon: AgentsIcon },
    { href: '/usage', label: 'Usage', icon: UsageIcon },
    { href: '/billing', label: 'Billing', icon: BillingIcon },
    { href: '/settings', label: 'Settings', icon: SettingsIcon },
];

// Hiding this entry is a courtesy; /api/v1/admin/* is guarded on the server.
export const PLATFORM_NAV: AccountNavItem[] = [
    { href: '/admin', label: 'Platform', icon: PlatformIcon },
];

// Unknown is not an administrator: the entry stays hidden while loading or after a failure.
export function accountNavFor(role: string | undefined): AccountNavItem[] {
    return atLeast(role, 'super_admin') ? [...ACCOUNT_NAV, ...PLATFORM_NAV] : ACCOUNT_NAV;
}

export const AGENT_NAV: AgentNavItem[] = [
    { section: 'playground', label: 'Playground', icon: PlaygroundIcon },
    { section: 'sources', label: 'Sources', icon: SourcesIcon },
    { section: 'testing', label: 'Testing', icon: TestingIcon },
    { section: 'analytics', label: 'Analytics', icon: AnalyticsIcon },
    { section: 'activity', label: 'Activity', icon: ActivityIcon },
    { section: 'gaps', label: 'Knowledge gaps', icon: GapsIcon },
    { section: 'memory', label: 'Memory', icon: MemoryIcon },
    { section: 'improvement', label: 'Improvement', icon: ImprovementIcon },
    { section: 'integrations', label: 'Integrations', icon: IntegrationsIcon },
    { section: 'settings', label: 'Settings', icon: SettingsIcon },
];

if (AGENT_NAV.length !== AGENT_SECTIONS.length) {
    throw new Error('AGENT_NAV and AGENT_SECTIONS have drifted apart');
}
