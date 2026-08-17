import {
  MAX_BACKOFF_MS, MIN_RECONNECT_MS, POLL_INTERVAL_MS,
  sleep, type ConversationCursor, type WithSession,
} from './session';

const HEALTHY_CHANNEL_MS = 30_000;

export interface InboundMessage {
  id: string;
  role: string;
  content: string;
  from_human: boolean;
  created_at: string | null;
  cursor: string | null;
}

interface LiveDeps {
  liveBase: string;
  cursor: ConversationCursor;
  withSession: WithSession;
}

export async function catchUp(
  deps: LiveDeps, agentId: string, { fromTheStart = false }: { fromTheStart?: boolean } = {},
): Promise<InboundMessage[] | null> {
  const { liveBase, cursor, withSession } = deps;
  const id = cursor.conversationId;
  if (!id) return [];

  const query = cursor.cursor && !fromTheStart ? `?after=${encodeURIComponent(cursor.cursor)}` : '';
  const url = `${liveBase}/${id}/messages${query}`;

  try {
    const res = await withSession(agentId, (bearer) => fetch(url, {
      headers: { Authorization: `Bearer ${bearer}` },
    }));
    // 404 means the conversation is gone; forget it so it is not restored and polled forever.
    if (res.status === 404) cursor.forget(id);
    if (!res.ok) return null;

    const data = await res.json();
    cursor.advance(data?.cursor);
    return Array.isArray(data?.messages) ? (data.messages as InboundMessage[]) : [];
  } catch {
    return null;
  }
}

// fetch, not EventSource, so the token travels in a header and never lands in URL access logs.
export function openReplyChannel(
  deps: LiveDeps,
  agentId: string,
  onMessage: (message: InboundMessage) => void,
  alive: () => boolean = () => true,
): () => void {
  const { liveBase, cursor, withSession } = deps;
  let stopped = false;
  let controller: AbortController | null = null;
  let failures = 0;

  const dispatch = (message: InboundMessage) => {
    cursor.advance(message.cursor);
    onMessage(message);
  };

  async function drain(body: ReadableStream<Uint8Array>): Promise<boolean> {
    const reader = body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let event = '';
    let delivered = false;

    while (!stopped) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith(':')) continue;
        if (line.startsWith('event: ')) { event = line.slice(7).trim(); continue; }
        if (!line.startsWith('data: ')) continue;

        try {
          const payload = JSON.parse(line.slice(6));
          if (event === 'message') { delivered = true; dispatch(payload as InboundMessage); }
          // busy and error count as failures so a failing endpoint is not retried in a tight loop.
          if (event === 'busy' || event === 'error') failures += 1;
        } catch {
          // A partial line; the rest arrives next.
        }
      }
    }

    return delivered;
  }

  void (async () => {
    while (!stopped && alive()) {
      if (!cursor.conversationId) {
        await sleep(1000);
        continue;
      }

      try {
        controller = new AbortController();
        const query = cursor.cursor ? `?after=${encodeURIComponent(cursor.cursor)}` : '';
        const url = `${liveBase}/${cursor.conversationId}/messages/stream${query}`;
        const signal = controller.signal;

        const res = await withSession(agentId, (bearer) => fetch(url, {
          headers: { Authorization: `Bearer ${bearer}`, Accept: 'text/event-stream' },
          signal,
        }));

        if (!res.ok || !res.body) throw new Error(`channel ${res.status}`);

        // Reset only after a channel that worked (a message, or 30 s open), or polling would never start.
        const openedAt = Date.now();
        const delivered = await drain(res.body);
        if (delivered || Date.now() - openedAt >= HEALTHY_CHANNEL_MS) failures = 0;
      } catch {
        failures += 1;
      }

      if (stopped || !alive()) break;

      const polling = failures >= 2;
      if (polling) {
        for (const message of (await catchUp(deps, agentId)) ?? []) onMessage(message);
      }

      await sleep(reconnectDelayMs(failures, polling));
    }
  })();

  return () => {
    stopped = true;
    controller?.abort();
  };
}

export function reconnectDelayMs(failures: number, polling: boolean): number {
  if (polling) return POLL_INTERVAL_MS;
  if (failures === 0) return MIN_RECONNECT_MS;
  return Math.min(1000 * 2 ** (failures - 1), MAX_BACKOFF_MS);
}
