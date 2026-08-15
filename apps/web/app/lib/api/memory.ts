import { LONG_REQUEST_MS, request, requestText, type TokenGetter } from './http';

export type MemorySection = 'vocabulary' | 'playbook' | 'correction' | 'preference' | 'escalation_cue';
export type MemoryStatus = 'proposed' | 'active' | 'archived';

export type MemoryProvenance =
    | { kind: 'manual'; author: string; thread_id: null; run_id: null }
    | { kind: 'conversation'; author: null; thread_id: string | null; run_id: string | null };

export interface AgentMemoryEntry {
    id: string;
    agent_id: string;
    section: MemorySection;
    title: string;
    summary: string;
    status: MemoryStatus;
    confidence: number;
    source_thread_id: string | null;
    source_run_id: string | null;
    provenance: MemoryProvenance;
    token_estimate: number;
    included_count: number;
    last_included_at: string | null;
    used_count: number;
    last_used_at: string | null;
    created_at: string | null;
    updated_at: string | null;
    activated_at: string | null;
    activated_by: string | null;
}

export interface AgentMemoryRecord extends AgentMemoryEntry {
    details_md: string;
}

export interface AgentMemoryVersion {
    version: number;
    details_md: string;
    changed_by: string;
    change_reason: string | null;
    created_at: string | null;
}

export interface AgentMemoryDetail extends AgentMemoryRecord {
    versions: AgentMemoryVersion[];
}

export interface AgentMemoryList {
    memories: AgentMemoryEntry[];
    budget: { used_tokens: number; max_tokens: number };
}

// Always show this: hiding it would make a refused privilege escalation invisible.
export interface AgentMemoryImportReport {
    created: { id: string; title: string; status: MemoryStatus; provenance: MemoryProvenance; notes: string[] }[];
    updated: { id: string; title: string; status: MemoryStatus; notes: string[] }[];
    unchanged: { id: string; title: string }[];
    rejected: { title: string | null; reason: string }[];
    status_downgrades: number;
}

export interface AgentMemoryDeleted {
    deleted: boolean;
    id: string;
    title: string;
    section: MemorySection;
    versions_destroyed: boolean;
}

// Must match the server's caps, or the error moves from the form to a 422.
export const MEMORY_LIMITS = {
    title: 200,
    summary: 2000,
    details: 20000,
    importChars: 400_000,
    importEntries: 200,
} as const;

export function createMemoryApi(getToken: TokenGetter) {
    return {
        listAgentMemories: (
            agentId: string, params: { status?: string; section?: string } = {}, options: { fresh?: boolean } = {},
        ) => {
            const query = new URLSearchParams();
            if (params.status) query.set('status', params.status);
            if (params.section) query.set('section', params.section);
            const suffix = query.toString() ? `?${query.toString()}` : '';
            return request<AgentMemoryList>(
                getToken, `/api/v1/agents/${encodeURIComponent(agentId)}/memories${suffix}`, options,
            );
        },

        activateAgentMemory: (agentId: string, memoryId: string) =>
            request<AgentMemoryEntry>(
                getToken,
                `/api/v1/agents/${encodeURIComponent(agentId)}/memories/${encodeURIComponent(memoryId)}/activate`,
                { method: 'POST' },
            ),

        archiveAgentMemory: (agentId: string, memoryId: string, reason = '') =>
            request<AgentMemoryEntry>(
                getToken,
                `/api/v1/agents/${encodeURIComponent(agentId)}/memories/${encodeURIComponent(memoryId)}/archive`,
                { method: 'POST', body: { reason } },
            ),

        updateAgentMemory: (agentId: string, memoryId: string, detailsMd: string, reason = '') =>
            request<AgentMemoryRecord>(
                getToken,
                `/api/v1/agents/${encodeURIComponent(agentId)}/memories/${encodeURIComponent(memoryId)}`,
                { method: 'PATCH', body: { details_md: detailsMd, reason } },
            ),

        getAgentMemory: (agentId: string, memoryId: string) =>
            request<AgentMemoryDetail>(
                getToken,
                `/api/v1/agents/${encodeURIComponent(agentId)}/memories/${encodeURIComponent(memoryId)}`,
            ),

        createAgentMemory: (
            agentId: string,
            entry: { section: MemorySection; title: string; summary: string; details_md?: string },
        ) =>
            request<AgentMemoryRecord>(getToken, `/api/v1/agents/${encodeURIComponent(agentId)}/memories`, {
                method: 'POST',
                body: { details_md: '', ...entry },
            }),

        deleteAgentMemory: (agentId: string, memoryId: string) =>
            request<AgentMemoryDeleted>(
                getToken,
                `/api/v1/agents/${encodeURIComponent(agentId)}/memories/${encodeURIComponent(memoryId)}`,
                { method: 'DELETE' },
            ),
    };
}

export function createMemoryBundleApi(getToken: TokenGetter) {
    return {
        exportAgentMemory: (agentId: string, status?: MemoryStatus) =>
            requestText(
                getToken,
                `/api/v1/agents/${encodeURIComponent(agentId)}/memories/export${status ? `?status=${status}` : ''}`,
            ),

        importAgentMemory: (agentId: string, bundleMd: string) =>
            request<AgentMemoryImportReport>(
                getToken, `/api/v1/agents/${encodeURIComponent(agentId)}/memories/import`,
                { method: 'POST', body: { bundle_md: bundleMd }, timeoutMs: LONG_REQUEST_MS },
            ),
    };
}
