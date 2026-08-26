'use client';

import Link from 'next/link';
import { Badge } from '@repo/ui/badge';
import { Panel } from '@repo/ui/card';
import { Skeleton } from '@repo/ui/skeleton';
import type { WidgetConfigState, WidgetKeyState } from '../../../../../lib/api';
import { localStamp } from '../../../../../lib/time';

const when = (iso: string | null) => (iso ? localStamp(iso, 'unknown') : 'never');

function InstallStatus({ keyState, keyFailed }: { keyState: WidgetKeyState | null; keyFailed: boolean }) {
    if (!keyState && keyFailed) {
        return (
            <Panel
                title="Install status"
                hint="Whether the widget has connected from one of your registered domains."
                action={<Badge tone="neutral">Unknown</Badge>}
            >
                <p className="text-[12px] text-muted">Not checked — the widget key could not be read. Retry it under Widget key.</p>
            </Panel>
        );
    }
    if (!keyState) {
        return (
            <Panel
                title="Install status"
                hint="Whether the widget has connected from one of your registered domains."
                action={<Badge tone="neutral">Checking…</Badge>}
            >
                <Skeleton className="h-10 w-full" />
            </Panel>
        );
    }

    const connected = keyState.widget_first_seen_at !== null;
    return (
        <Panel
            title="Install status"
            hint="Whether the widget has connected from one of your registered domains."
            action={
                connected
                    ? <Badge tone="success">Connected</Badge>
                    : <Badge tone="neutral">Never connected</Badge>
            }
        >
            {connected ? (
                <div className="space-y-1 text-[11px] leading-relaxed text-muted">
                    <p>
                        First connected{' '}
                        <span className="text-foreground">{when(keyState.widget_first_seen_at)}</span>.
                    </p>
                    <p>
                        Last seen{' '}
                        <span className="text-foreground">{when(keyState.widget_last_seen_at)}</span>
                        {keyState.widget_last_origin ? (
                            <>
                                {' '}from{' '}
                                <code className="font-mono text-foreground">{keyState.widget_last_origin}</code>
                            </>
                        ) : null}
                        .
                    </p>
                </div>
            ) : (
                <p className="text-[11px] leading-relaxed text-muted">
                    Paste the snippet and open your page, and this changes to Connected. If it does
                    not, the browser console gives the reason in a line starting{' '}
                    <code className="font-mono text-foreground">[support-widget] not started</code>.
                </p>
            )}
        </Panel>
    );
}

function LiveDesign({ design }: { design: WidgetConfigState['published'] }) {
    const rows: [string, string][] = [
        ['Launcher', design.layout === 'search-bar' ? 'Search bar' : 'Bubble'],
        ['Style', design.style],
        ['Appearance', design.theme],
        ['Position', design.position === 'bottom-left' ? 'Bottom left' : 'Bottom right'],
    ];
    return (
        <div className="mb-3 flex flex-wrap gap-x-6 gap-y-1.5 rounded-xl border border-ghost bg-surface-hover/40 px-3.5 py-2.5">
            {rows.map(([label, value]) => (
                <span key={label} className="text-[11px] text-muted">
                    {label}{' '}
                    <span className="font-medium capitalize text-foreground">{value}</span>
                </span>
            ))}
            <span
                className="inline-block h-4 w-4 shrink-0 rounded-full border border-ghost"
                style={{ background: `linear-gradient(135deg, ${design.color1}, ${design.color2})` }}
                title={`${design.color1} → ${design.color2}`}
                aria-label={`Launcher colours ${design.color1} to ${design.color2}`}
            />
        </div>
    );
}

function Versions({ state, agentId }: { state: WidgetConfigState; agentId: string }) {
    return (
        <Panel
            title="Published design"
            hint="What installed pages are serving right now."
            action={
                state.is_live
                    ? <Badge tone="success">v{state.published_version}</Badge>
                    : <Badge tone="warning">{state.published_version > 0 ? 'Unpublished' : 'Never published'}</Badge>
            }
        >
            {!state.is_live ? (
                <p className="text-[11px] leading-relaxed text-muted">
                    {state.published_version > 0
                        ? 'The design was unpublished, so installed pages render the widget defaults.'
                        : 'Nothing has been published, so installed pages render the widget defaults.'}{' '}
                    Design it in the{' '}
                    <Link
                        href={`/agents/${encodeURIComponent(agentId)}/playground`}
                        className="text-foreground underline underline-offset-2"
                    >
                        playground
                    </Link>{' '}
                    and press Publish — rolling back is done from there too.
                </p>
            ) : (
                <>
                    <LiveDesign design={state.published} />
                    <p className="text-[11px] text-muted">
                        Last published {when(state.published_at)}.
                    </p>
                    <ul className="mt-2">
                        {state.versions.slice(0, 5).map((entry, index) => (
                            <li
                                key={`${entry.version}-${entry.published_at}`}
                                className="flex items-center justify-between gap-3 border-b border-ghost py-1.5 text-[11px] text-muted last:border-0"
                            >
                                <span>
                                    <span className="font-medium text-foreground">v{entry.version}</span>
                                    {' · '}{when(entry.published_at)}
                                </span>
                                {index === 0 ? <Badge tone="success">Live</Badge> : null}
                            </li>
                        ))}
                    </ul>
                    <p className="mt-2 text-[11px] leading-relaxed text-muted">
                        Published changes reach your site within a minute, with no change to the snippet.
                    </p>
                </>
            )}
        </Panel>
    );
}

export default function PublishState({ state, agentId, loading, failed, keyState, keyFailed }: {
    state: WidgetConfigState | null; agentId: string; loading: boolean;
    failed: boolean;
    keyState: WidgetKeyState | null;
    keyFailed: boolean;
}) {
    return (
        <div className="space-y-5">
            {state
                ? <Versions state={state} agentId={agentId} />
                : failed && !loading
                ? <p className="rounded-xl border border-ghost px-4 py-6 text-[12px] text-muted">The published design could not be read — see the message above.</p>
                : <Skeleton className="h-40 w-full" />}
            <InstallStatus keyState={keyState} keyFailed={keyFailed} />
        </div>
    );
}
