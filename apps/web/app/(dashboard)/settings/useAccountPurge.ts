'use client';

import { useCallback, useState } from 'react';
import {
    errorMessage,
    runToCompletion,
    type AccountPurge,
    type PurgePage,
} from '../../lib/api';
import { useAgent } from '../../components/layout/AgentContext';
import { accountSummary, conversationSummary, knowledgeSummary } from './purgeSummary';
import { useApi } from '../../lib/useApi';

export type PurgeKind = 'conversations' | 'knowledge' | 'account';

export interface PurgeProgress {
    removed: number;
    remaining: number;
}

interface State {
    running: PurgeKind | null;
    progress: PurgeProgress | null;
    done: { kind: PurgeKind; summary: string } | null;
    error: string | null;
}

const IDLE: State = { running: null, progress: null, done: null, error: null };

// Only one purge runs at a time: overlapping runs would mix their progress counts and summaries.
export function useAccountPurge() {
    const api = useApi();
    const { refreshAgents } = useAgent();
    const [state, setState] = useState<State>(IDLE);

    const run = useCallback(async (kind: PurgeKind) => {
        setState({ ...IDLE, running: kind });
        let removed = 0;
        const totals = { agents: 0, conversations: 0, knowledge: 0 };

        const track = (remaining: number) => setState((s) =>
            s.running === kind ? { ...s, progress: { removed, remaining } } : s);

        try {
            let summary: string;
            if (kind === 'account') {
                const last = await runToCompletion<AccountPurge>(
                    () => api.deleteAccount(),
                    (page) => {
                        totals.agents += page.agents.deleted;
                        totals.conversations += page.conversations.deleted;
                        totals.knowledge += page.knowledge.deleted;
                        removed = totals.agents + totals.conversations + totals.knowledge;
                        track(page.remaining);
                    },
                );
                summary = accountSummary(totals, last);
            } else {
                const call = kind === 'conversations'
                    ? () => api.deleteConversations()
                    : () => api.deleteKnowledge();
                const last = await runToCompletion<PurgePage>(call, (page) => {
                    removed += page.deleted;
                    track(page.remaining);
                });
                summary = kind === 'conversations'
                    ? conversationSummary(removed)
                    : knowledgeSummary(removed, last);
            }
            // Refresh after every purge so the sidebar and switcher drop deleted agents and stale counts.
            await refreshAgents();
            setState({ ...IDLE, done: { kind, summary } });
        } catch (err) {
            setState({ ...IDLE, error: errorMessage(err) });
        }
    }, [api, refreshAgents]);

    return { ...state, run };
}
