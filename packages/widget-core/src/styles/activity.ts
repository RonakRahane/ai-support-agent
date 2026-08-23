import { MONO } from './fonts';
import type { Palette } from './palette';

export function activityStyles(p: Palette): string {
  return `
    .sa-fin-work, .sa-fin-trail { font: 12px/18px ${MONO}; letter-spacing: 0; color: ${p.textMuted}; }
    .sa-fin-work { max-width: 100%; margin-left: 6px; animation: sa-in 0.2s ease-out; }
    .sa-fin-working { display: flex; align-items: center; min-width: 0; max-width: 100%; }
    .sa-fin-working span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .sa-fin-working span:last-child { flex-shrink: 0; white-space: pre; }
    .sa-fin-msg-bot-wrap > .sa-fin-work, .sa-fin-trail { margin-top: 8px; }

    .sa-mx { display: grid; grid-template-columns: repeat(3, 3px); gap: 2px; flex-shrink: 0; margin-right: 8px; }
    .sa-mx i { width: 3px; height: 3px; border-radius: 50%; background: currentColor; opacity: 0.2; animation: sa-mx 1.2s ease-in-out infinite; }
    .sa-mx i:nth-child(2), .sa-mx i:nth-child(4) { animation-delay: 0.12s; }
    .sa-mx i:nth-child(3), .sa-mx i:nth-child(5), .sa-mx i:nth-child(7) { animation-delay: 0.24s; }
    .sa-mx i:nth-child(6), .sa-mx i:nth-child(8) { animation-delay: 0.36s; }
    .sa-mx i:nth-child(9) { animation-delay: 0.48s; }
    @keyframes sa-mx { 30% { opacity: 1; } 60% { opacity: 0.2; } }
    @keyframes sa-pulse { 50% { opacity: 0.4; } }

    .sa-fin-trail { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; max-width: 100%; margin-left: 6px; }
    .sa-fin-trail summary { list-style: none; cursor: pointer; border-radius: 4px; transition: color 0.15s; }
    .sa-fin-trail summary::-webkit-details-marker { display: none; }
    .sa-fin-trail summary::after { content: '\\25B8'; display: inline-block; margin-left: 6px; transition: transform 0.15s ease-out; }
    .sa-fin-trail [open] > summary::after { transform: rotate(90deg); }
    .sa-fin-trail summary:hover, .sa-fin-trail [open] > summary { color: ${p.textStrong}; }
    .sa-fin-trail summary:focus-visible, .sa-fin-trail a:focus-visible { outline: 2px solid ${p.focusRing}; outline-offset: 2px; }
    .sa-tree { list-style: none; margin: 2px 0 4px 4px; padding-left: 10px; border-left: 1px solid ${p.border}; border-color: color-mix(in srgb, currentColor 22%, transparent); }
    .sa-tree li { display: flex; gap: 7px; padding: 1px 0; overflow-wrap: anywhere; animation: sa-in 0.2s ease-out; }
    .sa-tree svg { flex-shrink: 0; width: 12px; height: 12px; margin-top: 3px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; opacity: 0.75; }
    .sa-tree .sa-check svg { stroke: ${p.prompt}; opacity: 1; }
    .sa-tree .sa-error { color: ${p.textStrong}; }
    .sa-fin-trail a { color: ${p.text}; text-decoration: underline; text-underline-offset: 2px; text-decoration-color: ${p.borderStrong}; }
    .sa-fin-trail a:hover { color: ${p.textStrong}; text-decoration-color: currentColor; }

    @media (prefers-reduced-motion: reduce) {
      .sa-mx { animation: sa-pulse 2.4s ease-in-out infinite !important; }
      .sa-mx i { opacity: 0.45; }
    }
  `;
}
