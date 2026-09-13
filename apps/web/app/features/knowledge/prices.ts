import type { KnowledgePrices } from '../../lib/api';

// Matches ESTIMATED_CHUNKS_PER_PAGE in the API's pricing module.
export const ESTIMATED_CHUNKS_PER_PAGE = 3;

function credits(n: number): string {
    const shown = Number.isInteger(n) ? String(n) : String(Number(n.toFixed(4)));
    return `${shown} credit${n === 1 ? '' : 's'}`;
}

export function crawlCostNote(prices: KnowledgePrices, pages: number): string {
    const perPage = prices.crawl_page + ESTIMATED_CHUNKS_PER_PAGE * prices.embedding_chunk;
    const most = Math.ceil(pages * perPage);
    const rates = `${credits(prices.crawl_page)} per page crawled and ${credits(prices.embedding_chunk)} per section indexed (about 2,000 characters)`;
    return pages === 1
        ? `About ${credits(most)}: ${rates}.`
        : `Up to about ${credits(most)} for ${pages.toLocaleString()} pages: ${rates}, charged on what is indexed.`;
}

export function indexingCostNote(prices: KnowledgePrices): string {
    return `Indexing uses ${credits(prices.embedding_chunk)} per section (about 2,000 characters), rounded up per file.`;
}

// Matches the API's CreditPricePatch rule: 0 to 1000, at most four decimals.
export function validCreditPrice(value: string): boolean {
    if (!/^\d+(\.\d{1,4})?$/.test(value.trim())) return false;
    const n = Number(value);
    return n >= 0 && n <= 1000;
}
