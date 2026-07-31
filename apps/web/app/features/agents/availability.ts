import { timeAgo } from '../inbox/format';

export const STALE_ONLINE_MS = 12 * 60 * 60 * 1000;

export function availabilityStamp(
    available: boolean,
    savedAvailable: boolean | null,
    since: string | null,
    now: number = Date.now(),
): string | null {
    if (!since || savedAvailable === null || available !== savedAvailable) return null;
    const changed = Date.parse(since);
    if (Number.isNaN(changed)) return null;
    const ago = timeAgo(since, now);
    if (!available) return `Turned off ${ago}.`;
    return now - changed > STALE_ONLINE_MS
        ? `Turned on ${ago} — still accurate? Visitors are told the team is online.`
        : `Turned on ${ago}.`;
}
