'use client';

import { useCallback, useRef, useState } from 'react';
import { errorMessage, type ConversationTraceBlock } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { conversationKey, type HistoryItem, type Message, messageId } from './conversation';
import { createLatestGuard } from './latest';
import { extractTraceDetails } from './runSteps';

export function useConversations({
    agentId,
    isHydrated,
    setMessages,
    setConversationId,
}: {
    agentId: string | null;
    isHydrated: boolean;
    setMessages: (messages: Message[]) => void;
    setConversationId: (id: string | null) => void;
}) {
    const api = useApi();
    const [history, setHistory] = useState<HistoryItem[]>([]);
    const [historyLoading, setHistoryLoading] = useState(true);
    const [messagesLoading, setMessagesLoading] = useState(false);
    const [historyError, setHistoryError] = useState<string | null>(null);
    const [transcriptError, setTranscriptError] = useState<string | null>(null);
    const [failedConvId, setFailedConvId] = useState<string | null>(null);
    const guard = useRef(createLatestGuard()).current;
    // Auto-open on mount only if the merchant did nothing first, so a question already sent is not replaced.
    const intent = useRef(0);

    const selectConversation = useCallback(async (convId: string) => {
        intent.current += 1;
        setConversationId(convId);
        sessionStorage.setItem(conversationKey(agentId), convId);

        const current = guard.begin();
        try {
            setMessagesLoading(true);
            setTranscriptError(null);
            const data = await api.getConversationTrace(convId, { fresh: true });
            if (!current()) return;
            const rawMsgs = (data.messages || []) as RawMessage[];
            const traces = (data.traces || []) as ConversationTraceBlock[];

            let traceIdx = 0;
            const messages: Message[] = rawMsgs.map((m) => {
                if (m.role === 'assistant') {
                    const block = traces[traceIdx++];
                    return toMessage(m, block);
                }
                return toMessage(m);
            });
            setMessages(messages);
            setFailedConvId(null);
        } catch (err) {
            if (!current()) return;
            setMessages([]);
            setFailedConvId(convId);
            setTranscriptError(errorMessage(err));
        } finally {
            if (current()) setMessagesLoading(false);
        }
    }, [agentId, api, setMessages, setConversationId, guard]);

    const fetchHistory = useCallback(async (autoSelect: boolean = false) => {
        if (!isHydrated) return;
        const asked = intent.current;
        try {
            setHistoryLoading(true);
            setHistoryError(null);
            // Own test chats only; fresh because this runs before the cached list is dropped.
            const data: HistoryItem[] = await api.listConversations(agentId, 'internal', 50, { fresh: true });
            setHistory(data);

            if (autoSelect && data.length > 0 && intent.current === asked) {
                const savedId = sessionStorage.getItem(conversationKey(agentId));
                const targetConv = data.find((c) => c.id === savedId) || data[0];
                if (targetConv) {
                    selectConversation(targetConv.id);
                }
            }
        } catch (err) {
            setHistoryError(errorMessage(err));
        } finally {
            setHistoryLoading(false);
        }
    }, [isHydrated, agentId, api, selectConversation]);

    const abandonTranscript = useCallback(() => {
        intent.current += 1;
        guard.abandon();
        setMessagesLoading(false);
        setTranscriptError(null);
    }, [guard]);

    const reloadHistory = useCallback(() => { void fetchHistory(false); }, [fetchHistory]);
    const forget = useCallback((convId: string) => {
        setHistory((current) => current.filter((item) => item.id !== convId));
    }, []);
    const retryTranscript = useCallback(() => {
        if (failedConvId) void selectConversation(failedConvId);
    }, [failedConvId, selectConversation]);

    return {
        history, historyLoading, messagesLoading, selectConversation, fetchHistory,
        historyError, transcriptError, reloadHistory, retryTranscript, abandonTranscript, forget,
    };
}

interface RawMessage {
    id?: string;
    role: 'user' | 'assistant';
    content?: string;
    confidence_score?: number;
    sources?: Message['citations'];
}

function toMessage(m: RawMessage, block?: ConversationTraceBlock): Message {
    const details = extractTraceDetails(block);

    return {
        id: m.id || messageId(),
        role: m.role,
        content: m.content || '',
        confidence: m.confidence_score ?? details.confidenceScore ?? undefined,
        confidenceReasoning: details.confidenceReasoning || undefined,
        confidenceFactors: details.confidenceFactors || undefined,
        confidenceAction: (block as unknown as { outcome?: string })?.outcome,
        citations: m.sources,
        activity: details.activity.length > 0 ? details.activity : undefined,
        runMs: details.durationMs,
        elapsedMs: details.durationMs,
    };
}
