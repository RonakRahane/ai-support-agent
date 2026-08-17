// The server's copy of the conversation loads afterwards and wins.

import type { InboundMessage } from '../transport';
import { HISTORY_KEY, readStored, writeStored } from '../transport/session';

// Keyed by agent too: the dashboard previews every agent on one origin.
export function readHistory(agentId: string, conversationId: string | null): InboundMessage[] {
  try {
    const saved = JSON.parse(readStored(HISTORY_KEY) || '{}');
    return saved.a === agentId && saved.c === conversationId
      && saved.m.every((m: InboundMessage) => typeof m.content === 'string') ? saved.m : [];
  } catch {
    return [];
  }
}

export function writeHistory(agentId: string, conversationId: string | null, messages: InboundMessage[]): void {
  writeStored(HISTORY_KEY, JSON.stringify({ a: agentId, c: conversationId, m: messages.slice(-20) }));
}

// A message delivered twice is stored twice but drawn once, since drawn ids are skipped.
export function keepMessage(agentId: string, conversationId: string | null, message: InboundMessage): void {
  writeHistory(agentId, conversationId, [...readHistory(agentId, conversationId), message]);
}

type Bubble = (className: string, text: string, meta?: string) => HTMLElement;

export function createHistory(doc: Document, bubble: Bubble, seen: Set<string>) {
  // A display: contents box keeps restored messages above anything that arrives before the server's copy.
  const box = doc.createElement('div');
  box.style.display = 'contents';

  function draw(target: HTMLElement, messages: InboundMessage[]) {
    if (!box.parentElement) target.appendChild(box);
    let at = box.firstChild;
    for (const message of messages) {
      if (seen.has(message.id)) {
        at = null;
        continue;
      }
      seen.add(message.id);
      let node: HTMLElement;
      if (message.role === 'user') {
        node = doc.createElement('div');
        node.className = 'sa-fin-msg-user-wrap';
        const body = doc.createElement('div');
        body.className = 'sa-fin-msg-user';
        body.textContent = message.content;
        node.appendChild(body);
      } else {
        node = bubble('sa-fin-msg-bot', message.content, message.from_human ? 'Support agent • a person' : undefined);
      }
      box.insertBefore(node, at);
    }
    if (messages.length) target.scrollTop = target.scrollHeight;
  }

  return [draw, () => box.remove()] as const;
}
