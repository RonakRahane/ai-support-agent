import { PANEL_RADIUS, STAGE_PAD, type WidgetDesign } from '../config';
import type { Palette } from './palette';
import { sendStyles } from './send';

// The bar may have its own theme, so the bar and the card each take a palette.
export function searchBarStyles(
  bar: Palette,
  card: Palette,
  config: Pick<WidgetDesign, 'barHeight'>,
): string {
  return `
    .sa-panel-searchbar {
      height: 100%; color: ${bar.text};
      overflow: hidden; display: flex; flex-direction: column;
      justify-content: flex-end; position: relative;
    }
    .sa-sb-card {
      transform-origin: 50% 100%;
      transition: opacity 0.2s ease, transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1), visibility 0s;
    }
    .collapsed .sa-sb-card, .primed .sa-sb-card {
      opacity: 0; visibility: hidden; pointer-events: none;
      position: absolute; left: 0; right: 0; top: 0; bottom: ${config.barHeight + 12}px;
      transform: translateY(8px) scale(0.98);
      transition-delay: 0s, 0s, 0.3s;
    }
    .collapsed .sa-sb-suggestions, .expanded .sa-sb-suggestions { display: none !important; }
    .expanded .sa-sb-card { opacity: 1; visibility: visible; transform: none; transition-delay: 0.06s, 0s, 0s; }
    /* Room for the card's shadow, which the frame would otherwise clip. */
    .expanded { padding: 18px 18px 10px; }
    /* The stage is STAGE_PAD larger than the pill on every side, to fit its shadow. */
    .collapsed, .primed { padding: ${STAGE_PAD}px; }

    .sa-sb-greet { display: none; align-self: flex-end; flex-shrink: 0; margin: 0 4px 12px; cursor: pointer; }
    .greeting .sa-sb-greet { display: block; }

    .sa-sb-suggestions {
      display: flex; flex-direction: column; align-items: flex-end;
      gap: 8px; padding: 0 4px 12px; flex-shrink: 0;
    }
    .sa-sb-suggestion, .sa-sb-greet {
      max-width: 100%; padding: 7px 14px; border-radius: 999px;
      /* Opaque: the chip floats over the merchant's page, not over a panel. */
      background: ${bar.chip}; color: ${bar.textStrong};
      border: 1px solid ${bar.border}; box-shadow: ${bar.chipShadow};
      font-size: 13px; font-weight: 500; text-align: left;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
      transition: background-color 0.15s;
      animation: sa-chip 0.24s cubic-bezier(0.2, 0.8, 0.2, 1) backwards;
    }
    .sa-sb-suggestion:hover { background: ${bar.chipHover}; }
    .sa-sb-suggestion:nth-last-child(2) { animation-delay: 0.05s; }
    .sa-sb-suggestion:nth-last-child(3) { animation-delay: 0.1s; }
    @keyframes sa-chip { from { opacity: 0; transform: translateY(8px); } }

    .sa-sb-foot {
      flex-shrink: 0; text-align: center; font-size: 11px; line-height: 1.4;
      padding: 6px 16px 10px; color: ${card.textMuted};
      border-top: 1px solid ${card.borderSubtle};
      background: ${card.frame};
      border-radius: 0 0 ${PANEL_RADIUS}px ${PANEL_RADIUS}px;
    }

    /* Centred, not top-aligned: Chrome draws the 1.5px edge as 1px, which would shift one side. */
    .sa-sb-pill {
      width: 100%; min-height: ${config.barHeight}px; flex-shrink: 0;
      padding: ${(config.barHeight - 35) / 2}px ${(config.barHeight - 35) / 2}px ${(config.barHeight - 35) / 2}px 20px;
      display: flex; align-items: center; gap: 8px; cursor: pointer;
      background: ${bar.surface}; border: 1.5px solid ${bar.accent}; border-radius: ${Math.round(config.barHeight / 2) + 1}px;
      /* Sized to fade out within STAGE_PAD. */
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06), 0 6px 20px -4px rgba(0, 0, 0, 0.16);
    }
    .primed .sa-sb-input, .expanded .sa-sb-input { cursor: text; font-size: 15px; line-height: 20px; }
    .sa-sb-tool {
      width: 32px; height: 32px; border-radius: 50%; color: ${bar.textMuted};
      display: flex; align-items: center; justify-content: center;
      transition: background-color 0.15s, color 0.15s;
    }
    .sa-sb-tool:hover { background: ${bar.hoverWash}; color: ${bar.textStrong}; }
    .sa-sb-mic.listening { color: #e5484d; animation: sa-pulse 1.2s ease-in-out infinite; }
    @keyframes sa-pulse { 50% { opacity: 0.45; } }

    /* No scrollbar: always-on scrollbars (Windows, a Mac with a mouse) would draw a track inside the bar. */
    .sa-sb-input {
      flex: 1; min-width: 0; background: none; border: 0; outline: none; resize: none;
      font-size: 14px; line-height: 1.35; font-weight: 500; color: ${bar.textStrong};
      padding: 8px 0 4px; max-height: 112px; cursor: pointer;
      overflow: auto; scrollbar-width: none;
      mask-image: linear-gradient(transparent 7px, #000 10px calc(100% - 4px), transparent);
    }
    .sa-sb-input::-webkit-scrollbar { display: none; }
    .sa-sb-input::placeholder { color: ${bar.textFaint}; }
    /* The bar's own focus ring: a dark card's pale ring would vanish on a light bar. */
    .sa-sb-pill :focus-visible, .sa-sb-suggestion:focus-visible { outline-color: ${bar.focusRing}; }
    ${sendStyles('.sa-sb-submit', '.sa-panel-searchbar.expanded .sa-sb-input:placeholder-shown + .sa-sb-actions .sa-sb-submit', bar)}

    .sa-sb-actions { display: flex; align-items: center; gap: 4px; flex-shrink: 0; }
    .sa-sb-multi .sa-sb-actions { align-self: flex-end; }
    .sa-sb-pill .sa-fin-prompt { margin-top: 3px; color: ${bar.prompt}; }
    .sa-sb-multi .sa-fin-prompt { align-self: flex-start; margin-top: 10px; }

    .sa-sb-card {
      flex: 1; min-height: 0; margin-bottom: 12px; padding: 0 6px;
      display: flex; flex-direction: column; position: relative; overflow: hidden;
      background: ${card.frame}; color: ${card.text};
      border: 1px solid ${card.border}; border-radius: ${PANEL_RADIUS}px;
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05), 0 8px 20px -8px rgba(0, 0, 0, 0.14), 0 16px 36px -16px rgba(0, 0, 0, 0.2);
    }
    .sa-sb-jump {
      position: absolute; left: 50%; bottom: 44px; transform: translate(-50%, 8px);
      width: 32px; height: 32px; border-radius: 50%; border: 1px solid ${card.border};
      background: ${card.surfaceAlt}; color: ${card.textStrong};
      display: flex; align-items: center; justify-content: center;
      box-shadow: ${card.chipShadow}; opacity: 0; pointer-events: none;
      transition: opacity 0.18s, transform 0.18s, background-color 0.15s;
    }
    .sa-sb-jump.visible { opacity: 1; pointer-events: auto; transform: translateX(-50%); }
    .sa-sb-jump:hover { background: ${card.raised}; }
  `;
}
