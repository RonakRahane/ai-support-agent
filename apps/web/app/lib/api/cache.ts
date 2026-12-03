import { announceWrite, clearWriteListeners } from './writes';

export const TTL_MS = 30_000;

export const LIVE_TTL_MS = 5_000;

const LIVE: readonly (string | RegExp)[] = [
    '/api/v1/analytics',
    '/api/v1/traces',
    '/api/v1/credits',
    '/api/v1/billing/subscription',
    '/api/v1/inbox',
    /^\/api\/v1\/agents\/[^/]+\/improvement\/(?:measure|suggestions(?:\/ready-count)?|threshold-suggestion)(?:[?#]|$)/,
];

export function ttlFor(key: string): number {
    const live = LIVE.some((entry) => (typeof entry === 'string' ? key.startsWith(entry) : entry.test(key)));
    return live ? LIVE_TTL_MS : TTL_MS;
}

interface Entry {
    promise: Promise<unknown>;
    settledAt: number | null;
}

const store = new Map<string, Entry>();

const NEVER_CACHE = [
    '/api/v1/chat',
    '/api/v1/documents/',
];

function cacheable(path: string): boolean {
    return !NEVER_CACHE.some((prefix) => path.startsWith(prefix));
}

export function invalidationPrefix(path: string): string {
    const [withoutQuery] = path.split('?');
    const segments = (withoutQuery ?? '').split('/').filter(Boolean);
    return '/' + segments.slice(0, 3).join('/');
}

export function invalidate(prefix: string): void {
    for (const key of [...store.keys()]) {
        if (key.startsWith(prefix)) store.delete(key);
    }
}

const SIDE_EFFECTS: Record<string, readonly string[]> = {
    '/api/v1/account': ['/api/v1'],
    // Admin writes change the notice bar, plans, model names and credit prices merchants see.
    '/api/v1/admin': ['/api/v1/notice', '/api/v1/billing', '/api/v1/agents', '/api/v1/credits'],
    // Teaching an answer can close a gap and add a Q&A pair; saving notes re-indexes the Notes source.
    '/api/v1/agents': ['/api/v1/gaps', '/api/v1/qa', '/api/v1/documents'],
    '/api/v1/chat': [
        '/api/v1/agents', '/api/v1/credits', '/api/v1/traces', '/api/v1/analytics', '/api/v1/inbox',
        '/api/v1/billing', '/api/v1/gaps',
    ],
    // A deleted chat takes its runs, traces and tickets; the ledger keeps its charges.
    '/api/v1/conversations': [
        '/api/v1/analytics', '/api/v1/traces', '/api/v1/inbox', '/api/v1/agents', '/api/v1/credits',
    ],
    // A plan change grants or removes credits, and moves agents off models the new plan does not include.
    '/api/v1/billing': ['/api/v1/credits', '/api/v1/agents'],
    '/api/v1/documents': ['/api/v1/qa', '/api/v1/gaps'],
    // A ticket write moves its chat's status in the conversation lists.
    '/api/v1/inbox': ['/api/v1/analytics', '/api/v1/conversations'],
    // An approved pair is indexed as a source and can close the gap it answers.
    '/api/v1/qa': ['/api/v1/documents', '/api/v1/gaps'],
    '/api/v1/shopify': ['/api/v1/documents', '/api/v1/qa'],
    '/api/v1/traces': ['/api/v1/analytics', '/api/v1/agents', '/api/v1/credits'],
};

export function invalidateAfterWrite(path: string): void {
    const prefix = invalidationPrefix(path);
    const dropped = [prefix, ...(SIDE_EFFECTS[prefix] ?? [])];
    for (const each of dropped) invalidate(each);
    announceWrite({ path, dropped });
}

export function clearCache(): void {
    store.clear();
}

let owner: string | null | undefined;

// Remembers who filled the cache, since sign-out and sign-in may not remount with a user change.
export function claimCache(userId: string | null): void {
    if (owner !== undefined && owner !== userId) store.clear();
    owner = userId;
}

export function resetCacheForTests(): void {
    store.clear();
    owner = undefined;
    clearWriteListeners();
}

export interface DedupeOptions {
    now?: () => number;
    fresh?: boolean;
}

export function dedupe<T>(
    key: string,
    fetcher: () => Promise<T>,
    options: DedupeOptions | (() => number) = {},
): Promise<T> {
    const { now = Date.now, fresh = false } = typeof options === 'function' ? { now: options } : options;
    // Browser only: server module state is shared across requests and would leak data between merchants.
    if (typeof window === 'undefined') return fetcher();
    if (!cacheable(key)) return fetcher();

    const held = store.get(key);
    if (fresh && held && held.settledAt !== null) store.delete(key);

    const existing = store.get(key);
    if (existing) {
        const fresh = existing.settledAt === null || now() - existing.settledAt < ttlFor(key);
        if (fresh) return existing.promise as Promise<T>;
        store.delete(key);
    }

    const entry: Entry = { promise: Promise.resolve(), settledAt: null };
    entry.promise = fetcher().then(
        (value) => {
            entry.settledAt = now();
            return value;
        },
        (err) => {
            store.delete(key);
            throw err;
        },
    );
    store.set(key, entry);
    return entry.promise as Promise<T>;
}

export function cachedKeys(): string[] {
    return [...store.keys()];
}
