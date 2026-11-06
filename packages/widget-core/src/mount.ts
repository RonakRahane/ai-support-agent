// Fetches nothing, so the storefront and the dashboard preview can share it.

import { suggestionsFor } from './chat/markup';
import { createChatPanel, type ChatPanel } from './chat/panel';
import { gooAllowed, playGoo } from './goo';
import { trackGlass, type Glass } from './glass';
import { BUBBLE_PANEL, GREETING_MS, SEARCH_CARD, STAGE_PAD, type ResolvedWidget } from './config';
import { animateBlobFace, blobSvg, getIconSvg, governBlobMotion } from './launcher';
import { getBubbleStyles, getWidgetStyles } from './styles';
import { setHTML } from './html';
import type { WidgetApi } from './transport';

export interface MountOptions {
  doc: Document;
  design: ResolvedWidget;
  agentId: string;
  api: WidgetApi;
}

export const CSP_HELP =
  'If this page sends a Content-Security-Policy, it must allow the widget script in script-src, ' +
  "the API in connect-src, 'unsafe-inline' in style-src, and, if it limits Trusted Types, the policy support-widget.";

const CHIP = 40, GAP = 8, PAD = 12;

export function primedHeight(design: Pick<ResolvedWidget, 'barHeight' | 'suggestions' | 'showSuggestions'>): number {
  const rows = suggestionsFor(design).length;
  const chips = rows ? rows * CHIP + (rows - 1) * GAP + PAD : 0;
  return design.barHeight + 8 + chips;
}

export function greetingHeight(design: Pick<ResolvedWidget, 'barHeight'>): number {
  return design.barHeight + 8 + CHIP + PAD;
}

function buildLauncher(doc: Document, design: ResolvedWidget): HTMLElement {
  const bubble = doc.createElement('div');
  bubble.id = 'sa-widget-bubble';
  bubble.setAttribute('role', 'button');
  bubble.setAttribute('tabindex', '0');
  bubble.setAttribute('aria-label', `Open ${design.agentName}`);

  setHTML(bubble, design.style === 'blob'
    ? blobSvg(design)
    : `<div id="sa-widget-bubble-inner">
         <div id="sa-widget-bubble-icon">${getIconSvg(design.icon, design.iconColor)}</div>
       </div>`);

  doc.body.appendChild(bubble);

  if (design.style === 'blob') {
    governBlobMotion(bubble);
    animateBlobFace(doc, bubble);
  }
  return bubble;
}

