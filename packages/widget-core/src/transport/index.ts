import { catchUp, openReplyChannel, type InboundMessage } from './live';
import { createConversationCursor, createWithSession, getSessionId, waitFor } from './session';

export type { InboundMessage } from './live';

export interface AgentResponse {
  message: string;
  conversation_id: string;
  confidence_score: number;
  confidence_action: string;
  citations: Array<{ title?: string; url?: string; kind?: 'kb' | 'record' }>;
  classification: { category?: string; intent?: string };
  escalation: Record<string, unknown> | null;
  run_ref?: string | null;
  follow_up_question?: string | null;
  response_type?: string | null;
}

// Long waits are shown in minutes: "288s" reads like a fault.
function tooManyMessages(retryAfter: string | null): Error {
  const seconds = Number(retryAfter);
  return new Error(
    seconds > 0
      ? `Too many messages just now — try again in ${seconds < 90 ? `${seconds}s` : `${Math.ceil(seconds / 60)} min`}.`
      : 'Too many messages just now — try again shortly.',
  );
}

function serviceBusy(retryAfter: string | null): Error {
  return new Error(
    retryAfter
      ? `Busier than usual right now — try again in ${retryAfter}s.`
      : 'Busier than usual right now — please try again in a moment.',
  );
}

export function createApi(apiBase: string) {
  const sessionId = getSessionId();
  const cursor = createConversationCursor();

  const endpoint = `${apiBase}/api/v1/public/chat`;
  const withSession = createWithSession(`${apiBase}/api/v1/public/session`);
  const live = { liveBase: `${apiBase}/api/v1/public/conversations`, cursor, withSession };

  function post(agentId: string, message: string, accept?: string, signal?: AbortSignal): Promise<Response> {
    return withSession(agentId, (bearer) => fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${bearer}`,
        ...(accept ? { Accept: accept } : {}),
      },
      // No agent_id in the body: the server takes the tenant from the signed token.
      body: JSON.stringify({ message, conversation_id: cursor.conversationId }),
      signal,
    }));
  }

  return {
    sessionId,

    getConversationId(): string | null { return cursor.conversationId; },

    // Stream events: status, step, draft (unverified), token (the checked answer, replaces the draft), metadata.
    async sendAgentMessage(
      message: string,
      agentId: string,
      handlers: {
        onStatus?: (text: string) => void;
        onStep?: (step: Record<string, unknown>) => void;
        onDraft?: (text: string) => void;
        onChunk: (text: string) => void;
        onDone: (response?: AgentResponse) => void;
        onError: (err: Error) => void;
      },
      // Aborting also lets the server cancel a run that has not started its answer.
      signal?: AbortSignal,
    ): Promise<void> {
      try {
        let res = await post(agentId, message, 'text/event-stream', signal);
        // A 503 comes before the stream starts, so one retry cannot answer twice.
        if (res.status === 503) {
          handlers.onStatus?.('Busier than usual — one moment…');
          await waitFor(res.headers.get('Retry-After'));
          res = await post(agentId, message, 'text/event-stream', signal);
        }

        if (res.status === 429) throw tooManyMessages(res.headers.get('Retry-After'));
        if (res.status === 503) throw serviceBusy(res.headers.get('Retry-After'));
        // 413 and 422 both mean the message is over the length limit.
        if (res.status === 413 || res.status === 422) throw new Error('That message is too long — keep it under 2,000 characters.');
        if (!res.ok) throw new Error(`API error: ${res.status}`);

        if (!res.body || !(res.headers.get('content-type') || '').includes('text/event-stream')) {
          const data: AgentResponse = await res.json();
          cursor.remember(data.conversation_id);
          handlers.onChunk(data.message);
          handlers.onDone(data);
          return;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let metadata: AgentResponse | undefined;
        let currentEvent = '';

        for (;;) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            if (line.startsWith('event: ')) {
              currentEvent = line.slice(7).trim();
              continue;
            }
            if (!line.startsWith('data: ')) continue;

            const payload = line.slice(6).trim();
            if (!payload) continue;

            let parsed: Record<string, unknown>;
            try {
              parsed = JSON.parse(payload);
            } catch {
              continue;
            }
            if (currentEvent === 'status' && typeof parsed.text === 'string') handlers.onStatus?.(parsed.text);
            if (currentEvent === 'step') handlers.onStep?.(parsed);
            if (currentEvent === 'draft' && typeof parsed.text === 'string') handlers.onDraft?.(parsed.text);
            if (currentEvent === 'token' && typeof parsed.text === 'string') handlers.onChunk(parsed.text);
            if (currentEvent === 'metadata') {
              metadata = parsed as unknown as AgentResponse;
              cursor.remember(metadata.conversation_id);
            }
            if (currentEvent === 'error') {
              throw new Error(typeof parsed.message === 'string' ? parsed.message : 'Stream failed');
            }
          }
        }

        handlers.onDone(metadata);
      } catch (err) {
        handlers.onError(err instanceof Error ? err : new Error(String(err)));
      }
    },

    async rate(agentId: string, runRef: string, rating: 'up' | 'down', comment = ''): Promise<boolean> {
      const conversationId = cursor.conversationId;
      if (!conversationId) return false;
      try {
        const res = await withSession(agentId, (bearer) => fetch(`${live.liveBase}/${conversationId}/feedback`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${bearer}` },
          body: JSON.stringify({ run_ref: runRef, rating, comment }),
        }));
        return res.ok;
      } catch {
        return false;
      }
    },

    async requestPerson(
      agentId: string,
      email = '',
      note = '',
    ): Promise<{ ticket_id: string | null; message: string; human_available: boolean; error?: string } | null> {
      const conversationId = cursor.conversationId;
      if (!conversationId) return null;
      try {
        const res = await withSession(agentId, (bearer) => fetch(`${live.liveBase}/${conversationId}/handoff`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${bearer}` },
          body: JSON.stringify({ email, note }),
        }));
        if (res.status === 429) {
          const data = await res.json().catch(() => null);
          const msg = String(
            data?.error?.message ||
              "You've opened several support requests recently. Please wait a little while before opening another.",
          );
          return { ticket_id: null, message: '', human_available: false, error: msg };
        }
        if (!res.ok) return null;
        const data = await res.json();
        return {
          ticket_id: data.ticket_id ?? null,
          message: String(data.message || ''),
          human_available: Boolean(data.human_available),
        };
      } catch {
        return null;
      }
    },

    catchUp: (agentId: string) => catchUp(live, agentId),
    history: (agentId: string) => catchUp(live, agentId, { fromTheStart: true }),
    hasConversation: () => Boolean(cursor.conversationId),
    forget: () => cursor.forget(),

    openReplyChannel: (agentId: string, onMessage: (message: InboundMessage) => void, alive?: () => boolean) =>
      openReplyChannel(live, agentId, onMessage, alive),
  };
}

export type WidgetApi = ReturnType<typeof createApi>;
