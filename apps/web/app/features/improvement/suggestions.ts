import { agentPath } from '../../components/layout/agentRoute';
import { personLabel } from '../../lib/people';
import type {
    ImprovementSuggestion, SuggestionCounts, SuggestionFilter, SuggestionKind, SuggestionStatus,
} from '../../lib/api';
import { ticketHref } from '../activity/tabs';
import { SECTIONS } from '../memory/entries';
import { memoryTabHref } from '../memory/notes';

export const SECTION_TITLE = 'Suggested fixes';
export const SECTION_HINT = "Drafted from your team's replies to customers the agent handed over.";
export const PLAN_GATE = 'Suggested fixes are part of paid plans.';
export const BILLING_HREF = '/billing';

export const STATUS_LABELS: Record<SuggestionStatus, string> = {
    draft: 'Draft',
    testing: 'Testing',
    ready: 'Ready to review',
    failed_test: 'Did not pass its test',
    applied: 'Applied',
    rolled_back: 'Rolled back',
    dismissed: 'Dismissed',
};

export function statusLabel(status: string): string {
    return STATUS_LABELS[status as SuggestionStatus] ?? status;
}

export function badgeLabel(suggestion: Pick<ImprovementSuggestion, 'status' | 'test_stale' | 'auto'>): string {
    if (suggestion.status === 'testing' && suggestion.test_stale) return 'Test stopped';
    return isChecking(suggestion) && suggestion.status !== 'testing' ? 'Checking' : statusLabel(suggestion.status);
}

// The server reports a check that stopped as waiting, so 'checking' here is always a live check.
export const isChecking = (suggestion: Pick<ImprovementSuggestion, 'auto'>) => suggestion.auto?.state === 'checking';

export const OPEN_STATUSES: readonly SuggestionStatus[] = ['draft', 'testing', 'ready', 'failed_test'];

export const isOpen = (status: string) => (OPEN_STATUSES as readonly string[]).includes(status);

export type ChipFilter = Exclude<SuggestionFilter, 'all'>;

export const FILTERS: readonly { id: ChipFilter; label: string }[] = [
    { id: 'open', label: 'Open' },
    { id: 'applied', label: 'Applied' },
    { id: 'dismissed', label: 'Dismissed' },
];

export interface FilterChip {
    id: ChipFilter;
    label: string;
    count: string | null;
    active: boolean;
}

export const whole = (value: unknown): number | null =>
    typeof value === 'number' && Number.isFinite(value) && value >= 0 ? Math.floor(value) : null;

export function filterChips(counts: SuggestionCounts | null | undefined, active: SuggestionFilter): FilterChip[] {
    return FILTERS.map(({ id, label }) => {
        const count = whole(counts?.[id]);
        return { id, label, count: count === null ? null : count.toLocaleString(), active: id === active };
    });
}

export function showChips(counts: SuggestionCounts | null | undefined, active: SuggestionFilter): boolean {
    return active !== 'open' || FILTERS.some(({ id }) => (whole(counts?.[id]) ?? 0) > 0);
}

export const EMPTY: Record<ChipFilter, { title: string; description?: string }> = {
    open: {
        title: 'No suggested fixes yet.',
        description: 'When your team answers a customer the agent handed over, the reply is drafted here as a reusable answer.',
    },
    applied: { title: 'No fixes applied yet.' },
    dismissed: { title: 'Nothing dismissed.' },
};

export function emptyState(filter: SuggestionFilter): { title: string; description?: string } {
    return EMPTY[filter === 'all' ? 'open' : filter];
}

export const MAX_PHRASINGS = 3;
export const MAX_FEEDBACK = 3;

export const KIND_LABEL: Record<SuggestionKind, string> = { answer: 'Answer', rule: 'Rule' };

export const REPLY_LEAD = "Drafted from your team's reply";
export const PHRASINGS_LABEL = 'Also asked as';
export const FEEDBACK_LABEL = 'Customers said';

const same = (text: string) => text.toLowerCase().replace(/\s+/g, ' ').replace(/[\s?.!]+$/, '').trim();

function distinct(values: readonly unknown[], max: number, skip: readonly string[] = []): string[] {
    const seen = new Set(skip.map(same));
    const kept: string[] = [];
    for (const value of values) {
        const text = typeof value === 'string' ? value.trim() : '';
        if (!text || seen.has(same(text))) continue;
        seen.add(same(text));
        kept.push(text);
        if (kept.length === max) break;
    }
    return kept;
}

export interface ReplyEvidence {
    ticketId: string | null;
    href: string | null;
    deleted: boolean;
    excerpt: string;
}

// A deleted ticket is named but not linked: the link would open a ticket that is no longer there.
function citedTicket(suggestion: ImprovementSuggestion, agentId: string, ticketId: string) {
    const deleted = (suggestion.deleted_tickets ?? []).includes(ticketId);
    return { id: ticketId, href: deleted ? null : ticketHref(agentId, ticketId), deleted };
}

