import type { AccountPurge, PurgePage } from '../../lib/api';

export function plural(n: number, one: string, many = `${one}s`): string {
    return `${n.toLocaleString()} ${n === 1 ? one : many}`;
}

export function conversationSummary(removed: number): string {
    return (
        `${plural(removed, 'conversation')} removed, with their messages, traces and ` +
        `support tickets. Your agents, your knowledge base and your billing history ` +
        `are untouched.`
    );
}

export function knowledgeSummary(removed: number, last: PurgePage): string {
    return (
        `${plural(removed, 'source')} removed, with their Q&A pairs, memory notes and ` +
        `${plural(last.originals_removed, 'stored original file')}. ` +
        `Your agents are still running and will answer from nothing until you ` +
        `add knowledge again. Conversations are untouched.`
    );
}

export function accountSummary(totals: { agents: number; conversations: number; knowledge: number },
    last: AccountPurge): string {
    return (
        `Everything removed: ${plural(totals.agents, 'agent')}, ` +
        `${plural(totals.conversations, 'conversation')} and ` +
        `${plural(totals.knowledge, 'knowledge source')}, along with every document, ` +
        `memory, trace and stored file behind them. ` +
        `${plural(last.credit_entries_retained, 'credit ledger entry', 'credit ledger entries')} kept as your ` +
        `billing record. Your sign-in login is not deleted by this.`
    );
}
