const MINUTE_MS = 60_000;
const DAY_MS = 86_400_000;

function parsed(value: string | null | undefined): number | null {
    if (!value) return null;
    const ms = Date.parse(value);
    return Number.isNaN(ms) ? null : ms;
}

export function timeAgo(
    value: string | null | undefined,
    now: number = Date.now(),
    unknown: string = 'an unknown time ago',
): string {
    const ms = parsed(value);
    if (ms === null) return unknown;

    const mins = Math.floor((now - ms) / MINUTE_MS);
    if (mins < 1) return 'just now';
    if (mins < 60) return `${mins} min ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs} hr ago`;
    return `${Math.floor(hrs / 24)}d ago`;
}

export function whenLabel(iso: string | null, now: number = Date.now()): string {
    if (!iso) return 'never';
    const ms = parsed(iso);
    if (ms === null) return 'unknown';
    const days = Math.floor((now - ms) / DAY_MS);
    return days < 1 ? 'today' : days === 1 ? 'yesterday' : `${days}d ago`;
}

export function localStamp(iso: string | null | undefined, fallback: string): string {
    const ms = parsed(iso);
    return ms === null ? fallback : new Date(ms).toLocaleString();
}
