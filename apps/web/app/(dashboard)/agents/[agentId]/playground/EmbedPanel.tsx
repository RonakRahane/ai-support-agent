'use client';

import { useCallback, useState } from 'react';
import { Skeleton } from '@repo/ui/skeleton';
import { Check, Copy, History } from '../../../../components/glyphs';
import { embedSnippet } from './embedSnippet';
import type { WidgetVersion } from '../../../../lib/api';
import { localStamp } from '../../../../lib/time';
import { DomainNotice } from '../../../../features/deploy/DomainNotice';
import { useWidgetKey } from '../../../../features/integrations/useWidgetKey';
import { snippetCredential } from '../../../../features/integrations/widgetKey';

interface Props {
    agentId: string;
    hostUrl: string;
    apiBase: string;
    versions: WidgetVersion[];
    onRollback: (version: number) => void;
}

const when = (iso: string) => localStamp(iso, 'unknown time');

function VersionRow({ entry, isCurrent, onRollback }: {
    entry: WidgetVersion; isCurrent: boolean; onRollback: (v: number) => void;
}) {
    return (
        <li className="flex items-center justify-between gap-3 py-1.5 border-b border-ghost last:border-0">
            <span className="text-[11px] text-muted">
                <span className="text-foreground font-medium">v{entry.version}</span>
                {' · '}{when(entry.published_at)}
                {isCurrent ? ' · live' : ''}
            </span>
            {isCurrent ? null : (
                <button onClick={() => onRollback(entry.version)}
                    className="text-[11px] text-muted hover:text-foreground underline underline-offset-2">
                    Roll back
                </button>
            )}
        </li>
    );
}

export default function EmbedPanel({ agentId, hostUrl, apiBase, versions, onRollback }: Props) {
    const [copied, setCopied] = useState(false);
    // Use the widget key, not the agent id, which stops working after the first key rotation.
    const key = useWidgetKey(agentId);
    const credential = snippetCredential(key.state, agentId);
    const snippet = credential ? embedSnippet(hostUrl, apiBase, credential) : null;

    const copy = useCallback(() => {
        if (!snippet) return;
        void navigator.clipboard.writeText(snippet).then(() => {
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        });
    }, [snippet]);

    return (
        <div className="p-5 space-y-4">
            <DomainNotice agentId={agentId} compact />
            <div>
                <h3 className="text-[13px] font-semibold text-foreground">Embed snippet</h3>
                <p className="text-[11px] text-muted mt-1 leading-relaxed">
                    Paste this once. Design changes you publish reach every installed page
                    automatically.
                </p>
            </div>

            {snippet ? (
                <div className="relative">
                    <pre className="text-[11px] font-mono bg-surface-hover border border-ghost rounded-lg p-3 overflow-x-auto text-foreground whitespace-pre">
                        {snippet}
                    </pre>
                    <button onClick={copy}
                        className="absolute top-2 right-2 p-1.5 rounded-md bg-card border border-ghost text-muted hover:text-foreground"
                        aria-label="Copy embed snippet">
                        {copied ? <Check size={13} strokeWidth={2} /> : <Copy size={13} strokeWidth={1.8} />}
                    </button>
                </div>
            ) : key.error ? (
                <p role="alert" className="text-[11px] text-danger leading-relaxed">
                    Could not read this agent&apos;s widget key: {key.error}.{' '}
                    <button onClick={() => void key.load()} className="underline underline-offset-2">
                        Try again
                    </button>
                </p>
            ) : (
                <Skeleton className="h-16 w-full" />
            )}

            <p className="text-[11px] text-muted leading-relaxed">
                Need one page to look different? Add <code className="font-mono">data-override-color1</code>,
                or another design field with the <code className="font-mono">data-override-</code> prefix,
                to that page&apos;s tag.
            </p>

            <div>
                <h3 className="text-[13px] font-semibold text-foreground flex items-center gap-1.5">
                    <History size={13} strokeWidth={1.8} /> Published versions
                </h3>
                {versions.length === 0 ? (
                    <p className="text-[11px] text-muted mt-1">
                        Nothing published yet. Customers see the widget defaults until you publish.
                    </p>
                ) : (
                    <ul className="mt-2">
                        {versions.map((entry, index) => (
                            <VersionRow key={`${entry.version}-${entry.published_at}`} entry={entry} isCurrent={index === 0}
                                onRollback={onRollback} />
                        ))}
                    </ul>
                )}
            </div>
        </div>
    );
}
