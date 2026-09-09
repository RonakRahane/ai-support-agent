'use client';

// Each step's status comes from the server, never from a page visit.

import { useCallback, useMemo } from 'react';
import { RefreshCw } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { toneFill } from '@repo/ui/tone';

import { useAgent } from '../../components/layout/AgentContext';
import { useAgentList, type AgentListStatus } from '../../features/agents/useAgentList';
import { useWidgetKey } from '../../features/integrations/useWidgetKey';
import type { WidgetKeyState } from '../../lib/api';
import { useOrigins } from '../agents/[agentId]/settings/deploy/useOrigins';
import {
    failed, loaded, nextAction, nextSentence, PENDING, progressLabel, summarise, type Read,
} from '../../features/onboarding/status';
import { resolveSteps, type InstallFacts, type OnboardingFacts } from '../../features/onboarding/steps';
import { useOnboarding } from '../../features/onboarding/useOnboarding';
import { AnswerStep } from './AnswerStep';
import { CreateAgentStep } from './CreateAgentStep';
import { DomainStep } from './DomainStep';
import { InstallStep } from './InstallStep';
import { KnowledgeStep } from './KnowledgeStep';
import { SHORT, StepCard, StepMark } from './StepCard';
import { PageHeader } from '../../components/layout/PageHeader';

// A cached list belongs to the browser, not the account, so it counts as unknown.
function agentRead(hydrated: boolean, fromServer: boolean, count: number): Read<{ count: number }> {
    if (!hydrated) return PENDING;
    if (!fromServer) {
        return failed('the agent list on this page came from your browser’s cache, not from the server.');
    }
    return loaded({ count });
}

// After a failed save the list may not match the server's, so it counts as unknown too.
function originsRead(status: string, error: string | null, origins: readonly string[]): Read<readonly string[]> {
    if (status === 'loading') return PENDING;
    return status === 'error' ? failed(error ?? 'the allowlist could not be read.') : loaded(origins);
}

function installRead(
    state: WidgetKeyState | null, error: string | null, refreshError: string | null,
): Read<InstallFacts> {
    if (refreshError) return failed(refreshError);
    if (error) return failed(error);
    return state ? loaded(state) : PENDING;
}

const Waiting = () => (
    <p className="text-[13px] text-muted">Create an agent first — this step needs one to attach to.</p>
);

function AgentsNotLoaded({ list }: { list: AgentListStatus }) {
    if (list.state === 'loading') return <p className="text-[13px] text-muted">Loading your agents…</p>;
    return (
        <p className="text-[13px] text-danger">
            Your agents could not be loaded{list.error ? `: ${list.error}` : '.'}{' '}
            <button type="button" onClick={list.retry} disabled={list.retrying} className="font-medium underline underline-offset-2 disabled:opacity-60">
                {list.retrying ? 'Trying…' : 'Try again'}
            </button>
        </p>
    );
}

function ProgressRail({ steps, progress, label, agentName }: {
    steps: ReturnType<typeof resolveSteps>; progress: ReturnType<typeof summarise>; label: string; agentName: string | null;
}) {
    const next = nextAction(steps);
    const percent = progress.checkable > 0 ? Math.round((progress.verified / progress.checkable) * 100) : 0;
    return (
        <aside className="lg:sticky lg:top-6 space-y-4">
            <Card className="space-y-4">
                <div>
                    <p className="text-[11px] font-medium uppercase tracking-wider text-muted">Progress</p>
                    <p className="mt-2 flex items-baseline gap-1.5">
                        <span className="text-[20px] sm:text-[28px] font-semibold tracking-tight text-foreground tabular-nums leading-none">{progress.verified}</span>
                        <span className="text-[14px] text-muted">of {progress.checkable} checkable steps</span>
                    </p>
                    {agentName && <p className="mt-1 text-[12px] text-muted">for {agentName}</p>}
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-hover" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
                    <div className={`h-full rounded-full ${toneFill.success} transition-[width] duration-500`} style={{ width: `${percent}%` }} />
                </div>
                <ol className="space-y-1 -mx-2">
                    {steps.map((step, index) => {
                        const isNext = next?.id === step.id;
                        return (
                            <li key={step.id}>
                                <a
                                    href={`#step-${step.id}`}
                                    className={`flex items-center gap-3 rounded-lg px-2 py-1.5 text-[13px] transition-colors hover:bg-surface-hover ${isNext ? 'bg-surface-hover text-foreground' : 'text-muted'}`}
                                    aria-current={isNext ? 'step' : undefined}
                                >
                                    <StepMark index={index + 1} status={step.status} size={22} />
                                    <span className="min-w-0 flex-1 truncate">{step.title}</span>
                                    <span className="shrink-0 text-[11px] text-muted" title={step.detail}>{SHORT[step.status]}</span>
                                </a>
                            </li>
                        );
                    })}
                </ol>
                <p className="text-[11px] leading-relaxed text-muted border-t border-ghost pt-3">{label}</p>
            </Card>
            <p className="px-1 text-[11px] leading-relaxed text-muted">
                The last step needs a visitor to message the widget on your own site — the
                dashboard preview does not count.
            </p>
        </aside>
    );
}

