// Uses a raw fetch, not the API client, because the body is not complete JSON until the answer ends.

import { API_URL, DEFAULT_REQUEST_MS } from '../../lib/api';
import { unauthorized } from '../../lib/api/session';
import { invalidateAfterWrite } from '../../lib/api/cache';
import { readRunStep, type RunStep } from './runSteps';
import { takeSseFrames } from './sse';

export interface StreamTiming {
    firstVisibleMs: number | null;
    firstTokenMs: number | null;
    measuredFrom: string | null;
    phases: { phase: string; at_ms: number; text: string | null }[];
}

export interface StatusMeta {
    phase: string | null;
    atMs: number | null;
}

export interface StreamHandlers {
    onStatus: (text: string, meta?: StatusMeta) => void;
    onStep?: (step: RunStep) => void;
    onDraft?: (text: string) => void;
    onToken: (text: string) => void;
    onMetadata: (data: Record<string, unknown>) => void;
    onError: (message: string) => void;
    onFailure: (message: string) => void;
    onDone?: (timing: StreamTiming) => void;
    onStopped?: () => void;
}

// The whole reply is capped just past the runtime's own limit, so a stalled stream ends with a message.
const FIRST_BYTE_MS = DEFAULT_REQUEST_MS;
const WHOLE_REPLY_MS = 330_000;

export async function streamChatReply(
    {
        token,
        message,
        conversationId,
        agentId,
        signal,
    }: {
        token: string | null;
        message: string;
        conversationId: string | null;
        agentId: string | null;
        // Aborting ends the request; the server cancels a run that has not started its answer.
        signal?: AbortSignal;
    },
    handlers: StreamHandlers,
): Promise<void> {
    if (!token) {
        unauthorized('signed_out');
        handlers.onFailure('Your session has ended. Sign in again to continue.');
        return;
    }
    const controller = new AbortController();
    const firstByte = setTimeout(() => controller.abort(), FIRST_BYTE_MS);
    const whole = setTimeout(() => controller.abort(), WHOLE_REPLY_MS);
    // The signal belongs to this send, so its listener needs no removal.
    signal?.addEventListener('abort', () => controller.abort(), { once: true });
    if (signal?.aborted) controller.abort();
    let settled = false;
    const finishing: StreamHandlers = {
        ...handlers,
        onMetadata: (data) => { settled = true; handlers.onMetadata(data); },
        onError: (text) => { settled = true; handlers.onError(text); },
    };
    try {
        const res = await fetch(`${API_URL}/api/v1/chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                Accept: 'text/event-stream',
                Authorization: `Bearer ${token}`,
            },
            body: JSON.stringify({
                message,
                conversation_id: conversationId,
                agent_id: agentId,
            }),
            signal: controller.signal,
        });
        clearTimeout(firstByte);

        if (!res.ok) {
            if (res.status === 401) unauthorized('rejected');
            const err = await res.json().catch(() => null);
            handlers.onFailure(`Error: ${err?.error?.message || err?.detail || `the server answered ${res.status}`}`);
            return;
        }

        await readFrames(res, finishing);
        rereadAfterReply();
        if (!settled) handlers.onFailure('The reply stopped before it finished. Ask again.');
    } catch {
        if (signal?.aborted) {
            // A run past its first draft is still charged server-side, so re-read the balance.
            rereadAfterReply();
            handlers.onStopped?.();
            return;
        }
        // The server may still finish and charge a reply the browser gave up on.
        rereadAfterReply();
        handlers.onFailure(controller.signal.aborted
            ? 'The reply took too long and was stopped. Ask again in a moment.'
            : 'Could not reach the server. Check your connection and try again.');
    } finally {
        clearTimeout(firstByte);
        clearTimeout(whole);
    }
}

// The API saves the run and its charge 1 to 5 s after the last frame, so the cache is dropped again then.
export const REPLY_SETTLE_MS = 6_000;

// This write bypasses request(), so it drops the cached reads it changes by hand.
function rereadAfterReply(): void {
    invalidateAfterWrite('/api/v1/chat');
    const timer = setTimeout(() => invalidateAfterWrite('/api/v1/chat'), REPLY_SETTLE_MS) as unknown as { unref?: () => void };
    timer.unref?.();
}

async function readFrames(res: Response, handlers: StreamHandlers): Promise<void> {
    const reader = res.body?.getReader();
    const decoder = new TextDecoder();
    if (!reader) throw new Error('No response body');

    let buffer = '';
    while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const { frames, rest } = takeSseFrames(buffer);
        buffer = rest;

        for (const frame of frames) {
            dispatch(frame.type, frame.data, handlers);
        }
    }
}

function dispatch(type: string, data: Record<string, unknown>, handlers: StreamHandlers): void {
    switch (type) {
        case 'status':
            handlers.onStatus(String(data.text ?? ''), {
                phase: typeof data.phase === 'string' ? data.phase : null,
                atMs: numberOrNull(data.at_ms),
            });
            break;
        case 'step': {
            const step = readRunStep(data);
            if (step) handlers.onStep?.(step);
            break;
        }
        case 'draft':
            handlers.onDraft?.(String(data.text ?? ''));
            break;
        case 'token':
            handlers.onToken(String(data.text ?? ''));
            break;
        case 'metadata':
            handlers.onMetadata(data);
            break;
        case 'error':
            handlers.onError(String(data.message ?? ''));
            break;
        case 'done':
            handlers.onDone?.({
                firstVisibleMs: numberOrNull(data.first_visible_ms),
                firstTokenMs: numberOrNull(data.first_token_ms),
                measuredFrom: typeof data.measured_from === 'string' ? data.measured_from : null,
                phases: Array.isArray(data.phases)
                    ? (data.phases as StreamTiming['phases'])
                    : [],
            });
            break;
    }
}

function numberOrNull(value: unknown): number | null {
    return typeof value === 'number' && Number.isFinite(value) ? value : null;
}
