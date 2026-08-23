import { MONO } from './fonts';
import type { Palette } from './palette';

export function conversationStyles(p: Palette): string {
  return `
    .sa-fin-messages {
      flex: 1; overflow-y: auto; overscroll-behavior: contain;
      display: flex; flex-direction: column; gap: 12px;
      padding: 16px 10px 12px 14px; margin-right: 2px;
      scrollbar-width: thin; scrollbar-color: ${p.scrollThumb} transparent;
    }
    .sa-fin-messages::-webkit-scrollbar { width: 4px; }
    .sa-fin-messages::-webkit-scrollbar-thumb { background: ${p.scrollThumb}; border-radius: 4px; }

    .sa-fin-msg-bot-wrap { display: flex; flex-direction: column; align-items: flex-start; }
    .sa-fin-msg-bot {
      max-width: 88%; padding: 9px 14px; border-radius: 18px 18px 18px 6px;
      background: ${p.raised}; color: ${p.text}; overflow-wrap: anywhere; animation: sa-in 0.2s ease-out;
    }
    .sa-fin-msg-bot:has(.sa-md-table) { max-width: 100%; }
    .sa-fin-msg-meta { font-size: 11px; color: ${p.textFaint}; margin: 4px 0 0 6px; }

    .sa-fin-msg-bot p { margin-bottom: 8px; }
    .sa-fin-msg-bot > :last-child { margin-bottom: 0; }
    .sa-fin-msg-bot h3, .sa-fin-msg-bot h4 { font-size: 14px; font-weight: 600; line-height: 1.35; color: ${p.textStrong}; margin: 16px 0 4px; }
    .sa-fin-msg-bot h3 { font-size: 15px; letter-spacing: -0.012em; }
    .sa-fin-msg-bot > :first-child { margin-top: 0; }
    .sa-fin-msg-bot ul, .sa-fin-msg-bot ol { margin: 4px 0 8px; padding-left: 20px; }
    .sa-fin-msg-bot li { margin: 4px 0; padding-left: 2px; }
    .sa-fin-msg-bot li > ul, .sa-fin-msg-bot li > ol { margin: 4px 0 0; }
    .sa-fin-msg-bot li::marker { color: ${p.textFaint}; }
    .sa-fin-msg-bot strong { font-weight: 600; color: ${p.textStrong}; }
    .sa-fin-msg-bot code {
      font: 12.5px ${MONO};
      background: ${p.hoverWash}; padding: 1px 5px; border-radius: 5px; white-space: nowrap;
    }
    .sa-fin-msg-bot a { color: ${p.textStrong}; text-decoration: underline; text-underline-offset: 2px; text-decoration-color: ${p.borderStrong}; }
    .sa-fin-msg-bot a:hover { text-decoration-color: currentColor; }
    /* The quirks-mode frame does not pass colour into tables, so inherit is needed. */
    .sa-md-table { margin: 8px 0 12px; overflow-x: auto; border: 1px solid ${p.border}; border-radius: 10px; }
    .sa-md-table table { border-collapse: collapse; width: 100%; font-size: 13px; color: inherit; }
    .sa-md-table th, .sa-md-table td { padding: 8px 12px; text-align: left; vertical-align: top; border-top: 1px solid ${p.borderSubtle}; }
    .sa-md-table th { font-weight: 600; color: ${p.textStrong}; background: ${p.hoverWash}; border: 0; white-space: nowrap; }
    .sa-md-table .sa-num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
    .sa-md-table td.sa-num { color: ${p.textStrong}; }

    .sa-fin-msg-user-wrap { display: flex; justify-content: flex-end; }
    .sa-fin-msg-user {
      max-width: 85%; padding: 9px 14px; border-radius: 18px 18px 6px 18px;
      background: ${p.ink}; color: ${p.onInk};
      white-space: pre-line; overflow-wrap: anywhere; animation: sa-in 0.2s ease-out;
    }

    /* order: 1 keeps the questions below a restored conversation. */
    .sa-fin-suggestions { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; margin-top: -4px; order: 1; }
    .sa-fin-suggestions:empty { display: none; }
    .sa-fin-suggestion, .sa-fin-followup {
      font-size: 13px; line-height: 1.35; text-align: left; color: ${p.text}; max-width: 100%;
      border: 1px solid ${p.border}; border-radius: 999px; padding: 6px 12px;
      transition: background-color 0.15s, border-color 0.15s;
    }
    .sa-fin-suggestion:hover, .sa-fin-followup:hover { background: ${p.hoverWash}; border-color: ${p.borderStrong}; }
    .sa-fin-followup::before { content: '\\2192\\00a0'; color: ${p.textFaint}; }

    .sa-fin-actions { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; margin-top: -6px; }
    .sa-fin-rate { display: flex; gap: 2px; margin-left: -2px; transition: opacity 0.15s; }
    .sa-fin-rate-btn {
      width: 28px; height: 28px; border-radius: 8px; color: ${p.textFaint};
      display: flex; align-items: center; justify-content: center;
      transition: color 0.15s, background-color 0.15s;
    }
    .sa-fin-rate-btn:hover, .sa-fin-rate-btn.on { color: ${p.textStrong}; background: ${p.hoverWash}; }
    .sa-flip svg { transform: rotate(180deg); }
    /* Older thumbs are faint, not hidden, so touch screens without hover can still reach them. */
    .sa-fin-actions:not(:last-child) .sa-fin-rate { opacity: 0.4; }
    .sa-fin-msg-bot-wrap:hover + .sa-fin-actions .sa-fin-rate,
    .sa-fin-actions:hover .sa-fin-rate,
    .sa-fin-actions .sa-fin-rate:focus-within { opacity: 1; }
    .sa-fin-note { display: flex; flex-direction: column; gap: 8px; width: 100%; }
    .sa-fin-note input, .sa-fin-card-form input {
      width: 100%; font-size: 13px; color: ${p.textStrong}; background: ${p.field};
      border: 1px solid ${p.border}; border-radius: 999px; padding: 8px 14px; outline: none;
      transition: border-color 0.15s;
    }
    .sa-fin-note input:focus, .sa-fin-card-form input:focus { border-color: ${p.borderStrong}; }
    .sa-fin-note-row, .sa-fin-offer-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
    .sa-fin-note-send, .sa-fin-card-form button, .sa-fin-offer-yes {
      font-size: 12.5px; font-weight: 500; color: ${p.onInk}; background: ${p.ink};
      border-radius: 999px; padding: 7px 14px; display: inline-flex; align-items: center; gap: 6px;
      transition: opacity 0.15s;
    }
    .sa-fin-offer-yes { color: ${p.onSend}; background: ${p.send}; box-shadow: inset 0 0 0 1px ${p.border}; }
    .sa-fin-note-send:hover, .sa-fin-card-form button:hover, .sa-fin-offer-yes:hover { opacity: 0.88; }
    .sa-fin-offer-yes:disabled { opacity: 0.6; cursor: default; }
    .sa-fin-note-person, .sa-fin-offer-no {
      font-size: 12.5px; color: ${p.textMuted}; padding: 7px 10px; border-radius: 999px;
      display: inline-flex; align-items: center; gap: 6px; transition: color 0.15s, background-color 0.15s;
    }
    .sa-fin-note-person:hover, .sa-fin-offer-no:hover { color: ${p.textStrong}; background: ${p.hoverWash}; }

    .sa-fin-card {
      width: 100%; padding: 12px 14px; border-radius: 12px; border: 1px solid ${p.border};
      font-size: 13px; animation: sa-in 0.2s ease-out;
    }
    .sa-fin-offer { border: 0; padding: 0; }
    .sa-fin-card-title { display: flex; align-items: center; gap: 6px; font-weight: 600; color: ${p.textStrong}; margin-bottom: 4px; }
    .sa-fin-card-line { color: ${p.textMuted}; }
    .sa-fin-card-form { display: flex; gap: 8px; margin-top: 12px; }

    /* A draft is unverified text, still being written. */
    .sa-fin-msg-draft { color: ${p.textMuted}; }
    .sa-fin-msg-draft > :last-child::after {
      content: ''; display: inline-block; width: 2px; height: 1em; margin-left: 2px;
      vertical-align: -0.15em; background: currentColor; border-radius: 1px;
      animation: sa-caret 1s steps(2, end) infinite;
    }
  `;
}
