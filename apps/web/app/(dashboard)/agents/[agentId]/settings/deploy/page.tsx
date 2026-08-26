'use client';

import { useEffect, useRef, useState } from 'react';
import { Card } from '@repo/ui/card';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Skeleton } from '@repo/ui/skeleton';
import { useAgent } from '../../../../../components/layout/AgentContext';
import { API_URL, errorMessage, type WidgetConfigState } from '../../../../../lib/api';
import InstallSnippets from './InstallSnippets';
import { WidgetKey } from './WidgetKey';
import { SitePreview } from './SitePreview';
import { useWidgetKey } from '../../../../../features/integrations/useWidgetKey';
import { snippetCredential } from '../../../../../features/integrations/widgetKey';
import OriginAllowlist from './OriginAllowlist';
import PublishState from './PublishState';
import { useApi } from '../../../../../lib/useApi';
import { useLiveRefresh } from '../../../../../lib/useLiveRefresh';

function Shell({ children }: { children: React.ReactNode }) {
    return (
        <div className="mx-auto w-full max-w-[900px] space-y-4 sm:space-y-6 px-4 pb-12 pt-6 md:px-8">
            {children}
        </div>
    );
}

function AgentHeader({ agentId, name }: { agentId: string; name: string }) {
    return (
        <Card className="space-y-1">
            <h2 className="text-[14px] font-medium tracking-tight text-foreground">{name}</h2>
            <p className="font-mono text-[11px] text-muted">{agentId}</p>
            <p className="max-w-2xl pt-1 text-[11px] leading-relaxed text-muted">
                The agent id is public. Only the domains you register below can use it.
            </p>
        </Card>
    );
}

function useWidgetState(agentId: string | null) {
    const api = useApi();
    const [state, setState] = useState<WidgetConfigState | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [attempt, setAttempt] = useState(0);

    useEffect(() => {
        if (!agentId) return;
        let cancelled = false;
        setState(null);
        setError(null);
        api.getWidgetConfig(agentId)
            .then((next) => { if (!cancelled) setState(next); })
            .catch((err) => { if (!cancelled) setError(errorMessage(err)); });
        return () => { cancelled = true; };
    }, [api, agentId, attempt]);

    const shownFor = useRef(agentId);
    shownFor.current = agentId;
    useLiveRefresh(() => {
        const id = shownFor.current;
        if (!id) return;
        api.getWidgetConfig(id, { fresh: true })
            .then((next) => { if (shownFor.current === id) setState(next); })
            .catch(() => { /* A failed re-read keeps what is drawn; the next return tries again. */});
    }, { onReturn: true });

    return { state, error, retry: () => setAttempt((n) => n + 1) };
}

function Deploy({ agentId, name }: { agentId: string; name: string }) {
    const { state, error, retry } = useWidgetState(agentId);
    // Owned here, not in the panel: the snippet is built from this key, so a rotation must update both.
    const key = useWidgetKey(agentId);
    const credential = snippetCredential(key.state, agentId);

    const [hostUrl, setHostUrl] = useState<string | null>(null);
    useEffect(() => setHostUrl(window.location.origin), []);

    if (!hostUrl) return <Skeleton className="h-64 w-full" />;

    return (
        <>
            <AgentHeader agentId={agentId} name={name} />
            {error ? <ErrorState title="Could not read this agent&apos;s widget config" message={error} onRetry={retry} /> : null}

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="space-y-5 lg:col-span-7">
                    <OriginAllowlist agentId={agentId} hostUrl={hostUrl} />
                    <WidgetKey
                        state={key.state}
                        error={key.error}
                        busy={key.busy}
                        onReload={key.load}
                        onRotate={key.rotate}
                    />
                    {credential ? (
                        <InstallSnippets hostUrl={hostUrl} apiBase={API_URL} agentId={credential} />
                    ) : key.error ? null : (
                        <Skeleton className="h-40 w-full" />
                    )}
                </div>
                <div className="space-y-5 lg:col-span-5">
                    <PublishState
                        state={state} agentId={agentId} loading={!state && !error} failed={Boolean(error)}
                        keyState={key.state} keyFailed={Boolean(key.error)}
                    />
                    <SitePreview
                        agentId={agentId}
                        agentName={name}
                        design={state?.published ?? null}
                        apiBase={API_URL}
                    />
                </div>
            </div>
        </>
    );
}

export default function DeployPage() {
    const { activeAgentId, activeAgent, isHydrated } = useAgent();

    if (!isHydrated) {
        return <Shell><Skeleton className="h-64 w-full" /></Shell>;
    }

    if (!activeAgentId) {
        return (
            <Shell>
                <EmptyState
                    title="No agent selected"
                    description="Pick an agent from the switcher above to see its install snippet and domains."
                />
            </Shell>
        );
    }

    return (
        <Shell>
            <Deploy agentId={activeAgentId} name={activeAgent?.name || 'Your agent'} />
        </Shell>
    );
}
