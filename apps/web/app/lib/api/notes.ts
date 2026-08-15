// A save names the version it started from, and the server answers 409 if someone saved in between.

import { request, type TokenGetter } from './http';

export interface AgentNotes {
    content_md: string;
    version: number;
    updated_by: string | null;
    updated_by_you: boolean;
    updated_by_email: string | null;
    updated_at: string | null;
    chars: number;
    max_chars: number | null;
    sections: number;
    indexed: boolean;
}

export interface MovedToNotes extends AgentNotes {
    moved: { id: string; title: string };
}

// Matches the server's NOTES_MAX_CHARS: past it the server answers 413 on any plan.
export const NOTES_HARD_LIMIT = 200_000;

export const REMEMBER_MAX_CHARS = 1000;

function notesPath(agentId: string): string {
    return `/api/v1/agents/${encodeURIComponent(agentId)}/notes`;
}

export function createNotesApi(getToken: TokenGetter) {
    return {
        getAgentNotes: (agentId: string, options: { fresh?: boolean } = {}) =>
            request<AgentNotes>(getToken, notesPath(agentId), { fresh: options.fresh }),

        saveAgentNotes: (agentId: string, contentMd: string, version: number) =>
            request<AgentNotes>(getToken, notesPath(agentId), {
                method: 'PUT',
                body: { content_md: contentMd, version },
            }),

        rememberAgentNote: (agentId: string, text: string) =>
            request<AgentNotes>(getToken, `${notesPath(agentId)}/remember`, {
                method: 'POST',
                body: { text },
            }),

        moveMemoryToNotes: (agentId: string, memoryId: string) =>
            request<MovedToNotes>(
                getToken,
                `/api/v1/agents/${encodeURIComponent(agentId)}/memories/${encodeURIComponent(memoryId)}/move-to-notes`,
                { method: 'POST' },
            ),
    };
}
