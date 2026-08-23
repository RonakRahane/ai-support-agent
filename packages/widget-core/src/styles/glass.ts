import { PANEL_RADIUS, type WidgetTheme } from '../config';

const BLUR = 'blur(24px) saturate(180%)';

const TONES: Record<WidgetTheme, { frame: string; edge: string; well: string; bubble: string }> = {
  light: { frame: 'rgba(250,250,251,0.58)', edge: 'rgba(255,255,255,0.65)', well: 'rgba(255,255,255,0.42)', bubble: 'rgba(255,255,255,0.66)' },
  dark: { frame: 'rgba(22,22,26,0.55)', edge: 'rgba(255,255,255,0.12)', well: 'rgba(8,8,10,0.28)', bubble: 'rgba(255,255,255,0.09)' },
};

// Activity text takes the full text colour: the muted tone is hard to read over a blurred page.
export function glassPanelStyles(theme: WidgetTheme): string {
  const t = TONES[theme];
  return `
    .sa-panel-fin, .sa-sb-card { background: ${t.frame}; border-color: ${t.edge}; }
    .sa-fin-well { background: ${t.well}; border-color: ${t.edge}; }
    .sa-fin-msg-bot, .sa-fin-privacy { background: ${t.bubble}; }
    .sa-fin-work, .sa-fin-trail { color: inherit; }
  `;
}

// The search bar's iframe is bigger than its card, so a separate layer (glass.ts) blurs under the card.
export function glassPageStyles(): string {
  return `
    #sa-widget-iframe:not(.search-bar-mode), #sa-widget-glass {
      -webkit-backdrop-filter: ${BLUR}; backdrop-filter: ${BLUR};
    }
    #sa-widget-glass {
      position: fixed; z-index: 2147483646; margin: 0; padding: 0; border: 0;
      border-radius: ${PANEL_RADIUS}px; pointer-events: none;
      opacity: 0; visibility: hidden; transform-origin: 50% 100%; transform: translateY(8px) scale(0.98);
      transition: opacity 0.2s ease, transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1), visibility 0s 0.3s;
    }
    #sa-widget-glass.open { opacity: 1; visibility: visible; transform: none; transition-delay: 0.06s, 0s, 0s; }
  `;
}
