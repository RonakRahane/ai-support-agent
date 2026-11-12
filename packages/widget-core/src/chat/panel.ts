import type { ResolvedWidget } from '../config';
import type { WidgetApi } from '../transport';
import { createTranscript } from './transcript';
import { buildBubble } from './bubblePanel';
import { buildSearchBar } from './searchBar';

export { bindPrivacyNote } from './privacyNote';
export { attachResizeGrip } from './resizeGrip';

export type ChatConfig = ResolvedWidget & { agentId: string };

export type BarState = 'collapsed' | 'primed' | 'expanded';

export interface ChatPanel {
  element: HTMLElement;
  close: () => void;
  resume: () => void;
  // Drops the live channel while closed, so idle visitors do not hold server connections open.
  suspend: () => void;
  destroy?: () => void;
}

export function createChatPanel(
  doc: Document,
  api: WidgetApi,
  config: ChatConfig,
  onClose: () => void,
  onExpand?: () => void,
  onResize?: (state: BarState, greeting: boolean) => void,
  onSize?: (width: number, height: number) => void,
): ChatPanel {
  const isSearchBar = config.layout === 'search-bar';

  const panel = doc.createElement('div');
  panel.className = isSearchBar ? 'sa-panel-searchbar collapsed' : 'sa-panel-fin';
  const transcript = createTranscript(doc, api, config.agentId, (busy) => {
    panel.querySelectorAll<HTMLButtonElement>('.sa-fin-new').forEach((b) => { b.disabled = busy; });
    panel.querySelectorAll<HTMLButtonElement>('.sa-fin-send-btn, .sa-sb-submit').forEach((b) => {
      b.classList.toggle('sa-stop', busy);
      b.setAttribute('aria-label', busy ? 'Stop' : 'Send');
      b.disabled = !busy && b.classList.contains('inactive');
    });
  }, config);

  return isSearchBar
    ? buildSearchBar(panel, config, transcript, onClose, onExpand, onResize, onSize)
    : buildBubble(doc, panel, config, transcript, onClose, onSize);
}
