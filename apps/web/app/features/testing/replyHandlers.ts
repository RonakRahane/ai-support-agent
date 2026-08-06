export function stillViewing(sentFrom: string | null, viewing: string | null): boolean {
    return sentFrom === viewing;
}

import { appendStep, conversationKey, type Message } from './conversation';
import type { StreamHandlers } from './stream';

export function replyHandlers({
    patch,
    setStreamStatus,
    setConversationId,
    agentId,
    startedAt,
    sentFrom,
    viewing,
    onMetadata,
    now = () => Date.now(),
}: {
    patch: (change: (m: Message) => Message) => void;
    setStreamStatus: (text: string) => void;
    setConversationId: (id: string) => void;
    agentId: string | null;
    startedAt: number;
    sentFrom: string | null;
    // A function, not a captured value: the merchant may have switched chats since.
    viewing: () => string | null;
    onMetadata: () => void;
    now?: () => number;
}): StreamHandlers {
    return {
        onStatus: (text, meta) => {
            setStreamStatus(text);
            patch((m) => ({ ...m, statusText: text, steps: appendStep(m.steps, text, meta?.phase ?? null, meta?.atMs ?? null) }));
        },
        onStep: (step) => {
            patch((m) => ({ ...m, activity: [...(m.activity ?? []), step] }));
        },
        onDraft: (text) => {
            patch((m) => ({ ...m, content: text, isDraft: true, statusText: m.statusText }));
        },
        onToken: (text) => {
            setStreamStatus('');
            patch((m) => ({ ...m, content: m.isDraft ? text : m.content + text, isDraft: false, statusText: undefined }));
        },
        onMetadata: (data) => {
            const convId = data.conversation_id as string | undefined;
            if (convId && stillViewing(sentFrom, viewing())) {
                setConversationId(convId);
                sessionStorage.setItem(conversationKey(agentId), convId);
            }
            patch((m) => ({
                ...m,
                isStreaming: false,
                elapsedMs: now() - startedAt,
                confidence: data.confidence_score as number | undefined,
                confidenceAction: data.confidence_action as string | undefined,
                confidenceFactors: data.confidence_factors as Record<string, unknown> | undefined,
                confidenceReasoning: data.confidence_reasoning as string | undefined,
                handoff: readHandoff(data.escalation),
                citations: data.citations as Message['citations'],
            }));
            onMetadata();
        },
        onDone: (timing) => {
            // Server-side run time; the browser's elapsedMs also includes the network.
            const last = timing.phases.reduce<number | null>((acc, p) => (typeof p.at_ms === 'number' ? Math.max(acc ?? 0, p.at_ms) : acc), null);
            patch((m) => ({ ...m, runMs: last }));
        },
        onError: (message) => patch((m) => ({
            ...m,
            isStreaming: false,
            elapsedMs: now() - startedAt,
            failure: { kind: 'server', message },
        })),
        onFailure: (message) => patch((m) => ({
            ...m,
            content: '',
            isStreaming: false,
            elapsedMs: now() - startedAt,
            failure: { kind: 'transport', message },
        })),
        onStopped: () => {
            setStreamStatus('');
            patch((m) => ({ ...m, isStreaming: false, stopped: true, statusText: undefined, elapsedMs: now() - startedAt }));
        },
    };
}

export function readHandoff(raw: unknown): Message['handoff'] | undefined {
    if (!raw || typeof raw !== 'object') return undefined;
    const e = raw as Record<string, unknown>;
    return {
        ticketId: (e.ticket_id as string | undefined) ?? null,
        reasonCode: (e.reason_code as string | undefined) ?? null,
        reason: (e.reason as string | undefined) ?? null,
        priority: (e.priority as string | undefined) ?? null,
    };
}
