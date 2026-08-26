'use client';

// The server proxy strips the page; the empty sandbox is the browser's second layer of protection.

import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Panel } from '@repo/ui/card';
import { Input } from '@repo/ui/field';
import { errorMessage } from '../../../../../lib/api';
import { previewDocument } from '../../playground/previewDocument';
import type { WidgetDesign } from '@repo/widget-core/config';
import { useApi } from '../../../../../lib/useApi';

export function SitePreview({ agentId, agentName, design, apiBase }: {
    agentId: string; agentName: string; design: WidgetDesign | null; apiBase: string;
}) {
    const api = useApi();
    const [url, setUrl] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [siteHtml, setSiteHtml] = useState<string | null>(null);

    const load = async () => {
        if (!url.trim()) return;
        setBusy(true);
        setError(null);
        try {
            const page = await api.previewMerchantPage(agentId, url.trim());
            setSiteHtml(page.html);
        } catch (err) {
            setError(errorMessage(err));
            setSiteHtml(null);
        } finally {
            setBusy(false);
        }
    };

    return (
        <Panel
            title="See it on your site"
            hint="Your page with the widget on top. The page itself is not clickable in the preview."
        >
            <div className="flex gap-2">
                <Input
                    label="Page URL"
                    placeholder="https://your-store.example/products"
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    error={error}
                    className="flex-1"
                />
                <div className="pt-6">
                    <Button onClick={load} loading={busy}>Preview</Button>
                </div>
            </div>

            {siteHtml !== null && design && (
                <div className="relative mt-4 h-[420px] overflow-hidden rounded-xl border border-ghost">
                    {/* Keep the sandbox empty: scripts would run the proxied page and same-origin would expose this app. */}
                    <iframe
                        title="Your page, rendered inert"
                        sandbox=""
                        srcDoc={siteHtml}
                        className="h-full w-full border-0"
                    />
                    <iframe
                        title="Widget preview"
                        srcDoc={previewDocument(design, { agentId, apiBase, agentName, scene: 'blank', cacheToken: 0 })}
                        className="pointer-events-auto absolute bottom-0 right-0 h-40 w-40 border-0 bg-transparent"
                        // This frame is the app's own document: it needs scripts, so it is deliberately not sandboxed.
                        allowTransparency
                    />
                </div>
            )}
        </Panel>
    );
}
