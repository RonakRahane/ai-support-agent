import type { ResolvedWidget } from '../config';

export { numericColumns, setRichText } from './richText';

export const ICONS = {
  chevronDown: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>`,
  close: `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`,
  compose: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>`,
  arrowUp: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`,
  mic: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>`,
  // One thumb, flipped with sa-flip for thumbs-down: a second icon would cost 0.4 kB gzipped.
  thumb: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M7 21H4a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1h3m0 10 4 1a3 3 0 0 0 3-1l4-7a2 2 0 0 0-2-3h-4l1-4a2 2 0 0 0-2-2L7 9v12Z"/></svg>`,
  person: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>`,
};

export const STOPPED_NOTICE = 'Stopped.';

export const UNDELIVERED_NOTICE =
  "That message didn't reach the assistant, so it hasn't been answered. Check your connection and try again.";

const NEW_CONVERSATION = `<button type="button" class="sa-fin-icon-btn sa-fin-new" title="New conversation" aria-label="New conversation">${ICONS.compose}</button>`;

function headerMarkup(agentName: string, close: string): string {
  return `
    <div class="sa-fin-header-left">
      <span class="sa-fin-title"><span class="sa-fin-dot" aria-hidden="true"></span><span class="sa-fin-name">${esc(agentName)}</span></span>
    </div>
    <div class="sa-fin-header-right">${NEW_CONVERSATION}${close}</div>
  `;
}

const PROMPT = '<span class="sa-fin-prompt" aria-hidden="true">&gt;</span>';

export const PRIVACY_NOTE = 'This chat is stored to answer you and improve our replies.';

export function privacyMarkup(config: Pick<ResolvedWidget, 'privacyUrl'>): string {
  const link = config.privacyUrl
    ? ` <a href="${esc(config.privacyUrl)}" target="_blank" rel="noopener noreferrer">Read the privacy policy&nbsp;→</a>`
    : '';
  return `
    <div class="sa-fin-privacy" role="note">
      <p>${PRIVACY_NOTE}${link}</p>
      <button type="button" class="sa-fin-privacy-x" title="Dismiss" aria-label="Dismiss">${ICONS.close}</button>
    </div>
  `;
}

export const CONTINUE_PLACEHOLDER = 'Continue the conversation';

export function suggestionsFor(config: Pick<ResolvedWidget, 'suggestions' | 'showSuggestions'>): string[] {
  return config.showSuggestions ? config.suggestions : [];
}

export const NO_ANSWER_NOTICE =
  "I'm sorry, I couldn't generate a response. Please try again.";

// Escapes merchant text bound for innerHTML: injected script would run beside the session token.
export function esc(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function suggestionsMarkup(suggestions: string[]): string {
  if (suggestions.length === 0) return '';
  return `
      <div class="sa-sb-suggestions" role="list">
        ${suggestions
          .map(
            (question) =>
              `<button type="button" class="sa-sb-suggestion" role="listitem">${esc(question)}</button>`,
          )
          .join('')}
      </div>
  `;
}

const MIC_BTN = `<button type="button" class="sa-sb-tool sa-sb-mic" title="Speak your question" aria-label="Speak your question">${ICONS.mic}</button>`;

export function searchBarMarkup(config: ResolvedWidget): string {
  return `
      <div class="sa-sb-card" role="dialog" aria-label="${esc(config.agentName)}">
        <div class="sa-fin-header">${headerMarkup(config.agentName, `<button type="button" class="sa-fin-icon-btn sa-close-btn sa-sb-collapse" title="Hide the conversation" aria-label="Hide the conversation">${ICONS.chevronDown}</button>`)}</div>
        <div class="sa-fin-well">
          <div class="sa-fin-messages"></div>
          ${privacyMarkup(config)}
          <p class="sa-sb-foot">${noticeLine(config)}</p>
        </div>
        <button type="button" class="sa-sb-jump" title="Jump to the latest message" aria-label="Jump to the latest message">${ICONS.chevronDown}</button>
      </div>


      ${config.greeting ? `<div class="sa-sb-greet">${esc(config.greeting)}</div>` : ''}
      ${suggestionsMarkup(suggestionsFor(config))}
      <form class="sa-sb-pill">
        ${PROMPT}
        <textarea rows="1" maxlength="2000" placeholder="${esc(config.placeholder)}" class="sa-sb-input" aria-label="Ask a question"></textarea>
        <div class="sa-sb-actions">
          ${MIC_BTN}
          <button type="submit" class="sa-sb-submit" aria-label="Send">${ICONS.arrowUp}</button>
        </div>
      </form>
    `;
}

export function bubbleHeaderMarkup(agentName: string): string {
  return headerMarkup(agentName, `<button type="button" class="sa-fin-icon-btn sa-close-btn" title="Close" aria-label="Close">${ICONS.close}</button>`);
}

export function bubbleSuggestionsMarkup(config: ResolvedWidget): string {
  if (!config.showSuggestions || !config.suggestions.length) return '';
  return `
    <div class="sa-fin-suggestions" role="list">
      ${config.suggestions
        .slice(0, 3)
        .map((q) => `<button type="button" class="sa-fin-suggestion" role="listitem">${esc(q)}</button>`)
        .join('')}
    </div>
  `;
}

export const COULD_NOT_REACH_A_PERSON =
  "That request didn't reach the team, so nobody has been notified. Please try again, or contact the store directly.";

export function noteMarkup(): string {
  return `
    <input type="text" maxlength="300" placeholder="What was wrong? (optional)" aria-label="What was wrong?" />
    <div class="sa-fin-note-row">
      <button type="submit" class="sa-fin-note-send">Send</button>
      <button type="button" class="sa-fin-note-person">${ICONS.person} Talk to a person</button>
    </div>
  `;
}

export function offerMarkup(humanAvailable: boolean): string {
  const yes = humanAvailable ? 'Yes, pass it on' : 'Yes, leave my email';
  return `
    <div class="sa-fin-offer-row">
      <button type="button" class="sa-fin-offer-yes">${ICONS.person} ${esc(yes)}</button>
      <button type="button" class="sa-fin-offer-no">No thanks</button>
    </div>
  `;
}

export function offlineEmailMarkup(): string {
  return `
    <p class="sa-fin-card-title">${ICONS.person} Where should we send it?</p>
    <p class="sa-fin-card-line">Nobody is online right now. Leave an address and the team will reply there.</p>
    <form class="sa-fin-card-form">
      <input type="email" required placeholder="you@example.com" aria-label="Your email" />
      <button type="submit">Send</button>
    </form>
  `;
}

export type PersonCardMode = 'pending' | 'here' | 'email' | 'sent';

export function personCardMarkup(sentence: string | undefined, how: PersonCardMode): string {
  if (how === 'pending') {
    return `<p class="sa-fin-card-title">${ICONS.person} Getting a person…</p>`;
  }
  const here = how === 'here';
  const line = sentence || (here
    ? 'Keep this chat open, or come back later: the reply will be waiting here.'
    : 'Leave your email and the team will reply to you there.');
  return `<p class="sa-fin-card-title">${ICONS.person} A person will reply ${here ? 'here' : 'by email'}</p>
       <p class="sa-fin-card-line">${esc(line)}</p>`
    + (how === 'email'
      ? '<form class="sa-fin-card-form"><input type="email" required placeholder="you@example.com" aria-label="Your email" /><button type="submit">Send</button></form>'
      : '');
}

export function footerNotice(config: Pick<ResolvedWidget, 'poweredBy'>): string {
  const base = 'Answers are generated by AI and can be wrong.';
  return config.poweredBy
    ? `${base} <a class="sa-powered" href="https://questo.live" target="_blank" rel="noopener noreferrer">Powered by Questo</a>`
    : base;
}

export function bubbleInputMarkup(config: ResolvedWidget): string {
  return `
    ${privacyMarkup(config)}
    <div class="sa-fin-input-pill">
      ${PROMPT}
      <input type="text" maxlength="2000" placeholder="${esc(config.placeholder)}" aria-label="Ask a question" />
      <div class="sa-sb-actions">
        ${MIC_BTN}
        <button type="button" class="sa-fin-send-btn inactive" disabled aria-label="Send">${ICONS.arrowUp}</button>
      </div>
    </div>
  `;
}

export function noticeLine(config: Pick<ResolvedWidget, 'poweredBy'>): string {
  return `${footerNotice(config)} <button type="button" class="sa-fin-person-link">Talk to a person</button>`;
}
