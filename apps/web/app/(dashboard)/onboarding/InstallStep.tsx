'use client';

import { useEffect, useState } from 'react';
import { Check, Copy, ShieldAlert } from '../../components/glyphs';
import { Button } from '@repo/ui/button';

import { embedSnippet } from '../agents/[agentId]/playground/embedSnippet';
import { agentPath } from '../../components/layout/agentRoute';
import { timeAgo } from '../../features/inbox/format';
import { snippetCredential } from '../../features/integrations/widgetKey';
import { API_URL, type WidgetKeyState } from '../../lib/api';
import { Problem } from './Problem';
import { StepLink } from './StepLink';

function Blocked() {
    return (
        <div className="flex gap-2.5 rounded-xl border border-warning/20 bg-warning/10 p-3">
            <ShieldAlert size={15} className="mt-0.5 shrink-0 text-warning" aria-hidden="true" />
            <p className="text-[11px] leading-relaxed text-muted">
                <span className="font-semibold text-warning">No domain is registered yet.</span>{' '}
                The widget will not appear on your site until you finish step 4.
            </p>
        </div>
    );
}

function Connected({ state }: { state: WidgetKeyState }) {
    if (!state.widget_first_seen_at) return null;
    return (
        <p className="text-[12px] leading-relaxed text-muted">
            First connected <span className="text-foreground">{timeAgo(state.widget_first_seen_at)}</span>
            {' · '}last <span className="text-foreground">{timeAgo(state.widget_last_seen_at)}</span>
            {state.widget_last_origin ? <> from <code className="font-mono text-foreground">{state.widget_last_origin}</code></> : null}.
        </p>
    );
}

export function InstallStep({ agentId, keyState, keyError, registeredDomains }: {
    agentId: string;
    keyState: WidgetKeyState | null;
    keyError: string | null;
    registeredDomains: number | null;
}) {
    const [host, setHost] = useState<string | null>(null);
    const [copied, setCopied] = useState(false);

    useEffect(() => setHost(window.location.origin), []);

    // No snippet until the widget key is read: a raw agent id stops working once the key rotates.
    const credential = snippetCredential(keyState, agentId);
    const code = host && credential ? embedSnippet(host, API_URL, credential) : '';

    return (
        <div className="space-y-2.5">
            {/* === 0, not falsy: null means still loading, so no warning flashes. */}
            {registeredDomains === 0 ? <Blocked /> : null}
            {keyState ? <Connected state={keyState} /> : null}
            <p className="text-[13px] leading-relaxed text-muted">
                Paste this immediately before <code className="font-mono">&lt;/body&gt;</code> on
                every page you want the agent on. Design changes you publish reach it automatically.
            </p>
            {keyError ? (
                <Problem
                    message={`Could not read this agent’s widget key: ${keyError}. Reload the page to try again.`}
                />
            ) : (
                <pre className="overflow-x-auto rounded-xl border border-ghost bg-base p-3.5 font-mono text-[11px] leading-relaxed text-foreground">
                    {code || 'Preparing the snippet…'}
                </pre>
            )}
            <div className="flex flex-wrap items-center gap-2">
                <Button
                    variant="primary"
                    disabled={!code}
                    icon={copied ? <Check size={13} /> : <Copy size={13} />}
                    onClick={() => { void navigator.clipboard.writeText(code); setCopied(true); }}
                >
                    {copied ? 'Copied' : 'Copy snippet'}
                </Button>
                <StepLink href={agentPath(agentId, 'settings', 'deploy')}>
                    Shopify, WordPress, React and REST
                </StepLink>
            </div>
            <p className="text-[11px] leading-relaxed text-muted">
                The key in it is public. Only the domains in step 4 can use it.
            </p>
        </div>
    );
}
