// Accepts one plain address only, so the mailto link cannot gain a cc, subject or second recipient.

const PLAIN_EMAIL = /^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$/;

// Same pattern as the server; rechecked because older tickets may predate the server check.
export function replyToAddress(context: Record<string, unknown> | null | undefined): string | null {
    const classification = context?.classification;
    if (!classification || typeof classification !== 'object') return null;
    const contact = (classification as Record<string, unknown>).contact;
    if (typeof contact !== 'string') return null;
    const address = contact.trim();
    return address.length <= 200 && PLAIN_EMAIL.test(address) ? address : null;
}
