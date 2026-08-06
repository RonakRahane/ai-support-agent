'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useAuth } from '@clerk/nextjs';
import { useAgent } from '../../components/layout/AgentContext';
import { conversationKey, type Message, messageId } from './conversation';
import { errorMessage } from '../../lib/api';
import { streamChatReply } from './stream';
import { replyHandlers } from './replyHandlers';
import { useConversations } from './useConversations';
import { nextAfter } from '../deletes/rows';

export function useChatTesting() {
    const { getToken } = useAuth();
    const { activeAgent, activeAgentId, isHydrated } = useAgent();

    const [messages, setMessages] = useState<Message[]>([]);
    const [loading, setLoading] = useState(false);
    const [conversationId, setConversationId] = useState<string | null>(null);
    const [streamStatus, setStreamStatus] = useState<string>('');
    const viewingRef = useRef(conversationId);
    viewingRef.current = conversationId;
    const stopRef = useRef<AbortController | null>(null);

    const {
        history, historyLoading, messagesLoading, selectConversation, fetchHistory,
        historyError, transcriptError, reloadHistory, retryTranscript, abandonTranscript, forget,
    } = useConversations({ agentId: activeAgentId, isHydrated, setMessages, setConversationId });

    // Once per agent: Clerk's getToken changes on session refresh and would re-run this, wiping the chat.
    const fetchHistoryRef = useRef(fetchHistory);
    fetchHistoryRef.current = fetchHistory;

    useEffect(() => {
        if (!isHydrated) return;
        setMessages([]);
        setConversationId(null);
        void fetchHistoryRef.current(true);
    }, [activeAgentId, isHydrated]);

    const send = useCallback((textToSend: string): boolean => {
        if (!textToSend.trim() || loading) return false;

        abandonTranscript();

        const assistantId = messageId();
        setMessages((prev) => [
            ...prev,
            { id: messageId(), role: 'user', content: textToSend },
            { id: assistantId, role: 'assistant', content: '', isStreaming: true, statusText: 'Connecting...' },
        ]);
        setLoading(true);
        setStreamStatus('Connecting...');

        const startedAt = Date.now();
        const patch = (change: (m: Message) => Message) =>
            setMessages((prev) => prev.map((m) => (m.id === assistantId ? change(m) : m)));

        const handlers = replyHandlers({
            patch, setStreamStatus, setConversationId, agentId: activeAgentId,
            startedAt, sentFrom: conversationId, viewing: () => viewingRef.current,
            onMetadata: () => fetchHistory(false),
        });
        const stopper = new AbortController();
        stopRef.current = stopper;
        (async () => {
            try {
                const token = await getToken();
                await streamChatReply(
                    { token, message: textToSend, conversationId, agentId: activeAgentId, signal: stopper.signal },
                    handlers,
                );
            } catch (err) {
                handlers.onFailure(`Error: ${errorMessage(err)}`);
            } finally {
                setLoading(false);
                setStreamStatus('');
                if (stopRef.current === stopper) stopRef.current = null;
            }
        })();

        return true;
    }, [loading, conversationId, activeAgentId, getToken, fetchHistory, abandonTranscript]);

    const stop = useCallback(() => { stopRef.current?.abort(); }, []);

    const retry = useCallback((assistantId: string) => {
        if (loading) return;
        const at = messages.findIndex((m) => m.id === assistantId);
        if (at < 1) return;
        const asked = messages[at - 1];
        if (!asked || asked.role !== 'user') return;
        // Read here, not in a setMessages updater: updaters run later, so the question would be null.
        setMessages(messages.slice(0, at - 1));
        send(asked.content);
    }, [loading, messages, send]);

    const reset = useCallback(() => {
        abandonTranscript();
        setMessages([]);
        setConversationId(null);
        setStreamStatus('');
        sessionStorage.removeItem(conversationKey(activeAgentId));
    }, [activeAgentId, abandonTranscript]);

    const leaveConversation = useCallback((id: string) => {
        if (id !== conversationId) return;
        stopRef.current?.abort();
        const next = nextAfter(history.map((item) => item.id), id);
        if (next) void selectConversation(next);
        else reset();
    }, [history, conversationId, selectConversation, reset]);

    return {
        activeAgent,
        messages, history, historyLoading, messagesLoading,
        loading, conversationId, streamStatus,
        selectConversation, send, stop, retry, reset, leaveConversation, forget,
        historyError, transcriptError, reloadHistory, retryTranscript,
    };
}
