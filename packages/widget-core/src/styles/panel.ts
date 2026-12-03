import { PANEL_RADIUS, type WidgetDesign } from '../config';
import { activityStyles } from './activity';
import { conversationStyles } from './conversation';
import { glassPanelStyles } from './glass';
import { FONT_STACK, MONO } from './fonts';
import { palette, type Palette } from './palette';
import { searchBarStyles } from './searchbar';
import { sendStyles } from './send';


export type PanelStyleInput = Pick<WidgetDesign, 'theme' | 'color1' | 'color2' | 'barHeight'> &
  Partial<Pick<WidgetDesign, 'barTheme' | 'panelSurface'>>;

export function getWidgetStyles(config: PanelStyleInput): string {
  const p = palette(config);
  // The search bar may have its own light or dark theme.
  const bar = palette({ ...config, theme: config.barTheme ?? config.theme });
  return `
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    /* Screen-reader live region: read aloud, never seen. */
    .sa-sr { position: fixed; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }

    /* Explicitly transparent so the browser doesn't paint a UA background based on color-scheme. */
    html { background: transparent; }
    body {
      font: 14px/1.5 ${FONT_STACK}; letter-spacing: -0.006em;
      background: transparent; overflow: hidden;
      -webkit-font-smoothing: antialiased;
    }
    button, input, textarea { font: inherit; color: inherit; letter-spacing: inherit; }
    button { background: none; border: 0; cursor: pointer; }
    button:focus-visible { outline: 2px solid ${p.focusRing}; outline-offset: 1px; }

    .sa-panel-fin {
      height: 100%; display: flex; flex-direction: column; position: relative; overflow: hidden;
      background: ${p.frame}; color: ${p.text};
      border: 1px solid ${p.border}; border-radius: ${PANEL_RADIUS}px;
      box-shadow: 0 0 0 1px rgba(0,0,0,0.04);
      padding: 0 6px 6px;
    }

    /* Invisible 6px grips that sit inside the padding, so they never take a click from the buttons. */
    .sa-rz { position: absolute; z-index: 3; top: 0; left: 0; width: 6px; height: 100%; cursor: ew-resize; touch-action: none; }
    .sa-rz.r, .sa-rz.tr { left: auto; right: 0; }
    .sa-rz.t { width: 100%; height: 6px; cursor: ns-resize; }
    .sa-rz.tl, .sa-rz.tr { width: 14px; height: 14px; cursor: nwse-resize; }
    .sa-rz.tr { cursor: nesw-resize; }
    .resizing { user-select: none; }
    .resizing * { cursor: inherit; }

    ${searchBarStyles(bar, p, config)}
    ${sharedChrome(p)}
    ${config.panelSurface === 'glass' ? glassPanelStyles(config.theme) : ''}

    @keyframes sa-in { from { opacity: 0; transform: translateY(4px); } }
    @keyframes sa-caret { 50% { opacity: 0; } }

    @media (prefers-reduced-motion: reduce) {
      * { animation: none !important; transition: none !important; }
    }
  `;
}

