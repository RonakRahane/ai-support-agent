import type { AgentNotes } from '../../lib/api';
import { REMEMBER_MAX_CHARS } from '../../lib/api/notes';
import { timeAgo } from '../../lib/time';
import { agentPath } from '../../components/layout/agentRoute';

export type MemoryTabId = 'notes' | 'guidance';

export interface MemoryTab {
    id: MemoryTabId;
    label: string;
    title: string;
    blurb: string;
}

export const MEMORY_TABS: readonly MemoryTab[] = [
    {
        id: 'notes',
        label: 'Notes',
        title: 'Facts your agent can look up and cite',
        blurb: 'Give each topic its own ## heading: the agent reads a section only when a question needs it, and cites it as Notes · heading.',
    },
    {
        id: 'guidance',
        label: 'Guidance',
        title: 'Rules for how your agent answers — always on',
        blurb: 'Every active rule goes into every conversation and shapes tone, searching and hand-offs, but it is never quoted as a fact.',
    },
];

export const DEFAULT_MEMORY_TAB: MemoryTabId = 'notes';

export function memoryTabFromParam(value: string | null | undefined): MemoryTabId {
    return value === 'guidance' ? 'guidance' : DEFAULT_MEMORY_TAB;
}

export function memoryTabHref(agentId: string, tab: MemoryTabId): string {
    return `${agentPath(agentId, 'memory')}?tab=${tab}`;
}

// Counts code points like the server, so an emoji is one character on both sides.
export function charCount(text: string): number {
    return [...text].length;
}

export interface NoteMeter {
    percent: number;
    tone: 'neutral' | 'warning' | 'danger';
    over: boolean;
}

export function noteMeter(chars: number, max: number | null): NoteMeter | null {
    if (max === null || max <= 0) return null;
    const over = chars > max;
    const percent = Math.min(100, Math.round((chars / max) * 100));
    return { percent, over, tone: over ? 'danger' : percent >= 90 ? 'warning' : 'neutral' };
}

// Matches the server: notes already over a lower plan's limit can still be saved shorter.
export function overLimit(chars: number, savedChars: number, max: number | null): boolean {
    return max !== null && chars > max && chars > savedChars;
}

export function countLabel(chars: number, max: number | null): string {
    const used = `${chars.toLocaleString('en-US')} ${chars === 1 ? 'character' : 'characters'}`;
    return max === null ? used : `${chars.toLocaleString('en-US')} / ${max.toLocaleString('en-US')} characters`;
}

export function sectionsLabel(count: number): string {
    return `${count} ${count === 1 ? 'section' : 'sections'}`;
}

export function statusLine(notes: AgentNotes | null, state: { dirty: boolean; saving: boolean }): string {
    if (state.saving) return 'Saving and indexing…';
    if (state.dirty) return 'Unsaved changes';
    if (!notes || notes.version === 0) return 'Nothing saved yet';
    if (!notes.indexed) return 'Saved · not searchable yet';
    return `Saved · indexed ${sectionsLabel(notes.sections)}`;
}

export function editedLine(notes: AgentNotes | null, now: number = Date.now()): string | null {
    if (!notes || notes.version === 0 || !notes.updated_at) return null;
    const who = notes.updated_by_you ? 'you' : notes.updated_by_email ?? 'a teammate';
    return `Last edited by ${who} · ${timeAgo(notes.updated_at, now)}`;
}

export function rememberable(text: string): boolean {
    const trimmed = text.trim();
    return trimmed.length > 0 && charCount(trimmed) <= REMEMBER_MAX_CHARS;
}
