import type { AgentResponse, InboundMessage, WidgetApi } from '../transport';
import { createCards } from './cards';
import { createHistory, keepMessage, readHistory, writeHistory } from './history';
import { COULD_NOT_REACH_A_PERSON, ICONS, noteMarkup } from './markup';
import { createTurn } from './turn';
import type { Trust } from './trail';
import { setHTML } from '../html';

export interface Transcript {
  bubble(className: string, text: string, meta?: string): HTMLElement;
  send(text: string, target: HTMLElement, meta: string | undefined): Promise<void>;
  busy(): boolean;
  stop(): void;
  attach(target: HTMLElement): void;
  startLive(): void;
  stopLive(): void;
  hasConversation(): boolean;
  requestPerson(): Promise<void>;
  reset(): boolean;
}

export function createTranscript(
  doc: Document,
  api: WidgetApi,
  agentId: string,
  onBusy?: (busy: boolean) => void,
  trust?: Trust,
): Transcript {
  let processing = false;
  const setBusy = (busy: boolean) => { processing = busy; onBusy?.(busy); };
  // Ticket id to its card, so a later hand-off points at the open card instead of adding one.
  const cards = new Map<string, HTMLElement>();
  let asking = false;

  let closeChannel: (() => void) | null = null;
  let liveTarget: HTMLElement | null = null;
  const seen = new Set<string>();

  const live = doc.createElement('div');
  live.className = 'sa-sr';
  live.setAttribute('aria-live', 'polite');
  doc.body.appendChild(live);
  const announce = (text: string) => { live.textContent = text.replace(/[*_`#]/g, ''); };
  const [bubble, exchange, stop] = createTurn(doc, api, agentId, setBusy, actionsFor, announce, trust);
  const [iconButton, thanksCard, offerCard, personCard] = createCards(doc, api, agentId, cards, announce, requestPerson);
  const [drawHistory, dropHistory] = createHistory(doc, bubble, seen);

  // Only human replies are drawn here: the visitor's messages and AI answers are already on screen.
  function renderInbound(message: InboundMessage) {
    keepMessage(agentId, api.getConversationId(), message);
    if (!liveTarget || seen.has(message.id) || !message.from_human) return;
    seen.add(message.id);

    liveTarget.appendChild(
      bubble('sa-fin-msg-bot', message.content, 'Support agent • a person • just now'),
    );
    liveTarget.scrollTop = liveTarget.scrollHeight;
    announce(`A person replied: ${message.content}`);
  }

  // Set once the screen holds this conversation, so startLive does not draw it a second time.
  let restored = false;
  async function restoreHistory(target: HTMLElement) {
    const id = api.getConversationId();
    drawHistory(target, readHistory(agentId, id));
    const messages = await api.history(agentId);
    // The conversation was forgotten or replaced while loading.
    if (api.getConversationId() !== id) return dropHistory();
    if (!messages || restored) return;
    restored = true;
    drawHistory(target, messages);
    writeHistory(agentId, id, messages);
  }

  function actionsFor(response: AgentResponse): HTMLElement {
    const row = doc.createElement('div');
    row.className = 'sa-fin-actions';

    const escalation = (response.escalation || null) as
      { ticket_id?: string | null; offer?: boolean; human_available?: boolean } | null;

    // An offer writes nothing until the visitor says yes.
    if (escalation?.offer) {
      row.appendChild(offerCard(Boolean(escalation.human_available), row));
      return row;
    }

    if (response.response_type === 'escalate' || response.escalation) {
      const ticket = String(escalation?.ticket_id || '');
      if (!ticket || !cards.has(ticket)) row.appendChild(personCard(ticket, undefined, escalation?.human_available ? 'here' : 'email'));
      return row;
    }

    const runRef = response.run_ref || '';
    if (runRef) {
      const rate = doc.createElement('div');
      rate.className = 'sa-fin-rate';
      const up = iconButton('sa-fin-rate-btn', ICONS.thumb, 'This answer helped');
      const down = iconButton('sa-fin-rate-btn sa-flip', ICONS.thumb, 'This answer did not help');
      rate.append(up, down);
      row.appendChild(rate);
      up.setAttribute('aria-pressed', 'false');
      down.setAttribute('aria-pressed', 'false');
      const settleRating = (which: 'up' | 'down') => {
        up.classList.toggle('on', which === 'up');
        down.classList.toggle('on', which === 'down');
        up.setAttribute('aria-pressed', String(which === 'up'));
        down.setAttribute('aria-pressed', String(which === 'down'));
        up.disabled = down.disabled = false;
      };
      up.addEventListener('click', () => {
        settleRating('up');
        row.querySelector('.sa-fin-note')?.remove();
        void api.rate(agentId, runRef, 'up');
      });
      down.addEventListener('click', () => {
        settleRating('down');
        void api.rate(agentId, runRef, 'down');
        if (row.querySelector('.sa-fin-note')) return;
        const note = doc.createElement('form');
        note.className = 'sa-fin-note';
        setHTML(note, noteMarkup());
        row.appendChild(note);
        const input = note.querySelector('input') as HTMLInputElement;
        input.focus();
        note.addEventListener('submit', (e) => {
          e.preventDefault();
          const text = input.value.trim();
          void api.rate(agentId, runRef, 'down', text);
          note.replaceWith(thanksCard(text));
        });
        note.querySelector('.sa-fin-note-person')?.addEventListener('click', () => {
          note.replaceWith(personCard('', undefined, 'pending'));
          void requestPerson(row);
        });
      });
    }

    const follow = (response.follow_up_question || '').trim();
    // Skip a chip that repeats the answer: tapping it would send the agent's own words back.
    const answered = (response.message || '').trim();
    const same = follow && answered
      && follow.replace(/\s+/g, ' ').toLowerCase() === answered.replace(/\s+/g, ' ').toLowerCase();
    if (follow && !same) {
      const chip = doc.createElement('button');
      chip.type = 'button';
      chip.className = 'sa-fin-followup';
      chip.textContent = follow;
      chip.title = 'Ask this';
      chip.addEventListener('click', () => {
        chip.remove();
        if (liveTarget) void send(follow, liveTarget, undefined);
      });
      row.appendChild(chip);
    }
    return row;
  }

  // The waiting card is always replaced, so a failure is never hidden; a second press points at the open card.
  async function requestPerson(anchor: HTMLElement | null) {
    const target = liveTarget;
    if (!target) return;
    if (!api.hasConversation()) {
      const first = 'Ask your question first — a person picks up from the conversation.';
      target.appendChild(bubble('sa-fin-msg-bot', first));
      announce(first);
      return;
    }
    const placeholder = anchor?.querySelector('.sa-fin-person');
    const shown = [...cards.values()].reverse().find((card) => target.contains(card));
    if (asking || shown) {
      placeholder?.remove();
      if (shown) pointAt(shown);
      return;
    }
    asking = true;
    const waiting = personCard('', undefined, 'pending');
    if (placeholder) placeholder.replaceWith(waiting); else target.appendChild(waiting);
    target.scrollTop = target.scrollHeight;

    try {
      const result = await api.requestPerson(agentId);
      if (!liveTarget) return;
      if (!result || !result.ticket_id) {
        const message = result?.error || COULD_NOT_REACH_A_PERSON;
        waiting.classList.remove('sa-fin-person');
        waiting.textContent = message;
        announce(message);
        return;
      }
      const existing = cards.get(result.ticket_id);
      if (existing && target.contains(existing)) {
        waiting.remove();
        pointAt(existing);
        return;
      }
      waiting.replaceWith(personCard(result.ticket_id, result.message, result.human_available ? 'here' : 'email'));
      target.scrollTop = target.scrollHeight;
    } finally {
      asking = false;
    }
  }

  function pointAt(card: HTMLElement) {
    card.scrollIntoView?.({ block: 'nearest' });
    (card.querySelector('input') as HTMLInputElement | null)?.focus();
  }

  async function send(text: string, target: HTMLElement, meta: string | undefined) {
    if (!text || processing) return;
    restored = true;

    const userWrap = doc.createElement('div');
    userWrap.className = 'sa-fin-msg-user-wrap';
    const userBody = doc.createElement('div');
    userBody.className = 'sa-fin-msg-user';
    userBody.textContent = text;
    userWrap.appendChild(userBody);
    target.appendChild(userWrap);

    await exchange(text, target, meta);
  }

  function startLive() {
    if (closeChannel) return;
    let stopped = false;
    closeChannel = () => { stopped = true; };
    void (async () => {
      if (!restored && liveTarget && api.hasConversation()) void restoreHistory(liveTarget);
      else for (const message of (await api.catchUp(agentId)) ?? []) renderInbound(message);
      if (!stopped) closeChannel = api.openReplyChannel(agentId, renderInbound, () => !!doc.defaultView);
    })();
  }

  function stopLive() {
    closeChannel?.();
    closeChannel = null;
  }

  return {
    bubble,
    busy: () => processing,
    stop,
    requestPerson: () => requestPerson(null),
    attach(target: HTMLElement) { liveTarget = target; },

    send,
    startLive,
    stopLive,
    hasConversation: () => api.hasConversation(),

    reset() {
      // Refused mid-answer: the reply would land on the new conversation's screen.
      if (processing) return false;
      const live = !!closeChannel;
      stopLive();
      api.forget();
      seen.clear();
      cards.clear();
      restored = true;
      if (liveTarget) liveTarget.textContent = '';
      if (live) startLive();
      return true;
    },
  };
}
