'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Plus, RefreshCw } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { useAgent, Agent } from '../../components/layout/AgentContext';
import { agentPath, type AgentSection } from '../../components/layout/agentRoute';
import { filterAgents } from '../../features/agents/list';
import { useAgentList, type AgentListStatus } from '../../features/agents/useAgentList';
import { AgentsList } from './AgentsList';
import { AgentsToolbar, type StatusTab, type ViewMode } from './AgentsToolbar';
import { CreateAgentModal } from './CreateAgentModal';
import { DeleteAgentDialog } from './DeleteAgentDialog';
import { PageHeader } from '../../components/layout/PageHeader';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

export default function AgentsPage() {
    const { agents, selectAgent, createAgent, deleteAgent, refreshAgents, syncAgents, isRefreshing } = useAgent();
    const list = useAgentList();
    const router = useRouter();

    const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
    const [pendingDelete, setPendingDelete] = useState<Agent | null>(null);
    const [searchQuery, setSearchQuery] = useState('');
    const [activeTab, setActiveTab] = useState<StatusTab>('all');
    const [viewMode, setViewMode] = useState<ViewMode>('grid');

    useLiveFigures(syncAgents);

    const handleCreate = async (fields: { name: string; description: string; model: string }) => {
        const created = await createAgent(fields);
        setIsCreateModalOpen(false);
        router.push(agentPath(created.id));
    };

    const handleOpenAgent = (agent: Agent, section: AgentSection = 'playground') => {
        selectAgent(agent.id);
        router.push(agentPath(agent.id, section));
    };

    const filteredAgents = filterAgents(agents, searchQuery);

    return (
        <div className="flex flex-col select-none">
            <div className="flex-1 w-full max-w-[1400px] mx-auto px-4 md:px-8 pb-12 pt-6 space-y-4 sm:space-y-6 animate-fade-in">
                <AgentsHeader
                    status={list}
                    isRefreshing={isRefreshing}
                    onRefresh={refreshAgents}
                    onCreate={() => setIsCreateModalOpen(true)}
                />

                <AgentsToolbar
                    total={list.total}
                    query={searchQuery}
                    onQuery={setSearchQuery}
                    tab={activeTab}
                    onTab={setActiveTab}
                    view={viewMode}
                    onView={setViewMode}
                />

                <AgentsList
                    status={list}
                    view={viewMode}
                    agents={filteredAgents}
                    total={agents.length}
                    query={searchQuery}
                    onClearQuery={() => setSearchQuery('')}
                    onCreate={() => setIsCreateModalOpen(true)}
                    onOpen={handleOpenAgent}
                    onDelete={(id) => setPendingDelete(agents.find((a) => a.id === id) ?? null)}
                />
            </div>

            <CreateAgentModal
                open={isCreateModalOpen}
                onClose={() => setIsCreateModalOpen(false)}
                onCreate={handleCreate}
            />
            <DeleteAgentDialog
                agent={pendingDelete}
                onClose={() => setPendingDelete(null)}
                onDelete={deleteAgent}
            />
        </div>
    );
}

// Re-read figures on arrival and on the shared poll: the shell's list can be stale.
function useLiveFigures(syncAgents: () => Promise<void>) {
    useEffect(() => { void syncAgents(); }, [syncAgents]);
    useLiveRefresh(() => { void syncAgents(); }, { poll: true });
}

function AgentsHeader({
    status,
    isRefreshing,
    onRefresh,
    onCreate,
}: {
    status: AgentListStatus;
    isRefreshing: boolean;
    onRefresh: () => void;
    onCreate: () => void;
}) {
    const failed = status.state === 'ready' && status.error && !isRefreshing;
    return (
        <PageHeader
            title="Agents"
            description={(
                <>
                    Each agent has its own knowledge, settings and chat widget.
                    {failed && <span className="ml-2 text-danger">Refresh failed: {status.error}</span>}
                </>
            )}
        >
            <div className="flex items-center gap-2">
                <Button onClick={onRefresh} loading={isRefreshing} icon={<RefreshCw size={14} className="text-muted" />}>
                    Refresh
                </Button>
                <Button variant="primary" onClick={onCreate} icon={<Plus size={14} />}>
                    New agent
                </Button>
            </div>
        </PageHeader>
    );
}
