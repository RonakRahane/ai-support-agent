'use client';

import { Card } from '@repo/ui/card';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import type { WidgetDesign } from '@repo/widget-core/config';
import { useAgent } from '../../../../components/layout/AgentContext';
import { agentPath } from '../../../../components/layout/agentRoute';
import { API_URL } from '../../../../lib/api';
import DesignControls from './DesignControls';
import EmbedPanel from './EmbedPanel';
import WidgetPreview from './WidgetPreview';
import { designStatusLine } from './designRules';
import { useWidgetConfig, type SaveStatus } from './useWidgetConfig';
import { PageHeader } from '../../../../components/layout/PageHeader';

type Tab = 'preview' | 'embed';
type Source = 'draft' | 'published';

function TabButton({ active, onClick, children }: {
    active: boolean; onClick: () => void; children: React.ReactNode;
}) {
    return (
        <button onClick={onClick}
            className={`px-3 py-1.5 rounded-lg text-[11px] font-medium border transition-colors ${active
                ? 'bg-surface-hover text-foreground border-subtle'
                : 'bg-surface text-muted border-ghost hover:text-foreground'}`}>
            {children}
        </button>
    );
}

function PublishBar({ loaded, status, error, isDirty, isLive, onPublish, onRevert, onUnpublish }: {
    loaded: boolean;
    status: SaveStatus; error: string | null; isDirty: boolean;
    isLive: boolean;
    onPublish: () => void; onRevert: () => void; onUnpublish: () => void;
}) {
    const [confirming, setConfirming] = useState(false);

    return (
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 border border-ghost rounded-xl bg-card mb-4 shrink-0">
            <span className={`text-[11px] ${status === 'error' ? 'text-danger' : 'text-muted'}`}>
                {confirming
                    ? 'Installed pages will render the plain default widget. Your draft and every published version are kept.'
                    : designStatusLine(loaded, status, error, isDirty)}
            </span>
            <div className="flex items-center gap-2">
                {confirming ? (
                    <>
                        <button onClick={() => setConfirming(false)}
                            className="text-[11px] text-muted hover:text-foreground">
                            Keep it live
                        </button>
                        <button
                            onClick={() => { setConfirming(false); onUnpublish(); }}
                            className="rounded-lg border border-danger/30 px-3 py-1.5 text-[11px] font-semibold text-danger hover:bg-danger/10"
                        >
                            Take it down
                        </button>
                    </>
                ) : (
                    <>
                        {isLive && (
                            <button onClick={() => setConfirming(true)}
                                className="text-[11px] text-muted hover:text-danger">
                                Unpublish
                            </button>
                        )}
                        <button onClick={onRevert} disabled={!loaded || !isDirty}
                            className="text-[11px] text-muted hover:text-foreground disabled:opacity-40 disabled:hover:text-muted">
                            Discard draft
                        </button>
                        <button onClick={onPublish} disabled={!loaded || !isDirty || status === 'saving'}
                            className="px-3 py-1.5 rounded-lg text-[11px] font-semibold bg-button text-button-text disabled:opacity-40">
                            Publish to live sites
                        </button>
                    </>
                )}
            </div>
        </div>
    );
}

