'use client';

import { useState } from 'react';
import { Check, Code2, Copy, Globe, Laptop, Tag, Terminal } from '../../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { embedSnippet } from '../../playground/embedSnippet';

type Platform = 'html' | 'shopify' | 'wordpress' | 'gtm' | 'react' | 'api';

const TABS: Array<{ id: Platform; label: string; icon: typeof Code2 }> = [
    { id: 'html', label: 'HTML', icon: Code2 },
    { id: 'shopify', label: 'Shopify', icon: Globe },
    { id: 'wordpress', label: 'WordPress', icon: Globe },
    { id: 'gtm', label: 'Tag Manager', icon: Tag },
    { id: 'react', label: 'React / Next.js', icon: Laptop },
    { id: 'api', label: 'REST API', icon: Terminal },
];

const Mono = ({ children }: { children: React.ReactNode }) => (
    <code className="font-mono text-foreground">{children}</code>
);

function reactSnippet(hostUrl: string, apiBase: string, agentId: string): string {
    return `// app/support-widget.tsx
'use client';
import Script from 'next/script';

export default function SupportWidget() {
  return (
    <Script
      src="${hostUrl}/widget.js"
      data-agent-id="${agentId}"
      data-api-base="${apiBase}"
      strategy="afterInteractive"
    />
  );
}`;
}

function curlSnippet(apiBase: string): string {
    return `# The widget exchanges the agent id for a short-lived session token first;
# the server checks the browser-set Origin against the registered domains.
curl -X POST "${apiBase}/api/v1/public/session" \\
  -H "Content-Type: application/json" \\
  -H "Origin: https://shop.example.com" \\
  -d '{"agent_id": "AGENT_ID"}'

curl -X POST "${apiBase}/api/v1/public/chat" \\
  -H "Content-Type: application/json" \\
  -H "Origin: https://shop.example.com" \\
  -H "Authorization: Bearer \${SESSION_TOKEN}" \\
  -d '{"message": "What is your shipping policy?"}'`;
}

const STEPS: Record<Platform, React.ReactNode[]> = {
    html: [
        <>Paste it immediately before the closing <Mono>&lt;/body&gt;</Mono> tag.</>,
        <>Reload the page. The launcher appears once it has loaded.</>,
    ],
    shopify: [
        <>Admin → Online Store → Themes → <Mono>…</Mono> → Edit code.</>,
        <>Open Layout → <Mono>theme.liquid</Mono>.</>,
        <>Paste above <Mono>&lt;/body&gt;</Mono> and Save. No Liquid of its own is needed.</>,
    ],
    wordpress: [
        <>Appearance → Theme File Editor → <Mono>footer.php</Mono>, or any &ldquo;insert
            headers and footers&rdquo; plugin.</>,
        <>Paste into the footer slot so it loads after the page content.</>,
        <>On a block theme without <Mono>footer.php</Mono>, use the plugin route — editing a block
            template will not survive a theme update.</>,
    ],
    gtm: [
        <>New Tag → Custom HTML, and paste the snippet as-is.</>,
        <>Trigger: All Pages.</>,
        <>Leave <Mono>document.write</Mono> unchecked.</>,
    ],
    react: [
        <>Render <Mono>&lt;SupportWidget /&gt;</Mono> once in your root layout.</>,
        <>Any React app can append the same tag in an effect instead; the widget guards against
            being mounted twice.</>,
    ],
    api: [
        <>The two calls the widget makes. Substitute your agent id and your own origin.</>,
        <>Send <Mono>Accept: text/event-stream</Mono> on the second call for SSE instead of JSON.</>,
    ],
};

function CopyBlock({ code }: { code: string }) {
    const [copied, setCopied] = useState(false);

    const copy = () => {
        void navigator.clipboard.writeText(code).then(() => {
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        });
    };

    return (
        <div className="overflow-hidden rounded-xl border border-ghost bg-surface-hover">
            <div className="flex justify-end border-b border-ghost px-2 py-1.5">
                <Button
                    variant="secondary"
                    size="sm"
                    onClick={copy}
                    icon={copied ? <Check size={12} /> : <Copy size={12} />}
                >
                    {copied ? 'Copied' : 'Copy'}
                </Button>
            </div>
            <pre className="overflow-x-auto whitespace-pre p-3.5 font-mono text-[11px] leading-relaxed text-foreground">
                {code}
            </pre>
        </div>
    );
}

export default function InstallSnippets({ hostUrl, apiBase, agentId }: {
    hostUrl: string; apiBase: string; agentId: string;
}) {
    const [tab, setTab] = useState<Platform>('html');

    const html = embedSnippet(hostUrl, apiBase, agentId);
    const code = tab === 'react' ? reactSnippet(hostUrl, apiBase, agentId)
        : tab === 'api' ? curlSnippet(apiBase)
            : html;

    return (
        <Card className="space-y-4">
            <div>
                <h2 className="text-[13px] font-semibold text-foreground">Install</h2>
                <p className="mt-1 text-[11px] leading-relaxed text-muted">
                    Paste this once. Design changes you publish in the Playground reach every installed page automatically.
                </p>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
                {TABS.map(({ id, label, icon: Icon }) => (
                    <button
                        key={id}
                        onClick={() => setTab(id)}
                        className={`flex shrink-0 items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-medium transition-colors ${tab === id
                            ? 'border-subtle bg-surface-hover text-foreground'
                            : 'border-ghost bg-surface text-muted hover:text-foreground'}`}
                    >
                        <Icon size={12} strokeWidth={1.8} /> {label}
                    </button>
                ))}
            </div>

            <CopyBlock code={code} />

            <ol className="list-inside list-decimal space-y-1.5 text-[11px] leading-relaxed text-muted">
                {STEPS[tab].map((step, index) => <li key={index}>{step}</li>)}
            </ol>

            <p className="text-[11px] leading-relaxed text-muted">
                Need one page to look different? Add <Mono>data-override-color1</Mono>, or another design
                field with the <Mono>data-override-</Mono> prefix, to that page&apos;s tag.
            </p>

            <CspNote hostUrl={hostUrl} apiBase={apiBase} />
        </Card>
    );
}

function originOf(url: string): string {
    try { return new URL(url).origin; } catch { return url; }
}

function CspNote({ hostUrl, apiBase }: { hostUrl: string; apiBase: string }) {
    return (
        <details className="text-[11px] leading-relaxed text-muted">
            <summary className="cursor-pointer text-foreground">If your site sends a Content-Security-Policy</summary>
            <ul className="mt-2 list-inside list-disc space-y-1">
                <li><Mono>script-src {originOf(hostUrl)}</Mono> — where the widget loads from</li>
                <li><Mono>connect-src {originOf(apiBase)}</Mono> — the API it talks to</li>
                <li><Mono>style-src &apos;unsafe-inline&apos;</Mono> — the widget styles its own frame</li>
                <li><Mono>img-src data:</Mono> — only for the Noise launcher style</li>
                <li>If the policy limits Trusted Types, add <Mono>support-widget</Mono> to <Mono>trusted-types</Mono></li>
            </ul>
            <p className="mt-2">
                A page that blocks it gets no widget rather than a broken one, and the browser console
                says why, starting with <Mono>[support-widget]</Mono>.
            </p>
        </details>
    );
}
