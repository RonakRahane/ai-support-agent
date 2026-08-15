// Only active entries reach the agent's prompt; proposed ones affect no answer.

import type { AgentMemoryEntry, AgentMemoryImportReport } from '../../lib/api';

export type Section = AgentMemoryEntry['section'];
export type Status = AgentMemoryEntry['status'];
export type SectionFilter = Section | 'all';

export const SECTIONS: Record<Section, { label: string; blurb: string }> = {
    vocabulary: { label: 'Vocabulary', blurb: 'Customer phrasing, and what those customers actually mean by it.' },
    playbook: { label: 'Playbook', blurb: 'A resolution sequence that worked and is worth repeating.' },
    correction: { label: 'Correction', blurb: 'Somewhere the agent was wrong and a human put it right.' },
    preference: { label: 'Preference', blurb: 'Your tone, and the nuance in your policies.' },
    escalation_cue: { label: 'Escalation cue', blurb: 'Patterns that should reach a person immediately.' },
};

export const STATUSES: Record<Status, { label: string; note: string; empty: string }> = {
    proposed: { label: 'Needs review', note: 'Waiting for your review. None of these affect answers yet.', empty: 'Nothing waiting for review. The agent proposes an entry once it sees the same pattern hold across conversations.' },
    active: { label: 'Active', note: "In the agent's prompt on every conversation. Each entry names the person who approved it.", empty: 'No memory is active yet. Until you approve an entry, the agent answers from its knowledge base alone.' },
    archived: { label: 'Archived', note: 'Retired. Kept for the record, never sent to the model.', empty: 'Nothing has been retired yet.' },
};

export const STATUS_ORDER: Status[] = ['proposed', 'active', 'archived'];

export { whenLabel } from '../../lib/time';

// Warn at 80%, so the merchant picks what to archive before the cap drops entries.
export function budgetState(used: number, max: number): { percent: number; tight: boolean } {
    const percent = max > 0 ? Math.min(100, Math.round((used / max) * 100)) : 0;
    return { percent, tight: percent >= 80 };
}

export function visibleEntries(
    entries: readonly AgentMemoryEntry[],
    status: Status,
    section: SectionFilter,
): AgentMemoryEntry[] {
    return entries.filter(
        (entry) => entry.status === status && (section === 'all' || entry.section === section),
    );
}

export function statusCount(entries: readonly AgentMemoryEntry[], status: Status): number {
    return entries.filter((entry) => entry.status === status).length;
}

// Content-Disposition is hidden from cross-origin JS, so the file name is built here.
export function exportFilename(agentName: string, status?: Status): string {
    const slug = agentName.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'agent';
    return `${slug}-memory${status ? `-${status}` : ''}.md`;
}

export interface ImportSummary {
    counts: { label: string; value: number }[];
    notes: { title: string; note: string }[];
    downgradeNote: string;
    downgraded: boolean;
}

export function importSummary(report: AgentMemoryImportReport): ImportSummary {
    const n = report.status_downgrades;
    const downgradeNote = n > 0
        ? `${n} ${n === 1 ? 'entry claimed' : 'entries claimed'} to be active in the file. ${n === 1 ? 'It was' : 'They were'} imported as ${n === 1 ? 'a proposal' : 'proposals'}, so review ${n === 1 ? 'it' : 'them'} before the agent uses ${n === 1 ? 'it' : 'them'}.`
        : 'No entry in the file claimed to be active. Everything imported is a proposal either way.';

    return {
        counts: [
            { label: 'Created', value: report.created.length },
            { label: 'Updated', value: report.updated.length },
            { label: 'Unchanged', value: report.unchanged.length },
            { label: 'Rejected', value: report.rejected.length },
        ],
        notes: [...report.created, ...report.updated].flatMap((entry) =>
            (entry.notes ?? []).map((note) => ({ title: entry.title, note })),
        ),
        downgradeNote,
        downgraded: n > 0,
    };
}