export function draftedFrom(suggestion: ImprovementSuggestion, agentId: string): ReplyEvidence | null {
    const replies = Array.isArray(suggestion.evidence?.replies) ? suggestion.evidence.replies : [];
    const source = /^team_reply:(.+)$/.exec(suggestion.provenance ?? '')?.[1];
    const reply = replies.find((r) => source && r.message_id === source) ?? replies[0];
    if (!reply) return null;
    const ticketId = reply.ticket_id?.trim() || null;
    const ticket = ticketId ? citedTicket(suggestion, agentId, ticketId) : null;
    return {
        ticketId,
        href: ticket?.href ?? null,
        deleted: ticket?.deleted ?? false,
        excerpt: (reply.excerpt ?? '').trim(),
    };
}

export const editorLabel = personLabel;

export function shortDate(iso: string | null | undefined): string | undefined {
    if (!iso) return undefined;
    const at = new Date(iso);
    return Number.isNaN(at.getTime())
        ? iso
        : at.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
}

export type CardAction = 'learn' | 'test' | 'apply' | 'apply_unproven' | 'edit' | 'dismiss' | 'rollback';

const ACTIONABLE: readonly string[] = ['draft', 'ready', 'failed_test'];

export const testStopped = (suggestion: ImprovementSuggestion) =>
    suggestion.status === 'testing' && suggestion.test_stale === true;

// Only actions the server would accept; Roll back is never plan-gated, as taking content out is always allowed.
export function cardActions(suggestion: ImprovementSuggestion, enabled: boolean): CardAction[] {
    if (suggestion.status === 'applied') return ['rollback'];
    if (isChecking(suggestion)) return [];
    if (!enabled || !(ACTIONABLE.includes(suggestion.status) || testStopped(suggestion))) return [];
    if (suggestion.kind === 'rule') {
        return suggestion.status === 'ready' ? ['apply', 'dismiss'] : ['test', 'apply_unproven', 'dismiss'];
    }
    const lead: CardAction[] = suggestion.status === 'ready' ? ['apply'] : ['learn', 'apply_unproven'];
    return [...lead, 'edit', 'dismiss'];
}

export interface AnswerCardModel {
    kind: string;
    heading: string;
    answer: string;
    reply: ReplyEvidence | null;
    phrasings: string[];
    feedback: string[];
    gapHref: string | null;
    editedBy: string | null;
    editedOn: string | undefined;
}

export function answerCard(suggestion: ImprovementSuggestion, agentId: string, viewerId?: string | null): AnswerCardModel {
    const heading = (suggestion.question ?? '').trim() || 'Question not recorded';
    const evidence = suggestion.evidence ?? { replies: [], customer_questions: [], feedback: [] };
    const comments = (Array.isArray(evidence.feedback) ? evidence.feedback : []).map((note) => note?.comment);
    return {
        kind: KIND_LABEL.answer,
        heading,
        answer: suggestion.proposed_answer ?? '',
        reply: draftedFrom(suggestion, agentId),
        phrasings: distinct(
            Array.isArray(evidence.customer_questions) ? evidence.customer_questions : [], MAX_PHRASINGS, [heading],
        ),
        feedback: distinct(comments, MAX_FEEDBACK),
        gapHref: suggestion.gap_id ? agentPath(agentId, 'gaps') : null,
        editedBy: editorLabel(suggestion.edited_by, viewerId),
        editedOn: shortDate(suggestion.edited_at),
    };
}

export interface RuleCardModel {
    title: string;
    summary: string | null;
    kind: string;
    memoryHref: string;
    ticket: { id: string; href: string | null; deleted: boolean } | null;
}

export function ruleCard(suggestion: ImprovementSuggestion, agentId: string): RuleCardModel {
    const memory = suggestion.memory;
    const section = memory ? SECTIONS[memory.section]?.label : undefined;
    const ticketId = /^ticket:(.+)$/.exec(suggestion.provenance ?? '')?.[1]?.trim();
    return {
        title: memory?.title?.trim() || (suggestion.question ?? '').trim() || 'Rule not recorded',
        summary: memory?.summary?.trim() || null,
        kind: section ? `${KIND_LABEL.rule} · ${section}` : KIND_LABEL.rule,
        memoryHref: memoryTabHref(agentId, 'guidance'),
        ticket: ticketId ? citedTicket(suggestion, agentId, ticketId) : null,
    };
}

export const DISMISS_TITLE = 'Dismiss this suggested fix?';

export function dismissNote(kind: SuggestionKind): string {
    return kind === 'rule'
        ? 'It moves to Dismissed, and its proposed entry on the Memory page is archived.'
        : 'It moves to Dismissed. Nothing changes for customers.';
}
