const SESSION_KEY = 'sa_widget_session_id';

const CONVERSATION_KEY = 'sa_widget_conversation_id';
const CURSOR_KEY = 'sa_widget_cursor';
export const HISTORY_KEY = 'sa_widget_history';

export function readStored(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}

export function writeStored(key: string, value: string): void {
  try { localStorage.setItem(key, value); } catch { /* a failed write is not worth a broken widget */}
}

export const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

export const POLL_INTERVAL_MS = 5000;

export const MAX_BACKOFF_MS = 30000;

export const MIN_RECONNECT_MS = 250;

let visitorId: string | null = null;

export function getSessionId(): string {
  // Also cached in memory: where storage is blocked, every read would otherwise mint a new id.
  if (visitorId) return visitorId;
  const id = readStored(SESSION_KEY)
    || crypto.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  writeStored(SESSION_KEY, id);
  return (visitorId = id);
}

export interface ConversationCursor {
  readonly conversationId: string | null;
  readonly cursor: string | null;
  remember(id: string | null): void;
  advance(next: string | null | undefined): void;
  forget(id?: string | null): void;
}

export function createConversationCursor(): ConversationCursor {
  let conversationId = readStored(CONVERSATION_KEY) || null;
  let cursor = readStored(CURSOR_KEY);

  return {
    get conversationId() { return conversationId; },
    get cursor() { return cursor; },

    remember(id: string | null) {
      if (!id || id === conversationId) return;
      conversationId = id;
      writeStored(CONVERSATION_KEY, id);
      cursor = null;
      writeStored(CURSOR_KEY, '');
    },

    advance(next: string | null | undefined) {
      if (!next) return;
      cursor = next;
      writeStored(CURSOR_KEY, next);
    },

    // With an id, forgets only that conversation, so a late 404 cannot drop its replacement.
    forget(id?: string | null) {
      if (id && id !== conversationId) return;
      conversationId = cursor = null;
      writeStored(CONVERSATION_KEY, '');
      writeStored(CURSOR_KEY, '');
      writeStored(HISTORY_KEY, '');
    },
  };
}

export type WithSession = (
  agentId: string,
  send: (bearer: string) => Promise<Response>,
) => Promise<Response>;

export function waitFor(retryAfter: string | null): Promise<void> {
  const seconds = Number(retryAfter);
  const delay = Number.isFinite(seconds) && seconds > 0 ? Math.min(seconds, 15) : 3;
  return new Promise((resolve) => setTimeout(resolve, delay * 1000));
}

async function openSession(sessionEndpoint: string, credential: string): Promise<string> {
  const body = {
    ...(credential.startsWith('wk_') ? { key: credential } : { agent_id: credential }),
    visitor: getSessionId(),
  };

  const attempt = () => fetch(sessionEndpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

  let res = await attempt();

  if (res.status === 503 || res.status === 429) {
    await waitFor(res.headers.get('Retry-After'));
    res = await attempt();
  }

  if (!res.ok) {
    if (res.status === 503 || res.status === 429) {
      throw new Error('Support is busier than usual right now. Please try again in a moment.');
    }
    if (res.status === 403) {
      throw new Error(
        'This site is not registered for the support agent. Add the domain in ' +
        'the dashboard under Settings › Deploy.',
      );
    }
    if (res.status === 404) {
      throw new Error(
        'This support agent key is not recognised. If you rotated it recently, ' +
        'copy the new snippet from the dashboard under Settings › Deploy.',
      );
    }
    throw new Error(`Could not start a support session (${res.status})`);
  }

  const data = await res.json();
  if (!data?.token) throw new Error('Session response carried no token');
  return data.token as string;
}

// The token stays in memory only, since storing it would make it easier to steal.
export function createWithSession(sessionEndpoint: string): WithSession {
  // One shared handshake, so parallel first requests do not use up the per-IP session limit.
  let token: Promise<string> | null = null;
  const mint = (agentId: string) => (token = openSession(sessionEndpoint, agentId)
    .catch((err) => { token = null; throw err; }));

  return async function withSession(agentId, send) {
    const used = token ?? mint(agentId);
    let res = await send(await used);
    // On a 401, re-mint once, unless another request already replaced the refused token.
    if (res.status === 401) res = await send(await (token === used ? mint(agentId) : token ?? mint(agentId)));
    return res;
  };
}
