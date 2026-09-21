// The footer is skipped: its copy is the owner's to change.

const url = process.argv[2] ?? "http://localhost:3001/";

// Whole words or phrases, any case.
const BANNED = [
  "llm",
  "rag",
  "retrieval",
  "vector",
  "vectors",
  "embedding",
  "embeddings",
  "rerank",
  "reranker",
  "chunk",
  "chunks",
  "token",
  "tokens",
  "trace",
  "traces",
  "tenant",
  "tenants",
  "oauth",
  "scope",
  "scopes",
  "schema",
  "api",
  "json",
  "pipeline",
  "graph",
  "node",
  "nodes",
  "prompt",
  "prompts",
  "hallucinate",
  "hallucination",
  "hallucinations",
  "latency",
  "threshold",
  "grounding",
  "groundedness",
  "citation",
  "citations",
  "cited",
  "escalation",
  "escalations",
  "escalate",
  "escalated",
  "guardrail",
  "guardrails",
  "redaction",
  "cluster",
  "clusters",
  "clustered",
  "ingest",
  "ingestion",
  "crawl",
  "crawler",
  "crawling",
  "webhook",
  "webhooks",
  "langgraph",
  "pgvector",
  "postgres",
  "postgresql",
  "cohere",
  "docker",
  "fastapi",
  "redis",
  "mit",
  "open source",
  "self-host",
  "self-hosted",
  "self-hosting",
];

// Competitor names match their capitalised form only, so "fine" or "data" never trip them.
const NAMES = [
  "Intercom",
  "Fin",
  "Zendesk",
  "Gorgias",
  "Tidio",
  "Gladly",
  "Ada",
  "Kustomer",
];

// "model" is allowed only in the pricing phrases below, and for a product year ("the 2024 model").
const MODEL_OK =
  /\b(?:basic|pro)\s+models?\b|\bmodel picker\b|\b\d{4}\s+model\b/gi;

const ENTITIES = {
  amp: "&",
  lt: "<",
  gt: ">",
  quot: '"',
  apos: "'",
  nbsp: " ",
};

function decode(s) {
  return s
    .replace(/&#x([0-9a-f]+);/gi, (_, h) =>
      String.fromCodePoint(parseInt(h, 16)),
    )
    .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(Number(d)))
    .replace(/&([a-z]+);/gi, (m, n) => ENTITIES[n.toLowerCase()] ?? m);
}

function visibleText(html) {
  const meta = [
    ...html.matchAll(
      /<meta[^>]+(?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)"[^>]*content="([^"]*)"/gi,
    ),
  ].map((m) => m[1]);
  const body = html
    .replace(/<footer[\s\S]*?<\/footer>/gi, " ")
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<!--[\s\S]*?-->/g, " ")
    .replace(/<[^>]+>/g, " ");
  return decode([body, ...meta].join(" "))
    .replace(/\s+/g, " ")
    .trim();
}

function escape(word) {
  return word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+");
}

function find(text, pattern) {
  const hits = [];
  for (const m of text.matchAll(pattern)) {
    const from = Math.max(0, m.index - 50);
    const to = Math.min(text.length, m.index + m[0].length + 50);
    hits.push({ word: m[0], context: text.slice(from, to) });
  }
  return hits;
}

const res = await fetch(url);
if (!res.ok) {
  console.error(`copy-check: ${url} answered ${res.status}`);
  process.exit(2);
}
const text = visibleText(await res.text());

const hits = [
  ...BANNED.flatMap((w) =>
    find(text, new RegExp(`(?<![\\w-])${escape(w)}(?![\\w-])`, "gi")),
  ),
  ...NAMES.flatMap((w) => find(text, new RegExp(`\\b${escape(w)}\\b`, "g"))),
  ...find(text.replace(MODEL_OK, " "), /\bmodels?\b/gi),
];

if (hits.length === 0) {
  console.log(
    `copy-check: clean (${text.length.toLocaleString()} characters checked)`,
  );
  process.exit(0);
}

for (const h of hits) console.log(`${h.word.padEnd(14)} …${h.context}…`);
console.log(`\ncopy-check: ${hits.length} banned word(s) on ${url}`);
process.exit(1);
