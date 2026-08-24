// Mirrors the API's public_auth, which has the final say.

export const MAX_ORIGINS = 50;

const DEFAULT_PORTS: Record<string, string> = { http: '80', https: '443' };

export function normaliseOrigin(value: string): string | null {
    const trimmed = value.trim();
    if (!trimmed || trimmed.toLowerCase() === 'null') return null;
    // Reject whitespace first: URL parsing may encode a space instead of failing.
    if (/\s/.test(trimmed)) return null;

    const candidate = trimmed.includes('://') ? trimmed : `https://${trimmed}`;

    let url: URL;
    try {
        url = new URL(candidate);
    } catch {
        return null;
    }

    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;
    if (!url.hostname) return null;

    const scheme = url.protocol.slice(0, -1);
    const host = url.hostname.replace(/^\[|\]$/g, '');
    if (!url.port || url.port === DEFAULT_PORTS[scheme]) return `${scheme}://${host}`;
    return `${scheme}://${host}:${url.port}`;
}

export function splitWildcard(entry: string): { scheme: string; wildcard: boolean; host: string } {
    const trimmed = entry.trim();
    const marker = trimmed.indexOf('://');
    const scheme = marker === -1 ? '' : trimmed.slice(0, marker).toLowerCase();
    let host = marker === -1 ? trimmed : trimmed.slice(marker + 3);
    const wildcard = host.startsWith('*.');
    if (wildcard) host = host.slice(2);
    return { scheme, wildcard, host };
}

export function normaliseEntry(entry: string): string | null {
    const trimmed = entry.trim();
    if (!trimmed || trimmed.toLowerCase() === 'null' || /\s/.test(trimmed)) return null;

    const { scheme, wildcard, host } = splitWildcard(trimmed);
    if (scheme && scheme !== 'http' && scheme !== 'https') return null;
    if (!host || host.startsWith('*') || host.startsWith('.')) return null;

    const parsed = normaliseOrigin(`${scheme || 'https'}://${host}`);
    if (!parsed) return null;
    let hostPort = parsed.split('://')[1] ?? '';
    if (!hostPort) return null;

    if (!scheme) {
        const typedPort = (host.split('/')[0] ?? '').split(':').pop() ?? '';
        if (/^\d+$/.test(typedPort) && !hostPort.includes(':') && typedPort !== '80' && typedPort !== '443') {
            hostPort = `${hostPort}:${Number(typedPort)}`;
        }
    }
    const prefix = wildcard ? '*.' : '';
    return scheme ? `${scheme}://${prefix}${hostPort}` : `${prefix}${hostPort}`;
}

// The dot matters: without it *.shop.com would match evilshop.com; the bare apex needs its own entry.
export function matches(entry: string, origin: string): boolean {
    const stored = normaliseEntry(entry);
    if (!stored) return false;
    const { scheme, wildcard, host } = splitWildcard(stored);
    const [originScheme, originHost] = origin.split('://');
    if (!originHost) return false;
    if (scheme && originScheme !== scheme) return false;
    if (!wildcard) return originHost === host;
    return originHost.endsWith(`.${host}`);
}

export function admits(entries: string[], candidate: string, dashboardOrigin?: string | null): string | null {
    const origin = normaliseOrigin(candidate);
    if (!origin) return null;
    if (dashboardOrigin && normaliseOrigin(dashboardOrigin) === origin) return 'this dashboard (always admitted)';
    return entries.find((entry) => matches(entry, origin)) ?? null;
}

export interface EntryProblem {
    entry: string;
    reason: string;
}

export function describeProblem(raw: string, existing: string[]): EntryProblem | null {
    const entry = raw.trim();
    if (!entry) return { entry, reason: 'Enter a domain.' };
    const spacedPort = entry.match(/^(\S+)\s+(\d{2,5})$/);
    if (spacedPort) {
        return {
            entry,
            reason:
                'A domain cannot contain a space. Write the port with a colon — ' +
                `for example ${spacedPort[1]}:${spacedPort[2]}.`,
        };
    }

    const normalised = normaliseEntry(entry);
    if (!normalised) {
        return {
            entry,
            reason:
                'That is not a domain the browser could send as an Origin. Use a host ' +
                'like shop.example.com or localhost:3001, optionally with http:// or https://.',
        };
    }
    if (existing.includes(normalised)) {
        return { entry: normalised, reason: 'Already registered.' };
    }
    if (existing.length >= MAX_ORIGINS) {
        return { entry: normalised, reason: `You can register at most ${MAX_ORIGINS} domains.` };
    }
    return null;
}

export type OriginsStatus = 'loading' | 'ready' | 'saving' | 'error';

// Saves replace the whole list, so refuse until a read succeeded or one save would wipe every domain.
export function canWriteOrigins(loaded: boolean, status: OriginsStatus): boolean {
    return loaded && status !== 'loading' && status !== 'saving';
}

export function nextOriginsAfterAdd(
    current: string[], raw: string, loaded: boolean, status: OriginsStatus,
): string[] | null {
    if (!canWriteOrigins(loaded, status)) return null;
    const entry = normaliseEntry(raw);
    if (!entry || current.includes(entry) || current.length >= MAX_ORIGINS) return null;
    return [...current, entry];
}

export function nextOriginsAfterRemove(
    current: string[], entry: string, loaded: boolean, status: OriginsStatus,
): string[] | null {
    if (!canWriteOrigins(loaded, status)) return null;
    if (!current.includes(entry)) return null;
    return current.filter((existing) => existing !== entry);
}
