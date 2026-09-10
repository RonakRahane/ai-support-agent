import { ApiError } from '../../lib/api/errors';

export type DeleteKind = 'chat' | 'trace' | 'ticket' | 'gap';

export interface DeleteCopy {
    label: string;
    title: (target?: string) => string;
    body: string;
    confirm: string;
}

export const DELETE_COPY: Record<DeleteKind, DeleteCopy> = {
    chat: {
        label: 'Delete chat',
        title: () => 'Delete this chat?',
        body: 'Its messages, answers, traces and any ticket it opened are removed for good, and the credits it used stay spent.',
        confirm: 'Delete chat',
    },
    trace: {
        label: 'Delete trace',
        title: () => 'Delete this trace?',
        body: "This answer's steps, tool calls and rating are removed for good; the chat keeps its messages and the credits stay spent.",
        confirm: 'Delete trace',
    },
    ticket: {
        label: 'Delete ticket',
        title: (target) => (target ? `Delete ticket ${target}?` : 'Delete this ticket?'),
        body: 'The ticket and its history are removed for good; the chat stays in Chat logs, resolved unless another ticket on it is open.',
        confirm: 'Delete ticket',
    },
    gap: {
        label: 'Delete gap',
        title: () => 'Delete this gap?',
        body: 'It leaves this list, and comes back only if a customer asks it again and the agent still cannot answer.',
        confirm: 'Delete gap',
    },
};

export const TEST_CHATS_COPY = {
    label: 'Delete all test chats',
    title: 'Delete all test chats?',
    body: 'Every test chat on this agent is removed for good with its answers, traces and tickets; customer chats stay, and credits used stay spent.',
    phrase: 'delete test chats',
};

export function nextAfter(ids: readonly string[], removed: string): string | null {
    const at = ids.indexOf(removed);
    if (at === -1) return null;
    return ids[at + 1] ?? ids[at - 1] ?? null;
}

export const EXIT_MS = 160;

export function exitDelay(reducedMotion: boolean): number {
    return reducedMotion ? 0 : EXIT_MS;
}

export function exitClass(leaving: boolean): string {
    return `grid transition-[grid-template-rows,opacity] duration-150 ease-out motion-reduce:transition-none ${
        leaving ? 'grid-rows-[0fr] opacity-0' : 'grid-rows-[1fr]'
    }`;
}

// min-w-0 lets a long preview truncate instead of widening the grid row; it clips only while folding.
export function exitInner(leaving: boolean): string {
    return leaving ? 'min-h-0 min-w-0 overflow-hidden' : 'min-h-0 min-w-0';
}

// A 404 means the row is already gone (another tab, a teammate): the delete is done, not failed.
export function alreadyGone(err: unknown): boolean {
    return err instanceof ApiError && err.status === 404;
}
