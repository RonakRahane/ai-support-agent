// Fixed to en-US so server and browser renders match; for spend only, not plan or pack prices.

export const COST_DECIMALS = 3;

const FORMAT = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: COST_DECIMALS,
    maximumFractionDigits: COST_DECIMALS,
});

export function usd(value: number | null | undefined): string {
    const amount = typeof value === 'number' && Number.isFinite(value) ? value : 0;
    // A tiny real cost is not free: it reads as under a tenth of a cent, never -$0.000.
    if (Math.abs(amount) < 0.0005) return amount > 0 ? '<$0.001' : FORMAT.format(0);
    return FORMAT.format(amount);
}