function PreviewPane({ design, source, onSource, agentId, agentName, ready }: {
    design: WidgetDesign; source: Source; onSource: (s: Source) => void;
    agentId: string; agentName: string; ready: boolean;
}) {
    return (
        <div className="flex flex-col">
            <div className="flex items-center gap-1.5 px-3 py-2 border-b border-ghost shrink-0">
                <TabButton active={source === 'draft'} onClick={() => onSource('draft')}>Draft</TabButton>
                <TabButton active={source === 'published'} onClick={() => onSource('published')}>Published</TabButton>
                <span className="text-[11px] text-muted ml-2">
                    {source === 'draft'
                        ? 'What you are editing. Nobody else sees this yet.'
                        : 'What customers on the merchant’s site see right now.'}
                    {' '}
                    <span className="text-foreground/70">
                        It is the real widget — open it and ask a question.
                    </span>
                </span>
            </div>
            <p className="px-3 py-2 border-b border-ghost text-[11px] leading-relaxed text-muted">
                Questions asked here count as customer traffic: each answer uses the credits of this agent&apos;s
                model, and the conversation shows in the Dashboard and Chat logs. Answers in the{' '}
                <Link href={agentPath(agentId, 'testing')} className="text-foreground underline underline-offset-2">Testing tab</Link>
                {' '}use credits too, but stay out of the Dashboard and Chat logs.
            </p>
            {/* Wait for the saved design: mounting defaults and then remounting aborts the first widget.js load. */}
            {ready
                ? <WidgetPreview design={design} agentId={agentId} agentName={agentName} apiBase={API_URL} />
                : <div className="flex-1 min-h-[360px] flex items-center justify-center text-[12px] text-muted">Loading the saved design…</div>}
        </div>
    );
}

function Studio({ agentId, agentName }: { agentId: string; agentName: string }) {
    const config = useWidgetConfig(agentId);
    const [tab, setTab] = useState<Tab>('preview');
    const [source, setSource] = useState<Source>('draft');
    const [hostUrl, setHostUrl] = useState('');
    useEffect(() => setHostUrl(window.location.origin), []);

    return (
        <div className="flex flex-col">
            <PublishBar
                loaded={config.loaded}
                status={config.status} error={config.error} isDirty={config.isDirty}
                isLive={config.isLive}
                onPublish={() => void config.publish()} onRevert={config.revert}
                onUnpublish={() => void config.unpublish()} />

            <div className="grid grid-cols-12 gap-5 lg:items-start">
                <Card padding="none" className="col-span-12 lg:col-span-4">
                    <DesignControls design={config.draft} set={config.setField} />
                </Card>

                <Card padding="none" className="col-span-12 flex flex-col overflow-hidden lg:col-span-8 lg:sticky lg:top-4">
                    <div className="flex items-center gap-1.5 px-3 py-2 border-b border-ghost shrink-0">
                        <TabButton active={tab === 'preview'} onClick={() => setTab('preview')}>Live preview</TabButton>
                        <TabButton active={tab === 'embed'} onClick={() => setTab('embed')}>Install</TabButton>
                    </div>

                    {tab === 'preview' ? (
                        <PreviewPane agentId={agentId} agentName={agentName} source={source} onSource={setSource}
                            design={source === 'draft' ? config.draft : config.published}
                            ready={config.status !== 'loading'} />
                    ) : (
                        <div className="overflow-y-auto min-h-0">
                            <EmbedPanel agentId={agentId} hostUrl={hostUrl} apiBase={API_URL}
                                versions={config.versions} onRollback={(v) => void config.rollback(v)} />
                        </div>
                    )}
                </Card>
            </div>
        </div>
    );
}

function NoAgent() {
    return (
        <div className="flex-1 flex items-center justify-center">
            <p className="text-[13px] text-muted max-w-sm text-center leading-relaxed">
                Select an agent to design its widget.
            </p>
        </div>
    );
}

export default function PlaygroundPage() {
    const { activeAgentId, activeAgent } = useAgent();

    return (
        <>
            <div className="flex flex-col px-4 md:px-8 pb-12 pt-4 max-w-[1400px] mx-auto w-full">
                <div className="mb-4 shrink-0">
                    <PageHeader
                        title="Playground"
                        description="Design the widget, publish when it is ready. Installed sites pick the change up on their next load."
                        divider={false}
                    />
                </div>

                {activeAgentId
                    ? <Studio key={activeAgentId} agentId={activeAgentId}
                        agentName={activeAgent?.name || 'AI Support'} />
                    : <NoAgent />}
            </div>
        </>
    );
}
