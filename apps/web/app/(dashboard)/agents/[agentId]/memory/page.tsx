'use client';

// Both tabs stay mounted, so switching never loses a draft.

import { Suspense, useCallback, useState } from 'react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { Bot } from '../../../../components/glyphs';
import { Card } from '@repo/ui/card';
import { Select } from '@repo/ui/field';
import { Loading } from '@repo/ui/spinner';
import { useActiveAgentId, useAgentList } from '../../../../components/layout/AgentContext';
import { PageHeader } from '../../../../components/layout/PageHeader';
import { SectionTabs } from '../../../../components/layout/SectionTabs';
import { MEMORY_TABS, memoryTabFromParam, memoryTabHref, type MemoryTabId } from '../../../../features/memory/notes';
import { useApi } from '../../../../lib/useApi';
import { MemoryBoard } from './MemoryBoard';
import { NotesPanel } from './NotesPanel';

export default function MemoryPage() {
    return (
        <Suspense fallback={<Loading pad="py-20" />}>
            <MemoryTabs />
        </Suspense>
    );
}

function MemoryTabs() {
    const activeAgentId = useActiveAgentId();
    const { agents, isHydrated } = useAgentList();
    const api = useApi();
    const router = useRouter();
    const pathname = usePathname() ?? '';
    const tab = memoryTabFromParam(useSearchParams()?.get('tab'));
    const [notesChanged, setNotesChanged] = useState(0);

    const agentId = activeAgentId ?? agents[0]?.id ?? null;
    const hrefFor = (id: MemoryTabId) => `${pathname}?tab=${id}`;
    // Next keeps useSearchParams in step with replaceState, so a shallow URL update is enough.
    const openTab = useCallback((id: MemoryTabId) => { window.history.replaceState(null, '', `${pathname}?tab=${id}`); }, [pathname]);
    const choose = (id: string) => { router.push(memoryTabHref(id, tab)); };

    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
            <div className="pt-2">
                <PageHeader
                    title="Memory"
                    description="Facts your agent can cite, and rules it follows on every answer."
                    divider={false}
                />
            </div>
            {!isHydrated && <Loading />}
            {isHydrated && agentId && (
                <>
                    <AgentPicker agents={agents} agentId={agentId} onChange={choose} />
                    <SectionTabs
                        shallow
                        label="Memory"
                        tabs={MEMORY_TABS.map((entry) => ({ href: hrefFor(entry.id), label: entry.label, active: tab === entry.id }))}
                    />
                    <TabIntro tab={tab} />
                    <div hidden={tab !== 'notes'}>
                        <NotesPanel key={agentId} api={api} agentId={agentId} refreshSignal={notesChanged} />
                    </div>
                    <div hidden={tab !== 'guidance'}>
                        <MemoryBoard
                            key={agentId} api={api} agentId={agentId}
                            agentName={agents.find((a) => a.id === agentId)?.name ?? 'agent'}
                            onNotesChanged={() => setNotesChanged((n) => n + 1)}
                            onOpenNotes={() => openTab('notes')}
                        />
                    </div>
                </>
            )}
            {isHydrated && !agentId && (
                <Card className="text-[13px] text-muted">
                    No agents yet. Create an agent first; its notes and guidance live here.
                </Card>
            )}
        </div>
    );
}

function TabIntro({ tab }: { tab: MemoryTabId }) {
    const entry = MEMORY_TABS.find((t) => t.id === tab) ?? MEMORY_TABS[0]!;
    return (
        <div className="max-w-3xl">
            <h2 className="text-[14px] font-medium text-foreground">{entry.title}</h2>
            <p className="text-[13px] text-muted mt-1">{entry.blurb}</p>
        </div>
    );
}

function AgentPicker({ agents, agentId, onChange }: { agents: readonly { id: string; name: string }[]; agentId: string; onChange: (id: string) => void }) {
    return (
        <Card padding="none" className="p-3 sm:p-4 flex flex-wrap items-center gap-2 sm:gap-3">
            <Bot size={15} className="text-muted" />
            <label htmlFor="memory-agent" className="text-[13px] font-medium text-foreground">Agent</label>
            <Select
                id="memory-agent"
                value={agentId}
                onChange={(e) => onChange(e.target.value)}
                options={agents.map((a) => ({ value: a.id, label: a.name }))}
                selectClassName="min-w-0 max-w-[200px]"
            />
            <p className="text-xs text-muted hidden sm:block">Each agent has its own notes and guidance — what Returns knows, Pre-Sales does not.</p>
        </Card>
    );
}
