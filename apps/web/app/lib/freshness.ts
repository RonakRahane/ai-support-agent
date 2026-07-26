// A failed re-read keeps the figures but says so, because an old number shown as live is wrong.

export interface Freshness {
    readAt: number | null;
    failedAt: number | null;
}

export const FRESH: Freshness = { readAt: null, failedAt: null };

export function staleNote(freshness: Freshness, locale?: string): string | null {
    if (freshness.readAt === null || freshness.failedAt === null) return null;
    const at = new Date(freshness.readAt).toLocaleTimeString(locale, { hour: 'numeric', minute: '2-digit' });
    return `Could not refresh. These figures are from ${at}.`;
}
