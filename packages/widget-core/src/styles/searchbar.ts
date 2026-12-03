import { PANEL_RADIUS, STAGE_PAD, type WidgetDesign } from '../config';
import type { Palette } from './palette';
import { sendStyles } from './send';

// The bar may have its own theme, so the bar and the card each take a palette.
export function searchBarStyles(
  bar: Palette,
  card: Palette,
  config: Pick<WidgetDesign, 'barHeight' | 'color1'>,
): string {
  return `
    .sa-panel-searchbar {
      height: 100%; color: ${bar.text};
      overflow: visible; display: flex; flex-direction: column;
      justify-content: flex-end; position: relative;
    }
    /* Clip card/conversation content only when it's actually visible. */
    .expanded { overflow: hidden; }
    .sa-sb-card {
      transform-origin: 50% 100%;
      transition: opacity 0.15s ease-out, visibility 0s 0.15s;
    }
    .collapsed .sa-sb-card, .primed .sa-sb-card {
      opacity: 0; visibility: hidden; pointer-events: none;
      position: absolute; left: 0; right: 0; top: 0; bottom: ${config.barHeight + 12}px;
      transform: none;
      transition: opacity 0.15s ease-out, visibility 0s 0.15s;
    }
    .collapsed .sa-sb-suggestions, .expanded .sa-sb-suggestions { display: none !important; }
    .expanded .sa-sb-card {
      opacity: 1; visibility: visible; transform: none;
      transition: opacity 0.25s cubic-bezier(0.2, 0, 0, 1), transform 0.35s cubic-bezier(0.2, 0, 0, 1);
      transition-delay: 0.06s;
    }
    /* Room for the card's shadow, which the frame would otherwise clip. */

    .expanded { padding: 2px 2px 18px; }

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
      flex-shrink: 0; display: flex; flex-wrap: wrap; justify-content: center; gap: 0 4px;
      text-align: center; font-size: 11px; line-height: 1.4; padding: 6px 12px 6px; color: ${card.textMuted};
    }

    /* Centred, not top-aligned: Chrome draws the 1.5px edge as 1px, which would shift one side. */
    .sa-sb-pill {
      width: 100%; min-height: ${config.barHeight}px; flex-shrink: 0;
      padding: ${(config.barHeight - 35) / 2}px ${(config.barHeight - 35) / 2}px ${(config.barHeight - 35) / 2}px 20px;
      display: flex; align-items: center; gap: 8px; cursor: pointer;
      background: ${bar.surface}; border: 1px solid ${bar.accent}; border-top: 1.5px solid ${bar.accent}; border-radius: ${Math.round(config.barHeight / 2) + 1}px;
      /* Sized to fade out within STAGE_PAD. */
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05), 0 4px 16px -2px rgba(0, 0, 0, 0.09);
      touch-action: none;
      user-select: none; -webkit-user-select: none;
      transition: width 0.28s cubic-bezier(0.19, 1, 0.22, 1), min-height 0.28s cubic-bezier(0.19, 1, 0.22, 1), border-radius 0.25s ease, opacity 0.2s ease, background 0.2s ease;
    }
    .sa-sb-pill.sa-dragging { cursor: grabbing !important; }
    .sa-sb-pill.sa-docking :is(.sa-sb-input,.sa-sb-actions,.sa-fin-prompt) { opacity: 0.15; transition: opacity 0.12s ease; }
    .sa-panel-searchbar.sa-docked-sideline { display: flex !important; width: 100% !important; height: 100% !important; align-items: center !important; padding: 0 !important; cursor: pointer !important; }
    .sa-panel-searchbar.sa-docked-sideline.sa-docked-right { justify-content: flex-end !important; }
    .sa-panel-searchbar.sa-docked-sideline.sa-docked-left { justify-content: flex-start !important; }
    .sa-panel-searchbar.sa-docked-sideline :is(.sa-sb-card,.sa-sb-suggestions,.sa-sb-greet) { display: none !important; }
    .sa-panel-searchbar.sa-docked-sideline .sa-sb-pill {
      min-height: 42px !important; height: 42px !important; width: 5px !important; min-width: 5px !important;
      padding: 0 !important; margin: 0 !important; border: none !important; border-radius: 999px !important;
      background: ${config.color1} !important; box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.18), 0 0 0 2px rgba(255, 255, 255, 0.22) !important;
      opacity: 0.65 !important;
      transition: opacity 0.2s ease !important;
    }
    .sa-panel-searchbar.sa-docked-sideline .sa-sb-pill * { display: none !important; }
    .sa-panel-searchbar.sa-docked-sideline:hover .sa-sb-pill { opacity: 1 !important; transform: none !important; }
    .primed .sa-sb-input, .expanded .sa-sb-input { cursor: text; font-size: 15px; line-height: 20px; }
    .sa-sb-tool {
      width: 34px; height: 34px; border-radius: 50%; color: ${bar.textStrong}; opacity: 0.75;
      display: flex; align-items: center; justify-content: center;
      transition: background-color 0.15s, color 0.15s, opacity 0.15s;
    }
    .sa-sb-tool:hover { background: ${bar.hoverWash}; opacity: 1; }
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
      flex: 1; min-height: 0; margin-bottom: 12px; padding: 0 6px 7px;
      display: flex; flex-direction: column; position: relative; overflow: hidden;
      background: ${card.frame}; color: ${card.text};
      border: 1px solid ${card.border}; border-radius: ${PANEL_RADIUS}px;
      box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.04);
    }
    .sa-sb-jump {
      position: absolute; left: 50%; bottom: 24px; transform: translate(-50%, 8px);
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
