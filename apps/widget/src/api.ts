// ─── SSE API connection to FastAPI ────────────────────────────
// Zero dependencies. Pure fetch + EventSource.

export interface AgentMessage {
  role: 'user' | 'assistant';
  content: string;
}

const SESSION_KEY = 'sa_widget_session_id';

function getSessionId(): string {
  let id = localStorage.getItem(SESSION_KEY);
  if (!id) {
    id = crypto.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    localStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

export function createApi(apiBase: string) {
  const sessionId = getSessionId();

  return {
    sessionId,

    /**
     * Send a message and stream the response via SSE.
     * Falls back to regular POST if SSE is not available.
     */
    async sendMessage(
      message: string,
      agentId: string,
      onChunk: (text: string) => void,
      onDone: () => void,
      onError: (err: Error) => void,
    ): Promise<void> {
      try {
        const res = await fetch(`${apiBase}/api/v1/chat/stream`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            message,
            session_id: sessionId,
            agent_id: agentId,
          }),
        });

        if (!res.ok) {
          throw new Error(`API error: ${res.status}`);
        }

        if (!res.body) {
          // No streaming — read full body
          const data = await res.json();
          onChunk(data.response || data.message || '');
          onDone();
          return;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const data = line.slice(6).trim();
              if (data === '[DONE]') {
                onDone();
                return;
              }
              try {
                const parsed = JSON.parse(data);
                if (parsed.content) onChunk(parsed.content);
                if (parsed.text) onChunk(parsed.text);
                if (parsed.token) onChunk(parsed.token);
              } catch {
                // Plain text SSE chunk
                if (data) onChunk(data);
              }
            }
          }
        }

        onDone();
      } catch (err) {
        onError(err instanceof Error ? err : new Error(String(err)));
      }
    },

    /**
     * Simple non-streaming message send (fallback).
     */
    async sendMessageSimple(message: string, agentId: string): Promise<string> {
      const res = await fetch(`${apiBase}/api/v1/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message,
          session_id: sessionId,
          agent_id: agentId,
        }),
      });

      if (!res.ok) throw new Error(`API error: ${res.status}`);

      const data = await res.json();
      return data.response || data.message || '';
    },
  };
}

export type WidgetApi = ReturnType<typeof createApi>;
