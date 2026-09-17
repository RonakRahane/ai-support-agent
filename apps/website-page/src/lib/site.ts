// Null until NEXT_PUBLIC_SITE_URL is set, so nothing on the page points at localhost.

const raw = (process.env.NEXT_PUBLIC_SITE_URL || "").replace(/\/+$/, "");

export const SITE_URL: string | null = raw || null;

// The one-sentence definition the page, its metadata and llms.txt share.
export const DEFINITION =
  "Questo is an AI customer support agent for websites and Shopify stores. It answers customers from your own pages, help docs and files (and, with Shopify connected, your store policies and order details), shows its sources, and hands hard questions to your team.";

export const DESCRIPTION =
  "Questo answers your customers from your own pages, help docs and files, on any website or Shopify store. It shows its sources and hands hard questions to your team.";
