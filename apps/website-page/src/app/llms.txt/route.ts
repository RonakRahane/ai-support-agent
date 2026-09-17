import { BRAND } from "@/lib/brand";
import { DEFINITION, SITE_URL } from "@/lib/site";
import { SIGN_IN_URL, SIGN_UP_URL } from "@/components/links";
import { PLANS } from "@/components/sections/economicsData";

export const dynamic = "force-static";

const FEATURES = [
  "Answers customers in a chat on any website or Shopify store, using your web pages, help docs, PDF and text files, notes and, with Shopify connected, your store policies and order details.",
  "Lists the sources under every answer.",
  "Runs seven checks on every answer before it is sent; if one fails, the answer is held back and the customer is offered a person.",
  "Reads Shopify only: it cannot refund, cancel or change anything. Order details are shared only when the order number and email match.",
  "Hands hard questions to your team with a ticket: why it stopped, what the customer asked and what it searched. The reply appears in the same chat if your team is online.",
  "Learns from your team (Starter, Growth and Pro): a team reply becomes a reusable answer, tested on past questions before it goes live, and can be undone.",
  "Remembers notes you write, cites them, and remembers what a customer said earlier in the chat.",
  "Groups questions it could not answer into knowledge gaps, and asks again after you add the answer to check the fix.",
  "Testing in the dashboard before going live; install with one line in your theme.",
];

export function GET() {
  const lines = [
    `# ${BRAND}`,
    "",
    `> ${DEFINITION}`,
    "",
    "## What it does",
    ...FEATURES.map((f) => `- ${f}`),
    "",
    "## Plans (USD per month)",
    ...PLANS.map(
      (p) =>
        `- ${p.name}, ${p.price}: ${[p.credits, p.stores, ...p.items].join(", ")}`,
    ),
    "- An answer on the basic model uses 2–5 credits. Handing a chat to your team or asking the customer a question uses none.",
    "",
    "## Links",
    ...(SITE_URL ? [`- Website: ${SITE_URL}`] : []),
    `- Start for free: ${SIGN_UP_URL}`,
    `- Log in: ${SIGN_IN_URL}`,
    "",
  ];
  return new Response(lines.join("\n"), {
    headers: { "Content-Type": "text/plain; charset=utf-8" },
  });
}
