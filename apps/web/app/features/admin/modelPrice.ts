// Prices are dollars per 1M tokens, kept as text so 0.0003 can be typed.

const PRICE = /^(\d+\.?\d*|\.\d+)$/;

// The typed text as dollars, or null when it is not a plain number of 0 or more.
export function parsePrice(text: string): number | null {
    const trimmed = text.trim();
    return PRICE.test(trimmed) ? Number(trimmed) : null;
}

// A stored price as editable text, never in exponent form (3e-7 shows as 0.0000003).
export function priceText(price: number): string {
    return price.toLocaleString('en-US', { useGrouping: false, maximumFractionDigits: 12 });
}
