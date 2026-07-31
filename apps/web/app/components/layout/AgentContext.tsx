'use client';

// Only a list fetched this session sets agentsFromServer; a cached copy never proves ownership.

import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { usePathname } from 'next/navigation';
import { useAuth } from '@clerk/nextjs';
import { errorMessage, type ApiAgent } from '../../lib/api';
import { claimCache } from '../../lib/api/cache';
import { agentIdFromPath } from './agentRoute';
import { mapApiAgentToAgent, type Agent } from './agentModel';
import { AgentContext, AgentDataContext, type AgentActions, type AgentContextType, type AgentData } from './agentContexts';
import { createAgentBody } from '../../features/agents/list';
import { agentListMoved } from '../../features/agents/listMoved';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

export type { Agent } from './agentModel';
export { useActiveAgentId, useAgent, useAgentList } from './agentContexts';

const STORAGE_KEYS = {
    AGENTS: 'sa_agents_list_v1',
    ACTIVE_AGENT_ID: 'sa_active_agent_id_v1',
};

export function AgentProvider({
    children,
    initialAgents,
}: {
    children: React.ReactNode;
    initialAgents?: ApiAgent[] | null;
}) {
    const { isSignedIn, userId } = useAuth();
    const api = useApi();
    const routeAgentId = agentIdFromPath(usePathname());

    const [agents, setAgents] = useState<Agent[]>(
        () => (initialAgents ?? []).map(mapApiAgentToAgent),
    );
    const [storedAgentId, setStoredAgentId] = useState<string | null>(null);
    const [agentsFromServer, setAgentsFromServer] = useState(Boolean(initialAgents));
    const [agentsError, setAgentsError] = useState<string | null>(null);
    const [isHydrated, setIsHydrated] = useState(false);
    const [lastRefreshedAt, setLastRefreshedAt] = useState<Date | null>(null);
    const [isRefreshing, setIsRefreshing] = useState(false);

    const adoptStoredAgent = useCallback((mapped: Agent[]) => {
        if (mapped.length === 0) return;
        try {
            const storedActiveId = localStorage.getItem(STORAGE_KEYS.ACTIVE_AGENT_ID);
            if (storedActiveId && mapped.some(a => a.id === storedActiveId)) {
                setStoredAgentId(storedActiveId);
            } else if (mapped[0]) {
                setStoredAgentId(mapped[0].id);
                localStorage.setItem(STORAGE_KEYS.ACTIVE_AGENT_ID, mapped[0].id);
            }
        } catch (e) {
            console.error('Failed to read the remembered agent:', e);
        }
    }, []);

    const loadAgents = useCallback(async (fresh: boolean, background = false) => {
        if (!background) setIsRefreshing(true);
        try {
            const apiAgents = await api.listAgents({ fresh });
            if (Array.isArray(apiAgents)) {
                const mapped = apiAgents.map(mapApiAgentToAgent);
                setAgents(mapped);
                setAgentsFromServer(true);
                setAgentsError(null);
                setLastRefreshedAt(new Date());
                try {
                    localStorage.setItem(STORAGE_KEYS.AGENTS, JSON.stringify(mapped));
                } catch (e) {
                    console.error('Failed to cache agents:', e);
                }
                adoptStoredAgent(mapped);
                setIsHydrated(true);
                return;
            }
            setAgentsError('The agent list came back in a form this page cannot read.');
        } catch (err) {
            if (background) return;
            console.warn('Backend listAgents pending/failed, using cached agents:', err);
            setAgentsError(errorMessage(err));
        } finally {
            if (!background) setIsRefreshing(false);
        }
        if (background) return;

        // Cache fallback: a stale agentsFromServer would let redirects reach an unconfirmed agent.
        try {
            const storedAgents = localStorage.getItem(STORAGE_KEYS.AGENTS);
            if (storedAgents) {
                const parsed = JSON.parse(storedAgents);
                if (Array.isArray(parsed)) {
                    const cleanAgents = parsed.filter((a: Agent) => a.id !== 'agent-1' && a.id !== 'agent-2');
                    setAgents(cleanAgents);
                    setAgentsFromServer(false);
                }
            }

            const storedActiveId = localStorage.getItem(STORAGE_KEYS.ACTIVE_AGENT_ID);
            if (storedActiveId && storedActiveId !== 'agent-1' && storedActiveId !== 'agent-2' && storedActiveId !== 'null') {
                setStoredAgentId(storedActiveId);
            }
        } catch (e) {
            console.error('Failed to load cached agents state:', e);
        } finally {
            setIsHydrated(true);
        }
    }, [api, adoptStoredAgent]);

    const refreshAgents = useCallback(() => loadAgents(true), [loadAgents]);
    const syncAgents = useCallback(() => loadAgents(true, true), [loadAgents]);

    // Also on return, so changes made in another tab show up.
    useLiveRefresh(() => { void syncAgents(); }, { watch: agentListMoved, onReturn: true });

    const seeded = useRef<Agent[] | null>(
        initialAgents ? initialAgents.map(mapApiAgentToAgent) : null,
    );
    useEffect(() => {
        const fromServer = seeded.current;
        if (fromServer) {
            seeded.current = null;
            adoptStoredAgent(fromServer);
            setIsHydrated(true);
            return;
        }
        void loadAgents(false);
    }, [loadAgents, isSignedIn, adoptStoredAgent]);

    // Claim the read cache per user so another account on this browser never sees this one's data.
    useEffect(() => {
        if (userId === undefined) return;
        claimCache(userId);
    }, [userId]);

    const selectAgent = useCallback((id: string | null) => {
        setStoredAgentId(id);
        try {
            if (id === null) {
                localStorage.setItem(STORAGE_KEYS.ACTIVE_AGENT_ID, 'null');
            } else {
                localStorage.setItem(STORAGE_KEYS.ACTIVE_AGENT_ID, id);
            }
        } catch (e) {
            console.error('Failed to save active agent ID:', e);
        }
    }, []);

    useEffect(() => {
        if (routeAgentId && routeAgentId !== storedAgentId) selectAgent(routeAgentId);
    }, [routeAgentId, storedAgentId, selectAgent]);

    const clearActiveAgent = useCallback(() => {
        selectAgent(null);
    }, [selectAgent]);

    const createAgent = useCallback(async (data: { name: string; description?: string; model?: string }): Promise<Agent> => {
        const created = await api.createAgent(createAgentBody(data));
        const newAgent = mapApiAgentToAgent(created);
        setAgents(prev => {
            const next = [newAgent, ...prev];
            try {
                localStorage.setItem(STORAGE_KEYS.AGENTS, JSON.stringify(next));
            } catch { /* storage may be unavailable; the cache is best-effort */}
            return next;
        });
        selectAgent(newAgent.id);
        return newAgent;
    }, [api, selectAgent]);

    const updateAgent = useCallback((id: string, updates: Partial<Agent>) => {
        setAgents(prev => {
            const next = prev.map(a => a.id === id ? { ...a, ...updates } : a);
            try {
                localStorage.setItem(STORAGE_KEYS.AGENTS, JSON.stringify(next));
            } catch (e) {
                console.error(e);
            }
            return next;
        });

        // undefined, not null: the API reads null as "clear this field".
        api.updateAgent(id, {
            name: updates.name,
            description: updates.description ?? undefined,
            model: updates.model ?? undefined,
        }).catch(err => console.warn('Backend updateAgent failed:', err));
    }, [api]);

    const deleteAgent = useCallback(async (id: string) => {
        await api.deleteAgent(id);

        setAgents(prev => {
            const next = prev.filter(a => a.id !== id);
            try {
                localStorage.setItem(STORAGE_KEYS.AGENTS, JSON.stringify(next));
            } catch (e) {
                console.error(e);
            }
            return next;
        });

        setStoredAgentId(prevId => {
            if (prevId === id) {
                const remaining = agents.filter(a => a.id !== id);
                const fallbackId = remaining.length > 0 && remaining[0] ? remaining[0].id : null;
                try {
                    localStorage.setItem(STORAGE_KEYS.ACTIVE_AGENT_ID, fallbackId || 'null');
                } catch { /* storage may be unavailable; the remembered agent is best-effort */}
                return fallbackId;
            }
            return prevId;
        });
    }, [api, agents]);

    const activeAgentId = routeAgentId ?? storedAgentId;
    const activeAgent = agents.find(a => a.id === activeAgentId) || null;

    const data = useMemo<AgentData>(() => ({
        agents,
        activeAgent,
        activeAgentId,
        lastUsedAgentId: storedAgentId,
        agentsFromServer,
        agentsError,
        lastRefreshedAt,
        isRefreshing,
        isHydrated,
    }), [
        agents, activeAgent, activeAgentId, storedAgentId,
        agentsFromServer, agentsError, lastRefreshedAt, isRefreshing, isHydrated,
    ]);

    const actions = useMemo<AgentActions>(() => ({
        selectAgent,
        createAgent,
        updateAgent,
        deleteAgent,
        clearActiveAgent,
        refreshAgents,
        syncAgents,
    }), [selectAgent, createAgent, updateAgent, deleteAgent, clearActiveAgent, refreshAgents, syncAgents]);

    const everything = useMemo<AgentContextType>(() => ({ ...data, ...actions }), [data, actions]);

    return (
        <AgentContext.Provider value={everything}>
            <AgentDataContext.Provider value={data}>
                {children}
            </AgentDataContext.Provider>
        </AgentContext.Provider>
    );
}