export default function OnboardingPage() {
    const { agents, activeAgentId, isHydrated, agentsFromServer, refreshAgents } = useAgent();
    const list = useAgentList();

    const agentId = useMemo(() => {
        const remembered = agents.find((agent) => agent.id === activeAgentId);
        return (remembered ?? agents[0])?.id ?? null;
    }, [agents, activeAgentId]);
    const agentName = agents.find((agent) => agent.id === agentId)?.name ?? null;

    const { knowledge, activity, reload, refreshing } = useOnboarding(agentId);
    const origins = useOrigins(agentId);
    const widgetKey = useWidgetKey(agentId);

    const facts: OnboardingFacts = useMemo(() => ({
        agents: agentRead(isHydrated, agentsFromServer, agents.length),
        knowledge,
        activity,
        origins: originsRead(origins.status, origins.error, origins.origins),
        install: installRead(widgetKey.state, widgetKey.error, widgetKey.refreshError),
    }), [isHydrated, agentsFromServer, agents.length, knowledge, activity, origins.status, origins.error,
        origins.origins, widgetKey.state, widgetKey.error, widgetKey.refreshError]);

    const steps = useMemo(() => resolveSteps(facts), [facts]);
    const progress = useMemo(() => summarise(steps), [steps]);

    const { refresh: refreshKey } = widgetKey;
    const recheck = useCallback(async () => {
        await refreshAgents();
        reload();
        void refreshKey();
    }, [refreshAgents, reload, refreshKey]);

    return (
        <div className="mx-auto w-full max-w-[1400px] space-y-4 sm:space-y-6 px-4 pb-12 pt-6 md:px-8">
            <PageHeader title="Get started" description={nextSentence(nextAction(steps))}>
                <Button variant="ghost" size="sm" onClick={() => void recheck()} loading={refreshing} icon={<RefreshCw size={12} />} className="border border-ghost">
                    Re-check
                </Button>
            </PageHeader>
            <div className="grid gap-4 sm:gap-6 lg:grid-cols-[280px_minmax(0,1fr)] lg:gap-8 items-start">
                <ProgressRail steps={steps} progress={progress} label={progressLabel(progress)} agentName={agentName} />
                <div className="min-w-0 space-y-4 max-w-[880px]">
            {steps.map((step, index) => (
                <StepCard key={step.id} index={index + 1} step={step}>
                    {list.state === 'loading' || list.state === 'failed' ? (
                        <AgentsNotLoaded list={list} />
                    ) : step.id === 'agent' ? (
                        <CreateAgentStep agentCount={agents.length} onCreated={recheck} />
                    ) : !agentId ? (
                        <Waiting />
                    ) : step.id === 'knowledge' ? (
                        <KnowledgeStep agentId={agentId} onIndexed={reload} />
                    ) : step.id === 'answer' ? (
                        <AnswerStep agentId={agentId} />
                    ) : step.id === 'domains' ? (
                        <DomainStep origins={origins} />
                    ) : (
                        <InstallStep
                            agentId={agentId}
                            keyState={widgetKey.state}
                            keyError={widgetKey.error}
                            registeredDomains={origins.loaded ? origins.origins.length : null}
                        />
                    )}
                </StepCard>
            ))}
                </div>
            </div>
        </div>
    );
}