function sharedChrome(p: Palette): string {
  return `
    .sa-fin-header { display: flex; align-items: center; gap: 12px; flex-shrink: 0; padding: 6px 2px 6px 10px; }
    .sa-fin-header-left { display: flex; min-width: 0; flex: 1; font: 13px/1.2 ${MONO}; letter-spacing: 0; }
    .sa-fin-title { display: flex; align-items: center; gap: 8px; min-width: 0; padding: 9px 0; color: ${p.textStrong}; }
    .sa-fin-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .sa-fin-dot {
      width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; background: #22c55e;
      animation: sa-blink 1.6s ease-in-out infinite;
    }
    @keyframes sa-blink { 50% { opacity: 0.25; } }
    .sa-fin-header-right { display: flex; gap: 2px; }
    .sa-fin-icon-btn {
      width: 32px; height: 32px; border-radius: 8px; color: ${p.textMuted};
      display: flex; align-items: center; justify-content: center;
      transition: color 0.15s, background-color 0.15s, opacity 0.15s;
    }
    .sa-fin-icon-btn:hover { color: ${p.textStrong}; background: ${p.hoverWash}; }
    .sa-fin-icon-btn:disabled { opacity: 0.35; pointer-events: none; }

    .sa-fin-well {
      flex: 1; min-height: 0; display: flex; flex-direction: column; position: relative; overflow: hidden;
      background: ${p.well}; border: 1px solid ${p.borderSubtle}; border-radius: ${PANEL_RADIUS - 6}px;
    }

    ${conversationStyles(p)}
    ${activityStyles(p)}

    .sa-fin-input-container { padding: 4px 8px 8px; flex-shrink: 0; }
    .sa-fin-input-pill {
      display: flex; align-items: center; gap: 10px; min-height: 44px; padding: 0 3px 0 14px;
      border: 1px solid ${p.borderStrong};
      border-radius: 999px;
      box-shadow: none;
      transition: border-color 0.15s, box-shadow 0.15s;
    }
    .sa-fin-input-pill:focus-within {
      border-color: ${p.accent};
      box-shadow: 0 0 0 1px ${p.accent};
    }
    .sa-fin-prompt { color: ${p.prompt}; font: 600 15px/1 ${MONO}; opacity: 0.85; transition: opacity 0.15s; }
    .sa-fin-input-pill:focus-within .sa-fin-prompt, .sa-sb-pill:focus-within .sa-fin-prompt { opacity: 1; }
    .sa-fin-input-pill input {
      flex: 1; min-width: 0; background: none; border: 0; outline: none;
      font: 500 14px/1.4 ${FONT_STACK}; letter-spacing: -0.006em; color: ${p.textStrong}; padding: 8px 0;
    }
    .sa-fin-input-pill input::placeholder { color: ${p.textMuted}; font-weight: 400; }

    ${sendStyles('.sa-fin-send-btn', '.sa-fin-send-btn.inactive', p)}
    .sa-fin-send-btn { width: 36px; height: 36px; }
    .sa-stop svg { display: none; }
    .sa-stop::before { content: ''; width: 10px; height: 10px; border-radius: 2px; background: currentColor; }

    .sa-fin-footer-notice {
      flex-shrink: 0; display: flex; flex-wrap: wrap; justify-content: center; gap: 0 4px;
      text-align: center; font-size: 11px; line-height: 1.4;
      color: ${p.textMuted}; padding: 8px 8px 2px;
      border-top: 1px solid ${p.border};
    }

    .sa-fin-privacy {
      display: flex; align-items: flex-start; gap: 6px; margin: 0 6px 6px 0; padding: 7px 6px 7px 12px;
      border-radius: 12px; background: ${p.raised}; color: ${p.textMuted};
      font-size: 12px; line-height: 1.45; animation: sa-in 0.2s ease-out;
    }
    .sa-fin-well > .sa-fin-privacy { margin: 0 12px 10px; }
    .sa-fin-privacy p { flex: 1; padding-top: 1px; }
    .sa-fin-privacy a {
      color: ${p.textStrong}; text-decoration: underline; text-underline-offset: 2px;
      text-decoration-color: ${p.borderStrong}; white-space: nowrap;
    }
    .sa-fin-privacy a:hover { text-decoration-color: currentColor; }
    .sa-fin-privacy-x {
      width: 22px; height: 22px; border-radius: 6px; flex-shrink: 0; color: ${p.textFaint};
      display: flex; align-items: center; justify-content: center; transition: color 0.15s, background-color 0.15s;
    }
    .sa-fin-privacy-x:hover { color: ${p.textStrong}; background: ${p.hoverWash}; }
    .sa-fin-privacy-x svg { width: 13px; height: 13px; }
    .sa-fin-person-link {
      margin-left: 2px; text-decoration: underline; text-underline-offset: 2px;
      text-decoration-color: color-mix(in srgb, currentColor 40%, transparent); transition: color 0.15s;
    }
    .sa-fin-person-link:hover { color: ${p.textStrong}; text-decoration-color: currentColor; }
    .sa-powered {
      order: 2; flex-basis: 100%; margin-top: 6px; font-size: 10px; font-weight: 400;
      letter-spacing: 0.01em; color: ${p.textFaint}; text-decoration: none; transition: color 0.15s;
    }
    .sa-powered:hover { color: ${p.textStrong}; text-decoration: underline; text-underline-offset: 2px; }
  `;
}
