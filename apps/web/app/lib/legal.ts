// Bump TERMS_VERSION on a material change: every account must then accept again before using the dashboard.

export const LEGAL = {
    operator: 'Questo',
    // PLACEHOLDER: replace with the real privacy and legal address before launch.
    contactEmail: 'privacy@questo.example',
    governingLaw: 'India',
    lastUpdated: '16 October 2026',
} as const;

export const TERMS_VERSION = '2026-10-16';

export const TERMS_PATH = '/terms';
export const PRIVACY_PATH = '/privacy';

// A Google or Apple redirect cannot carry metadata, so the acceptance waits here until the dashboard saves it.
export const PENDING_ACCEPTANCE_KEY = 'questo:legal-accepted';

export interface LegalAcceptance {
    version: string;
    acceptedAt: string;
}

export function acceptanceRecord(now: Date = new Date()): LegalAcceptance {
    return { version: TERMS_VERSION, acceptedAt: now.toISOString() };
}

// The record lives in the Clerk user's unsafeMetadata under "legal"; only the current version counts.
export function hasAcceptedCurrentTerms(metadata: unknown): boolean {
    const legal = (metadata as { legal?: Partial<LegalAcceptance> } | null | undefined)?.legal;
    return legal?.version === TERMS_VERSION && typeof legal.acceptedAt === 'string';
}
