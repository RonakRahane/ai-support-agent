import { Library, MessagesSquare, Trash2, UserX } from '../../components/glyphs';
import type { PurgeKind } from './useAccountPurge';

export interface Operation {
    kind: PurgeKind;
    icon: typeof Trash2;
    title: string;
    removes: string;
    keeps: string;
    phrase: string;
}

export const OPERATIONS: Operation[] = [
    {
        kind: 'conversations',
        icon: MessagesSquare,
        title: 'Delete all conversations',
        removes: 'Every conversation across every agent, with its messages, traces '
            + 'and support tickets.',
        keeps: 'Your agents, their knowledge bases, everything they have learned, '
            + 'and your billing history are all left exactly as they are.',
        phrase: 'delete all conversations',
    },
    {
        kind: 'knowledge',
        icon: Library,
        title: 'Delete all knowledge',
        removes: 'Every knowledge source across every agent, with its Q&A pairs, its '
            + 'memory notes and the files you uploaded.',
        keeps: 'Conversations and agents survive. Your agents stay switched on and '
            + 'will answer from nothing until you add something back, so switch '
            + 'them off first if that matters.',
        phrase: 'delete all knowledge',
    },
    {
        kind: 'account',
        icon: UserX,
        title: 'Delete this account',
        removes: 'Everything above and everything else: every agent, document, '
            + 'stored file, learned memory and trace this workspace holds.',
        keeps: 'It does not cancel your subscription — do that in the billing portal '
            + 'first, or you will keep being charged. Your sign-in login is not '
            + 'deleted, and your credit history is kept as a billing record.',
        phrase: 'delete this account',
    },
];
