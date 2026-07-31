// Parsing only; the layout decides whether the caller owns the agent.

const AGENT_ROUTE = /^\/agents\/([^/]+)(?:\/|$)/;

export function agentIdFromPath(pathname: string | null | undefined): string | null {
    if (!pathname) return null;
    const match = AGENT_ROUTE.exec(pathname);
    const raw = match?.[1];
    if (!raw) return null;
    try {
        return decodeURIComponent(raw);
    } catch {
        // A malformed escape is not an id.
        return null;
    }
}

export const AGENT_SECTIONS = [
    'playground',
    'sources',
    'testing',
    'analytics',
    'activity',
    'gaps',
    'memory',
    'improvement',
    'integrations',
    'settings',
] as const;

export type AgentSection = (typeof AGENT_SECTIONS)[number];

export const AGENT_HOME: AgentSection = 'playground';

export function agentPath(agentId: string, section: AgentSection | string = AGENT_HOME, sub = ''): string {
    const base = `/agents/${encodeURIComponent(agentId)}/${section}`;
    return sub ? `${base}/${sub}` : base;
}

export function agentSectionFromPath(pathname: string | null | undefined): string | null {
    if (!pathname) return null;
    const match = /^\/agents\/[^/]+\/([^/]+)/.exec(pathname);
    return match?.[1] ?? null;
}
