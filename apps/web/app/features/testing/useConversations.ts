'use client';

import { useCallback, useRef, useState } from 'react';
import { errorMessage, type ConversationTraceBlock } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { conversationKey, type HistoryItem, type Message, messageId } from './conversation';
import { createLatestGuard } from './latest';
import type { RunStep } from './runSteps';

function formatToolCallLabel(name: string, args?: Record<string, unknown> | null): string {
    if (name === 'shopify_search_products') {
        const q = typeof args?.query === 'string' ? args.query.trim() : '';
        return q ? `Checked price and stock for ${q}` : 'Checked product price and stock';
    }
    if (name === 'shopify_get_order') {
        const ord = typeof args?.order_number === 'string' ? args.order_number.trim() : '';
        return ord ? `Checked order #${ord}` : 'Checked order details';
    }
    if (name === 'shopify_get_customer') return 'Looked up customer account';
    if (name === 'search_kb' || name === 'search_kb_keyword') return 'Searched store documentation';
    if (name === 'get_customer_profile') return 'Looked up customer details';
    if (name === 'get_past_conversations') return 'Looked at earlier conversations';
    return `Ran ${name.replace(/_/g, ' ')}`;
}

function buildActivityFromTrace(block?: ConversationTraceBlock): RunStep[] {
    if (!block) return [];
    const steps: RunStep[] = [];

    for (const call of block.tool_calls || []) {
        steps.push({
            label: formatToolCallLabel(call.tool_name, call.arguments),
            kind: call.success ? 'done' : 'error',
            count: 1,
            atMs: null,
            ms: typeof call.duration_ms === 'number' ? call.duration_ms : null,
        });
    }

    const verificationPhase = (block.phases || []).find((p) =>
        p.action === 'safety_buffer_verification' || p.action === 'verify'
    );
    if (verificationPhase) {
        steps.push({
            label: 'Checked the answer',
            kind: 'check',
            count: 1,
            atMs: null,
            ms: typeof verificationPhase.duration_ms === 'number' ? verificationPhase.duration_ms : null,
        });
    }

    return steps;
}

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
    const activity = buildActivityFromTrace(block);
    const reasoningPhase = (block?.phases || []).find((p) => Boolean(p.reasoning));
    const factorsPhase = (block?.phases || []).find(
        (p) => p.confidence_factors && Object.keys(p.confidence_factors).length > 0,
    );

    const totalMs = block
        ? (block.phases || []).reduce((acc, p) => acc + (p.duration_ms || 0), 0) +
          (block.tool_calls || []).reduce((acc, c) => acc + (c.duration_ms || 0), 0)
        : undefined;

    return {
        id: m.id || messageId(),
        role: m.role,
        content: m.content || '',
        confidence: m.confidence_score ?? undefined,
        confidenceReasoning: reasoningPhase?.reasoning || undefined,
        confidenceFactors: factorsPhase?.confidence_factors || undefined,
        confidenceAction: (block as unknown as { outcome?: string })?.outcome,
        citations: m.sources,
        activity: activity.length > 0 ? activity : undefined,
        runMs: totalMs && totalMs > 0 ? totalMs : undefined,
        elapsedMs: totalMs && totalMs > 0 ? totalMs : undefined,
    };
}
