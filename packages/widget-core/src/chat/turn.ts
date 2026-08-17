import type { AgentResponse, WidgetApi } from '../transport';
import { NO_ANSWER_NOTICE, STOPPED_NOTICE, UNDELIVERED_NOTICE, setRichText } from './markup';
import { readStep, trailFor, type Step, type Trust } from './trail';
import { createWorking } from './working';

function actionable(err: Error): boolean {
  const text = err?.message || '';
  return /not registered|Register it|rotated|Too many messages|Busier|too long/i.test(text);
}

export function createTurn(
  doc: Document,
  api: WidgetApi,
  agentId: string,
  setBusy: (busy: boolean) => void,
  actionsFor: (response: AgentResponse) => HTMLElement,
  announce: (text: string) => void,
  trust: Trust = { showSources: true, showActivity: true },
) {
  let current: AbortController | null = null;

  function bubble(className: string, text: string, meta?: string): HTMLElement {
    const wrap = doc.createElement('div');
    wrap.className = 'sa-fin-msg-bot-wrap';

    const body = doc.createElement('div');
    body.className = className;
    setRichText(body, text);
    wrap.appendChild(body);

    if (meta) {
      const metaEl = doc.createElement('div');
      metaEl.className = 'sa-fin-msg-meta';
      metaEl.textContent = meta;
      wrap.appendChild(metaEl);
    }
    return wrap;
  }

  async function exchange(text: string, target: HTMLElement, meta: string | undefined) {
    const turn = (current = new AbortController());
    setBusy(true);
    target.scrollTop = target.scrollHeight;

    const working = createWorking(doc, announce);
    target.appendChild(working.el);
    target.scrollTop = target.scrollHeight;
    const steps: Step[] = [];

    let answer = '';
    let answerEl: HTMLElement | null = null;

    let shown = '';
    let pending = '';
    let pendingDraft = false;
    let revealTimer: number | null = null;
    let perFrame = 2;
    const REVEAL_MS = 450;

    const paint = (content: string, asDraft: boolean) => {
      if (!answerEl) {
        const wrap = bubble('sa-fin-msg-bot', content, meta);
        answerEl = wrap.firstElementChild as HTMLElement;
        target.appendChild(wrap);
        wrap.appendChild(working.el);
      } else {
        setRichText(answerEl, content);
      }
      answerEl.classList.toggle('sa-fin-msg-draft', asDraft);

      target.scrollTop = target.scrollHeight;
    };

    const step = () => {
      revealTimer = null;
      if (shown.length >= pending.length && pending.startsWith(shown)) {
        shown = pending;
        paint(shown, pendingDraft);
        return;
      }
      if (!pending.startsWith(shown)) shown = pending;
      shown = pending.slice(0, shown.length + perFrame);
      paint(shown, pendingDraft || shown.length < pending.length);
      revealTimer = doc.defaultView?.requestAnimationFrame(step) ?? null;
    };

    const show = (content: string, asDraft: boolean) => {
      pending = content;
      pendingDraft = asDraft;
      const left = pending.startsWith(shown) ? pending.length - shown.length : pending.length;
      perFrame = Math.max(2, Math.ceil(left / (REVEAL_MS / 16)));
      if (revealTimer === null) step();
    };

    const settle = () => {
      if (revealTimer !== null) doc.defaultView?.cancelAnimationFrame(revealTimer);
      revealTimer = null;
      if (pending && shown !== pending) { shown = pending; paint(shown, pendingDraft); }
    };

    const finish = (notice?: string, response?: AgentResponse) => {
      const ms = working.stop();
      if (notice) settle();
      if (pendingDraft && answerEl) {
        if (revealTimer !== null) doc.defaultView?.cancelAnimationFrame(revealTimer);
        revealTimer = null;
        (answerEl.parentElement ?? answerEl).remove();
        answer = '';
      }
      const trail = !notice && answer && response ? trailFor(doc, steps, response, ms, trust) : null;
      if (trail) working.el.replaceWith(trail);
      else working.el.remove();
      if (notice) target.appendChild(bubble('sa-fin-msg-bot', notice, meta));
      if (!notice && answer && response) target.appendChild(actionsFor(response));
      target.scrollTop = target.scrollHeight;
      announce(notice || answer);
      setBusy(false);
    };

    try {
      await api.sendAgentMessage(text, agentId, {
        onStatus: (line) => { working.say(line); target.scrollTop = target.scrollHeight; },
        onStep: (raw) => {
          const step = readStep(raw);
          if (step && raw.live === true) { working.step(step); target.scrollTop = target.scrollHeight; }
          else if (step) steps.push(step);
        },
        onDraft: (content) => show(content, true),
        onChunk: (chunk: string) => {
          answer = pendingDraft ? chunk : answer + chunk;
          show(answer, false);
        },
        onDone: (response) => finish(answer ? undefined : NO_ANSWER_NOTICE, response),
        // Only errors a merchant can fix show their own wording; anything else gets the generic notice.
        onError: (err) => finish(turn.signal.aborted ? STOPPED_NOTICE : actionable(err) ? err.message : UNDELIVERED_NOTICE),
      }, turn.signal);
    } catch {
      finish(turn.signal.aborted ? STOPPED_NOTICE : UNDELIVERED_NOTICE);
    }
  }

  return [bubble, exchange, () => current?.abort()] as const;
}