export function mountWidget({ doc, design, agentId, api }: MountOptions): () => void {
  const win = doc.defaultView ?? window;
  const isSearchBar = design.layout === 'search-bar';

  let isOpen = false;
  let chatInitialized = false;
  let panel: ChatPanel | null = null;
  let glass: Glass | null = null;

  const styleEl = doc.createElement('style');
  styleEl.id = 'sa-widget-styles';
  styleEl.textContent = getBubbleStyles(design);
  doc.head.appendChild(styleEl);

  const rings: HTMLElement[] = [];
  if (design.rings && !isSearchBar) {
    for (const id of ['sa-widget-ring-1', 'sa-widget-ring-2']) {
      const ring = doc.createElement('div');
      ring.id = id;
      doc.body.appendChild(ring);
      rings.push(ring);
    }
  }

  const triggerEl: HTMLElement | null = isSearchBar ? null : buildLauncher(doc, design);

  const iframe = doc.createElement('iframe');
  iframe.id = 'sa-widget-iframe';
  const pin = (prop: string, value: string) => iframe.style.setProperty(prop, value, 'important');
  if (isSearchBar) {
    iframe.classList.add('search-bar-mode');
    pin('width', `${design.barWidth + 2 * STAGE_PAD}px`);
    pin('max-width', `calc(90vw + ${2 * STAGE_PAD}px)`);
  }
  iframe.title = design.agentName;

  const SIZE_KEY = isSearchBar ? 'sa_widget_card_size' : 'sa_widget_panel_size';
  const bounds = isSearchBar ? SEARCH_CARD : BUBBLE_PANEL;
  const gutter = design.offset * 2 + 8;
  let dragging: ReturnType<typeof setTimeout> | undefined;
  function applyPanelSize(width: number, height: number, remember: boolean) {
    // Never capped below the default width, so a phone keeps its full-width panel.
    const maxW = isSearchBar
      ? Math.min(SEARCH_CARD.maxWidth, win.innerWidth * 0.9)
      : Math.min(win.innerWidth - gutter, Math.max(BUBBLE_PANEL.width, win.innerWidth * BUBBLE_PANEL.maxWidthShare));
    const maxH = isSearchBar ? Math.min(SEARCH_CARD.maxHeight, win.innerHeight * 0.85) : win.innerHeight - gutter;
    const w = Math.round(Math.min(maxW, Math.max(bounds.minWidth, width)));
    const h = Math.round(Math.min(maxH, Math.max(bounds.minHeight, height)));
    pin('width', `${w}px`);
    pin('height', `${h}px`);
    if (remember) {
      pin('transition', 'none');
      clearTimeout(dragging);
      dragging = setTimeout(() => pin('transition', ''), 250);
      try { win.localStorage.setItem(SIZE_KEY, `${w}x${h}`); } catch { /* private mode: the size lasts the visit */}
    }
  }
  function restoreSize() {
    if (win.innerWidth <= 900) return;
    let stored: string | null = null;
    try { stored = win.localStorage.getItem(SIZE_KEY); } catch { /* unreadable storage: the default size applies */}
    const m = /^(\d+)x(\d+)$/.exec(stored || '');
    if (m) applyPanelSize(Number(m[1]), Number(m[2]), false);
  }
  if (!isSearchBar) restoreSize();
  iframe.setAttribute('loading', 'lazy');
  doc.body.appendChild(iframe);

  function initChat() {
    if (chatInitialized || !iframe.contentDocument) return;
    try {
      buildChat(iframe.contentDocument);
    } catch (err) {
      console.error(`[support-widget] stopped — ${CSP_HELP} (${err instanceof Error ? err.message : err})`);
      destroy();
    }
  }

  function buildChat(iframeDoc: Document) {
    // Chrome paints an iframe opaque when its color scheme differs from the host's, so copy the host's.
    const hostScheme = win.getComputedStyle(doc.documentElement).colorScheme || 'normal';
    iframeDoc.documentElement.style.colorScheme = hostScheme;
    iframe.style.colorScheme = hostScheme;

    const iframeStyle = iframeDoc.createElement('style');
    iframeStyle.textContent = getWidgetStyles(design);
    iframeDoc.head.appendChild(iframeStyle);

    panel = createChatPanel(
      iframeDoc,
      api,
      { ...design, agentId },
      () => {
        if (!isSearchBar) {
          setOpen(false);
        } else {
          isOpen = false;
          iframe.classList.remove('open');
        }
      },
      () => { isOpen = true; iframe.classList.add('open'); },
      (state, greeting) => {
        const tall = state === 'primed' || greeting;
        const grow = (iframeDoc.querySelector<HTMLElement>('.sa-sb-pill')?.offsetHeight ?? 0) - design.barHeight;
        iframe.classList.toggle('primed', tall);
        iframe.classList.toggle('open', state === 'expanded');
        glass?.show(state === 'expanded');
        if (state === 'collapsed') {
          // Freeze iframe at its exact current size (width + height) for the duration of the
          // card fade. Without this, width snaps to pill width immediately (looks like mobile)
          // and on mobile the height snaps too (restoreSize skips on mobile).
          const w = iframe.offsetWidth;
          const h = iframe.offsetHeight;
          iframe.style.setProperty('transition', 'none', 'important');
          iframe.style.setProperty('width', `${w}px`, 'important');
          iframe.style.setProperty('height', `${h}px`, 'important');
          setTimeout(() => {
            pin('width', `${design.barWidth + 2 * STAGE_PAD}px`);
            pin('height', '');
            setTimeout(() => iframe.style.removeProperty('transition'), 50);
          }, 160);
        } else {
          pin('width', state === 'expanded' ? '' : `${design.barWidth + 2 * STAGE_PAD}px`);
          pin('height', tall ? `${(state === 'primed' ? primedHeight(design) + Math.max(0, grow) : greetingHeight(design)) + 2 * STAGE_PAD}px` : '');
        }
        if (state === 'expanded') restoreSize();
      },
      (width, height) => applyPanelSize(width, height, true),
    );

    iframeDoc.body.appendChild(panel.element);
    if (isSearchBar && design.panelSurface === 'glass') glass = trackGlass(doc, iframe, panel.element.querySelector('.sa-sb-card') as HTMLElement);

    const mounted = panel.element;
    if (!isSearchBar) win.requestAnimationFrame(() => mounted.classList.add('open'));
    chatInitialized = true;

    iframeDoc.addEventListener('keydown', onEscape);
  }

  function ensureChat() {
    if (iframe.contentDocument?.readyState === 'complete') {
      initChat();
      return;
    }
    iframe.addEventListener('load', initChat, { once: true });
    // Same-document iframes can load before the listener attaches; a second try covers that.
    win.setTimeout(initChat, 50);
  }

  let stopGoo: (() => void) | null = null;

  function setOpen(open: boolean) {
    const focusWasInside = doc.activeElement === iframe;
    const goo = gooAllowed(win);
    isOpen = open;
    iframe.classList.toggle('sa-goo', goo);
    iframe.classList.toggle('open', open);
    stopGoo?.();
    stopGoo = goo ? playGoo(doc, iframe, triggerEl, design, open, () => isOpen) : null;

    if (open) {
      dropGreeting();
      if (triggerEl && !goo) triggerEl.style.display = 'none';
      for (const ring of rings) ring.style.display = 'none';
      ensureChat();
      panel?.resume();
      win.requestAnimationFrame(() => iframe.contentDocument?.querySelector<HTMLElement>('[aria-label="Ask a question"]')?.focus());
      return;
    }

    panel?.suspend();

    win.setTimeout(() => {
      if (isOpen) return;
      if (triggerEl) triggerEl.style.display = '';
      for (const ring of rings) ring.style.display = '';
      if (focusWasInside) triggerEl?.focus();
    }, 220);
  }

  // Listened for in both documents: the iframe and the page do not share key events.
  function onEscape(e: KeyboardEvent) {
    if (e.key !== 'Escape') return;
    if (isSearchBar) panel?.close();
    else if (isOpen) setOpen(false);
  }

  function onVisibility() {
    if (!isOpen) return;
    if (doc.hidden) panel?.suspend();
    else panel?.resume();
  }

  const onOutside = () => panel?.close();

  // Hidden from screen readers: the panel repeats the greeting as its first message.
  let greetEl: HTMLElement | null = null;
  let greetTimer: ReturnType<typeof setTimeout> | undefined;
  function dropGreeting() {
    clearTimeout(greetTimer);
    greetEl?.remove();
    greetEl = null;
  }
  if (triggerEl && design.greeting) {
    const greet = doc.createElement('div');
    greet.id = 'sa-widget-greet';
    greet.setAttribute('aria-hidden', 'true');
    greet.textContent = design.greeting;
    greet.addEventListener('click', () => setOpen(true));
    doc.body.appendChild(greet);
    greetEl = greet;
    greetTimer = setTimeout(() => {
      greet.classList.add('out');
      greetTimer = setTimeout(dropGreeting, 260);
    }, GREETING_MS);
  }

  function destroy() {
    panel?.suspend();
    doc.removeEventListener('keydown', onEscape);
    doc.removeEventListener('pointerdown', onOutside);
    doc.removeEventListener('visibilitychange', onVisibility);
    dropGreeting();
    stopGoo?.();
    for (const el of [styleEl, triggerEl, iframe, glass, ...rings]) el?.remove();
  }

  if (isSearchBar) {
    ensureChat();
  } else if (triggerEl) {
    triggerEl.addEventListener('click', () => setOpen(!isOpen));
    triggerEl.addEventListener('keydown', (e: KeyboardEvent) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        setOpen(!isOpen);
      }
    });
  }

  doc.addEventListener('keydown', onEscape);
  doc.addEventListener('visibilitychange', onVisibility);

  if (isSearchBar) {
    doc.addEventListener('pointerdown', onOutside);
  }

  return destroy;
}
