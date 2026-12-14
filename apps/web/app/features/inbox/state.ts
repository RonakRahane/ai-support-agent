// Mirrors the server's allowed moves (the server wins).
// ESCALATED to IN_PROGRESS is left out on purpose: a ticket is claimed before work starts.

import type { InboxState, RefundTag } from '../../lib/api';
import type { Tone } from '@repo/ui/tone';

export function refundBadge(
    tag: RefundTag | null | undefined,
): { label: string; tone: 'success' | 'danger' | 'warning' } | null {
    if (tag === 'eligible') return { label: 'Refund: Eligible', tone: 'success' };
    if (tag === 'not_eligible') return { label: 'Refund: Not eligible', tone: 'danger' };
    if (tag === 'needs_review') return { label: 'Refund: Review', tone: 'warning' };
    return null;
}

export const THREAD_STATES: InboxState[] = [
    'ESCALATED',
    'ASSIGNED',
    'IN_PROGRESS',
    'WAITING_FOR_CUSTOMER',
    'RESOLVED',
    'CLOSED',
];

export const OPEN_STATES: InboxState[] = [
    'ESCALATED',
    'ASSIGNED',
    'IN_PROGRESS',
    'WAITING_FOR_CUSTOMER',
];

export const LEGAL_TRANSITIONS: Record<InboxState, InboxState[]> = {
    ESCALATED: ['ASSIGNED', 'RESOLVED', 'CLOSED'],
    ASSIGNED: ['IN_PROGRESS', 'WAITING_FOR_CUSTOMER', 'ESCALATED', 'RESOLVED', 'CLOSED'],
    IN_PROGRESS: ['WAITING_FOR_CUSTOMER', 'ASSIGNED', 'RESOLVED', 'CLOSED'],
    WAITING_FOR_CUSTOMER: ['IN_PROGRESS', 'RESOLVED', 'CLOSED'],
    RESOLVED: ['ASSIGNED', 'ESCALATED', 'CLOSED'],
    CLOSED: [],
};

export interface StateDescription {
    label: string;
    tone: Tone;
    blurb: string;
}

const STATES: Record<InboxState, StateDescription> = {
    ESCALATED: {
        label: 'Unclaimed',
        tone: 'warning',
        blurb: 'The agent handed this over and nobody has picked it up.',
    },
    ASSIGNED: {
        label: 'Claimed',
        tone: 'info',
        blurb: 'Somebody owns this. Work has not started yet.',
    },
    IN_PROGRESS: {
        label: 'In progress',
        tone: 'info',
        blurb: 'Being worked right now.',
    },
    WAITING_FOR_CUSTOMER: {
        label: 'Waiting on customer',
        tone: 'neutral',
        blurb: 'We answered. The ball is with them.',
    },
    RESOLVED: {
        label: 'Resolved',
        tone: 'success',
        blurb: 'Handled. It can still be reopened.',
    },
    CLOSED: {
        label: 'Closed',
        tone: 'neutral',
        blurb: 'The end of the line. Nothing leaves this state.',
    },
};

export function describeState(state: string): StateDescription {
    return STATES[state as InboxState] ?? {
        label: state || 'Unknown',
        tone: 'neutral',
        blurb: 'This state is not recognised. Reload the page.',
    };
}

export const PRIORITY_TONES: Record<string, Tone> = {
    critical: 'danger',
    high: 'warning',
    medium: 'info',
    low: 'neutral',
};

export function priorityTone(priority: string): Tone {
    return PRIORITY_TONES[priority] ?? 'neutral';
}

export interface Move {
    to: InboxState;
    label: string;
    hint: string;
}

// Resolving has its own endpoint, which also queues the learning job a plain move would skip.
const MOVES: Partial<Record<InboxState, Move[]>> = {
    ESCALATED: [{
        to: 'ASSIGNED',
        label: 'Claim',
        hint: 'Take ownership of this ticket. Replying claims it too.',
    }],
    ASSIGNED: [
        { to: 'IN_PROGRESS', label: 'Start work', hint: 'You are on it now.' },
        { to: 'WAITING_FOR_CUSTOMER', label: 'Waiting on customer', hint: 'Stops the clock on us and starts it on them.' },
        { to: 'ESCALATED', label: 'Put back', hint: 'Return it to the unclaimed queue.' },
    ],
    IN_PROGRESS: [
        { to: 'WAITING_FOR_CUSTOMER', label: 'Waiting on customer', hint: 'We answered; the ball is with them.' },
        { to: 'ASSIGNED', label: 'Hand back', hint: 'Return it to the queue owner without losing that work started.' },
    ],
    WAITING_FOR_CUSTOMER: [
        { to: 'IN_PROGRESS', label: 'Customer replied', hint: 'The ball is back with us.' },
    ],
};

export function moveOptions(state: string): Move[] {
    return MOVES[state as InboxState] ?? [];
}

export function canResolve(state: string): boolean {
    return LEGAL_TRANSITIONS[state as InboxState]?.includes('RESOLVED') ?? false;
}

export function canReopen(state: string): boolean {
    return state === 'RESOLVED';
}

// Not gated on ownership: replying to an unclaimed ticket is normal; the server records the claim, then the reply.
export function canReply(state: string): boolean {
    return state !== 'CLOSED';
}

export function replyWillClaim(state: string, assignedTo: string | null): boolean {
    return state === 'ESCALATED' || !assignedTo;
}
