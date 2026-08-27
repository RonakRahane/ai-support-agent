// An unknown status never reads as connected, and an unknown install error still reads as a failure.

import type { Tone } from '@repo/ui/tone';

export const CALLBACK_ERRORS: Record<string, string> = {
    invalid_signature: 'The response from Shopify could not be verified. Please try again.',
    missing_parameters: 'Shopify did not return the expected information. Please try again.',
    authorization_failed: 'Shopify declined the authorization. Please restart the install.',
};

export const CONNECTED_NOTICE = 'Store connected successfully.';

// One-time code for claiming an approved install; the page posts it with the merchant's own session.
export const COMPLETE_PARAM = 'shopify_complete';

export function completionFailure(status: number): string | null {
    if (status === 403) return 'This install was started from a different account.';
    if (status === 404) return 'This install link expired — connect again.';
    return null;
}

export function withoutParam(query: string, name: string): string {
    const params = new URLSearchParams(query);
    params.delete(name);
    const rest = params.toString();
    return rest ? `?${rest}` : '';
}

export function carriesShopifyOutcome(query: string): boolean {
    const params = new URLSearchParams(query);
    return [COMPLETE_PARAM, 'shopify', 'shopify_error'].some((name) => params.has(name));
}

export type CallbackOutcome =
    | { kind: 'none' }
    | { kind: 'error'; message: string }
    | { kind: 'notice'; message: string };

export function callbackOutcome(
    shopifyError: string | null,
    shopifyStatus: string | null,
): CallbackOutcome {
    if (shopifyError) {
        return {
            kind: 'error',
            message: CALLBACK_ERRORS[shopifyError] ?? 'The Shopify install did not complete.',
        };
    }
    if (shopifyStatus === 'connected') {
        return { kind: 'notice', message: CONNECTED_NOTICE };
    }
    return { kind: 'none' };
}

export interface StatusBadge {
    label: string;
    tone: Tone;
}

export const DISCONNECTED: StatusBadge = { label: 'Disconnected', tone: 'neutral' };

const STATUS_CONFIG: Record<string, StatusBadge> = {
    active: { label: 'Connected', tone: 'success' },
    error: { label: 'Needs attention', tone: 'warning' },
    revoked: DISCONNECTED,
};

export function connectionStatus(status: string): StatusBadge {
    return STATUS_CONFIG[status] ?? DISCONNECTED;
}

const STALE_AFTER_MS = 45 * 60 * 1000;

export interface VerificationLine {
    label: string;
    tone: Tone;
}

export function verificationLine(
    lastVerifiedAt: string | null,
    now: number = Date.now(),
): VerificationLine {
    if (!lastVerifiedAt) {
        return { label: 'Not checked yet', tone: 'neutral' };
    }

    const at = Date.parse(lastVerifiedAt);
    if (Number.isNaN(at)) {
        return { label: 'Not checked yet', tone: 'neutral' };
    }

    const elapsed = Math.max(0, now - at);
    const label = `Checked ${describeElapsed(elapsed)}`;
    return { label, tone: elapsed > STALE_AFTER_MS ? 'warning' : 'neutral' };
}

export function describeElapsed(ms: number): string {
    const minutes = Math.floor(ms / 60000);
    if (minutes < 1) return 'just now';
    if (minutes < 60) return `${minutes} ${minutes === 1 ? 'minute' : 'minutes'} ago`;

    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours} ${hours === 1 ? 'hour' : 'hours'} ago`;

    const days = Math.floor(hours / 24);
    return `${days} ${days === 1 ? 'day' : 'days'} ago`;
}

export function knowledgeLine(indexedAt: string | null, documents: number): string {
    if (documents === 0) return 'Nothing imported yet';
    if (!indexedAt) return 'Indexing';

    const at = Date.parse(indexedAt);
    if (Number.isNaN(at)) return 'Indexing';
    return `Refreshed ${describeElapsed(Math.max(0, Date.now() - at))}`;
}

export function scopeGapLine(scope: string, tools: string[]): string {
    const list = tools.join(', ');
    // Shopify never widens scopes after install, so missing ones need a reconnect.
    return `Missing ${scope} — ${list} ${tools.length === 1 ? 'is' : 'are'} not offered to the agent until the store is reconnected.`;
}

// '' (All agents) must send null, since the API looks up '' as an id; undefined means the page's agent.
export function installAgentId(selected: string | undefined, active: string | null): string | null {
    if (selected === undefined) return active;
    if (selected === '') return null;
    return selected;
}
