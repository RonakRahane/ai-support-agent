import { bubbleHeaderMarkup, bubbleInputMarkup, bubbleSuggestionsMarkup, noticeLine } from './markup';
import type { ChatConfig, ChatPanel } from './panel';
import { bindPrivacyNote } from './privacyNote';
import { attachResizeGrip } from './resizeGrip';
import type { Transcript } from './transcript';
import { setHTML } from '../html';

export function buildBubble(
  doc: Document,
  panel: HTMLElement,
  config: ChatConfig,
  transcript: Transcript,
  onClose: () => void,
  onSize?: (width: number, height: number) => void,
): ChatPanel {
  const botMeta: string | undefined = undefined;

  const header = doc.createElement('div');
  header.className = 'sa-fin-header';
  setHTML(header, bubbleHeaderMarkup(config.agentName));

  const closeBubble = () => { transcript.stopLive(); onClose(); };
  header.querySelector('.sa-close-btn')?.addEventListener('click', closeBubble);
  panel.appendChild(header);

  const messagesEl = doc.createElement('div');
  messagesEl.className = 'sa-fin-messages';
  const suggestions = doc.createElement('div');
  const fresh = () => {
    if (config.greeting) messagesEl.appendChild(transcript.bubble('sa-fin-msg-bot', config.greeting, botMeta));
    setHTML(suggestions, bubbleSuggestionsMarkup(config));
    messagesEl.appendChild(suggestions);
  };
  fresh();
  transcript.attach(messagesEl);
  transcript.startLive();

  const inputWrap = doc.createElement('div');
  inputWrap.className = 'sa-fin-input-container';
  setHTML(inputWrap, bubbleInputMarkup(config));
  bindPrivacyNote(inputWrap);
  const well = doc.createElement('div');
  well.className = 'sa-fin-well';
  well.append(messagesEl, inputWrap);
  const footer = doc.createElement('div');
  footer.className = 'sa-fin-footer-notice';
  setHTML(footer, noticeLine(config));
  panel.append(well, footer);

  const input = inputWrap.querySelector('input') as HTMLInputElement;
  const sendBtn = inputWrap.querySelector('.sa-fin-send-btn') as HTMLButtonElement;

  if (onSize) attachResizeGrip(doc, panel, config.position === 'bottom-left', onSize);
  footer.querySelector('.sa-fin-person-link')?.addEventListener('click', () => {
    suggestions.remove();
    void transcript.requestPerson();
  });

  const send = (text: string) => {
    if (!text || transcript.busy()) return;
    suggestions.remove();
    void transcript.send(text, messagesEl, botMeta);
  };
  suggestions.addEventListener('click', (e) => {
    const chip = (e.target as HTMLElement).closest('.sa-fin-suggestion');
    if (chip) send(chip.textContent ?? '');
  });

  header.querySelector('.sa-fin-new')?.addEventListener('click', () => {
    if (!transcript.reset()) return;
    fresh();
    input.focus();
  });

  input.addEventListener('input', () => {
    const hasText = input.value.trim().length > 0;
    sendBtn.classList.toggle('active', hasText);
    sendBtn.classList.toggle('inactive', !hasText);
    sendBtn.disabled = !hasText && !transcript.busy();
  });

  const handleSend = () => {
    const text = input.value.trim();
    if (!text || transcript.busy()) return;
    input.value = '';
    sendBtn.className = 'sa-fin-send-btn inactive';
    sendBtn.disabled = true;
    send(text);
  };

  input.addEventListener('keydown', (e: KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); }
  });
  sendBtn.addEventListener('click', () => (transcript.busy() ? transcript.stop() : handleSend()));

  return {
    element: panel,
    close: closeBubble,
    resume: transcript.startLive,
    suspend: transcript.stopLive,
  };
}
