import { GREETING_MS } from '../config';
import { wireDictation } from './dictation';
import { CONTINUE_PLACEHOLDER, searchBarMarkup, suggestionsFor } from './markup';
import type { BarState, ChatConfig, ChatPanel } from './panel';
import { bindPrivacyNote } from './privacyNote';
import { attachResizeGrip } from './resizeGrip';
import type { Transcript } from './transcript';
import { setHTML } from '../html';
import { attachSidelineDock } from '../dock';

export function buildSearchBar(
  panel: HTMLElement,
  config: ChatConfig,
  transcript: Transcript,
  onClose: () => void,
  onExpand?: () => void,
  onResize?: (state: BarState, greeting: boolean) => void,
  onSize?: (width: number, height: number) => void,
): ChatPanel {
  let state: BarState = 'collapsed';
  setHTML(panel, searchBarMarkup(config));
  bindPrivacyNote(panel);

  const pillForm = panel.querySelector('.sa-sb-pill') as HTMLFormElement;
  const pillTextarea = panel.querySelector('.sa-sb-input') as HTMLTextAreaElement;
  const closeBtn = panel.querySelector('.sa-close-btn') as HTMLButtonElement;
  const messagesEl = panel.querySelector('.sa-fin-messages') as HTMLElement;
  const jumpBtn = panel.querySelector('.sa-sb-jump') as HTMLButtonElement;
  const suggestionButtons = Array.from(
    panel.querySelectorAll<HTMLButtonElement>('.sa-sb-suggestion'),
  );

  const greet = () => { if (config.greeting) messagesEl.appendChild(transcript.bubble('sa-fin-msg-bot', config.greeting)); };
  greet();
  transcript.attach(messagesEl);
  if (onSize) attachResizeGrip(panel.ownerDocument, panel.querySelector('.sa-sb-card') as HTMLElement, false, onSize, 2);

  let hasConversation = transcript.hasConversation();
  if (hasConversation && pillTextarea) pillTextarea.placeholder = CONTINUE_PLACEHOLDER;
  const send = (text: string) => {
    hasConversation = true;
    void transcript.send(text, messagesEl, undefined);
  };

  const syncJump = () => {
    const away = messagesEl.scrollHeight - messagesEl.scrollTop - messagesEl.clientHeight;
    jumpBtn.classList.toggle('visible', away > 48);
  };
  messagesEl.addEventListener('scroll', syncJump);
  jumpBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    messagesEl.scrollTo({ top: messagesEl.scrollHeight, behavior: 'smooth' });
  });

  // The greeting shows on every load, even with a stored conversation, so a live site matches the playground.
  let greeting = false;
  let intro = true;

  const setGreeting = (on: boolean) => {
    greeting = on;
    panel.classList.toggle('greeting', on);
    onResize?.(state, on);
  };

  // An empty box stays one line, or a long placeholder would grow the bar.
  let boxHeight = 0;
  const fit = () => {
    const was = boxHeight;
    pillTextarea.style.height = '';
    if (state !== 'collapsed' && pillTextarea.value) pillTextarea.style.height = `${pillTextarea.scrollHeight}px`;
    boxHeight = pillTextarea.offsetHeight;
    pillForm.classList.toggle('sa-sb-multi', boxHeight > 40);
    return boxHeight !== was;
  };
  const refit = () => { if (fit()) onResize?.(state, greeting); };

  const setState = (next: BarState) => {
    state = next;
    greeting = false;
    panel.classList.remove('collapsed', 'greeting', 'primed', 'expanded');
    panel.classList.add(next);
    fit();
    onResize?.(next, false);
  };

  const settle = () => {
    intro = false;
    if (greeting) setGreeting(false);
  };

  if (intro && config.greeting) setGreeting(true);
  if (intro) {
    setTimeout(() => {
      if (!intro) return;
      intro = false;
      setState(suggestionsFor(config).length ? 'primed' : 'collapsed');
    }, GREETING_MS);
  }

  const prime = () => {
    intro = false;
    if (state === 'expanded') return;
    if (hasConversation) {
      expand();
      pillTextarea.focus();
      return;
    }
    setState('primed');
    pillTextarea.focus();
  };

  const dictation = wireDictation(panel, pillTextarea, () => {
    refit();
    pillTextarea.scrollTop = pillTextarea.scrollHeight;
  }, prime);

  // The channel stays open 30 s after closing, so a quick reopen reuses it instead of hitting the server's cap.
  const LIVE_GRACE_MS = 30_000;
  let stopLiveTimer: ReturnType<typeof setTimeout> | null = null;
  const keepLive = () => {
    if (stopLiveTimer) { clearTimeout(stopLiveTimer); stopLiveTimer = null; }
    transcript.startLive();
  };
  const releaseLiveLater = () => {
    if (stopLiveTimer) clearTimeout(stopLiveTimer);
    stopLiveTimer = setTimeout(() => { stopLiveTimer = null; transcript.stopLive(); }, LIVE_GRACE_MS);
  };

  const expand = (initialQuery?: string) => {
    intro = false;
    if (state !== 'expanded') {
      setState('expanded');
      keepLive();
      onExpand?.();
    }
    // Outside the if: submit fires after focus has already expanded the bar.
    if (initialQuery) {
      dictation?.stop(true);
      send(initialQuery);
    }
  };

  const collapse = () => {
    intro = false;
    // Discard, not stop: a stop refocuses the box, and focus reopens the bar.
    dictation?.stop(true);
    setState('collapsed');
    if (hasConversation) releaseLiveLater(); else transcript.stopLive();
    pillTextarea.blur();
    if (hasConversation) pillTextarea.placeholder = CONTINUE_PLACEHOLDER;
    onClose();
  };

  const takePillQuery = () => {
    const q = pillTextarea.value.trim();
    pillTextarea.value = '';
    refit();
    return q;
  };

  panel.addEventListener('pointerdown', (e) => {
    if (panel.classList.contains('sa-docked-sideline')) return;
    const target = e.target as HTMLElement;
    // The greeting opens on click instead: focus given on pointerdown is lost to the press.
    if (target.closest('.sa-sb-greet')) return;
    if (
      state !== 'collapsed'
      && !target.closest('.sa-sb-card, .sa-sb-suggestion, .sa-sb-pill')
    ) {
      collapse();
      return;
    }
    if (state !== 'collapsed') return;
    if (target.closest('.sa-sb-card, .sa-sb-suggestion')) return;
    // The greeting makes the stage taller than the bar, so a press beside it is really on the page.
    if (greeting && !target.closest('.sa-sb-pill')) {
      settle();
      return;
    }
    // Do NOT call prime() here — we don't yet know if this is a tap or a drag.
    // prime() is called on confirmed click (pillForm click handler below).
  });
  panel.querySelectorAll('.sa-fin-person-link').forEach((link) => link.addEventListener('click', (e) => {
    e.preventDefault();
    e.stopPropagation();
    expand();
    void transcript.requestPerson();
  }));

  pillForm.addEventListener('click', () => {
    if (!panel.classList.contains('sa-docked-sideline')) prime();
  });
  panel.querySelector('.sa-sb-greet')?.addEventListener('click', prime);
  pillTextarea.addEventListener('focus', () => {
    if (!panel.classList.contains('sa-docked-sideline') && !pillForm.classList.contains('sa-dragging')) prime();
  });
  pillTextarea.addEventListener('input', refit);

  const iframeEl = panel.ownerDocument.defaultView?.frameElement as HTMLElement | null;
  let cleanupDock: (() => void) | null = null;
  if (pillForm && iframeEl) {
    cleanupDock = attachSidelineDock({
      dragEl: pillForm,
      targetEl: iframeEl,
      isInsideIframe: true,
      baseTransform: 'translateX(-50%)',
      canDrag: () => state !== 'expanded',
      onDock: (docked, side) => {
        panel.classList.toggle('sa-docked-sideline', docked);
        panel.classList.toggle('sa-docked-left', docked && side === 'left');
        panel.classList.toggle('sa-docked-right', docked && side === 'right');
        if (docked) {
          settle();
        }
      },
      onClick: () => {
        if (!panel.classList.contains('sa-docked-sideline') && state === 'collapsed') {
          prime();
        }
      },
    });
  }

  const ask = () => {
    if (transcript.busy()) return;
    dictation?.stop(true);
    const question = takePillQuery();
    if (question) expand(question);
    else prime();
  };
  pillForm.addEventListener('submit', (e) => { e.preventDefault(); ask(); });
  // While an answer streams the button stops it; Enter still only sends.
  pillForm.querySelector('.sa-sb-submit')?.addEventListener('click', (e) => {
    if (!transcript.busy()) return;
    e.preventDefault();
    transcript.stop();
  });
  pillTextarea.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      ask();
    }
  });

  for (const chip of suggestionButtons) {
    chip.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      expand((chip.textContent || '').trim());
    });
  }

  closeBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    collapse();
  });

  panel.querySelector('.sa-fin-new')?.addEventListener('click', () => {
    if (!transcript.reset()) return;
    hasConversation = false;
    pillTextarea.placeholder = config.placeholder;
    greet();
    syncJump();
    pillTextarea.focus();
  });

  return {
    element: panel,
    close: () => { if (state !== 'collapsed') collapse(); else settle(); },
    resume: transcript.startLive,
    suspend: transcript.stopLive,
    destroy: () => { cleanupDock?.(); },
  };
}
