import { BUBBLE_PANEL, PANEL_RADIUS, STAGE_PAD, type WidgetDesign } from '../config';
import { palette } from './palette';
import { FONT_STACK } from './fonts';
import { getGooStyles } from './goo';
import { glassPageStyles } from './glass';

const CIRCLE = 'circle(50% at 50% 50%)';

// No 'gradient' entry: it means color1 to color2 (the default branch), and an entry would paint nothing.
const GRADIENT_PRESETS: Record<string, string> = {
  aurora: 'linear-gradient(135deg, #a78bfa 0%, #60a5fa 30%, #34d399 60%, #a78bfa 100%)',
  sunset: 'linear-gradient(135deg, #f97316 0%, #ec4899 50%, #8b5cf6 100%)',
  ocean: 'linear-gradient(135deg, #0ea5e9 0%, #6366f1 50%, #8b5cf6 100%)',
  neon: 'linear-gradient(135deg, #22d3ee 0%, #a855f7 50%, #f43f5e 100%)',
  candy: 'linear-gradient(135deg, #f472b6 0%, #c084fc 50%, #818cf8 100%)',
  emerald: 'linear-gradient(135deg, #10b981 0%, #059669 50%, #047857 100%)',
  midnight: 'linear-gradient(135deg, #1e1b4b 0%, #312e81 50%, #4338ca 100%)',
  fire: 'linear-gradient(135deg, #ef4444 0%, #f97316 50%, #eab308 100%)',
  frost: 'linear-gradient(135deg, #e0f2fe 0%, #bae6fd 30%, #93c5fd 60%, #bfdbfe 100%)',
};

function launcherBackground(config: Pick<WidgetDesign, 'style' | 'color1' | 'color2'>): string {
  switch (config.style) {
    case 'solid':
      return `background: ${config.color1};`;
    case 'glass':
      return `background: ${config.color1}44; backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); border: 1px solid ${config.color1}55;`;
    case 'liquid-glass':
      return `background: linear-gradient(135deg, rgba(255,255,255,0.15) 0%, rgba(255,255,255,0.05) 100%); backdrop-filter: blur(24px) saturate(1.8); -webkit-backdrop-filter: blur(24px) saturate(1.8); border: 1.5px solid rgba(255,255,255,0.25); box-shadow: inset 0 1px 2px rgba(255,255,255,0.3), inset 0 -1px 2px rgba(0,0,0,0.05), 0 8px 32px rgba(0,0,0,0.08);`;
    case 'blob':
      return 'background: transparent;';
    default:
      return `background: ${GRADIENT_PRESETS[config.style] || `linear-gradient(135deg, ${config.color1}, ${config.color2})`};`;
  }
}

// Both edges are always set, or the merchant's own CSS could supply the other one.
function positionRules(position: WidgetDesign['position'], offset: number, lift = 0): string {
  return position === 'bottom-left'
    ? `bottom: ${offset + lift}px; left: ${offset}px; right: auto;`
    : `bottom: ${offset + lift}px; right: ${offset}px; left: auto;`;
}

export type BubbleStyleInput = Pick<
  WidgetDesign,
  | 'size' | 'shape' | 'style' | 'color1' | 'color2' | 'shadow' | 'rings'
  | 'position' | 'offset'
  | 'theme'
  | 'barWidth' | 'barHeight' | 'panelHeight'
> & Partial<Pick<WidgetDesign, 'panelSurface'>>;

// Themes force iframe width and position with !important, so only !important lets these rules win.
function pinned(css: string): string {
  return css.replace(/;/g, ' !important;');
}

export function getBubbleStyles(config: BubbleStyleInput): string {
  const isBlob = config.style === 'blob';
  const isLiquidGlass = config.style === 'liquid-glass';
  const p = palette(config);
  const onLeft = config.position === 'bottom-left';

  return `
    #sa-widget-bubble {
      position: fixed; ${positionRules(config.position, config.offset)}
      width: ${config.size}px;
      height: ${config.size}px;
      z-index: 2147483647; cursor: pointer;
      transition: transform 0.2s cubic-bezier(0.2, 0.8, 0.2, 1);
      -webkit-tap-highlight-color: transparent;
      touch-action: none;
      ${config.shadow && !isBlob ? 'filter: drop-shadow(0 1px 2px rgba(0,0,0,0.12)) drop-shadow(0 8px 20px rgba(0,0,0,0.14));' : ''}
      ${isBlob ? 'animation: sa-blob-float 3s ease-in-out infinite;' : ''}
    }
    #sa-widget-bubble:hover { transform: scale(1.05); }
    #sa-widget-bubble:active { transform: scale(0.96); }
    #sa-widget-bubble:focus-visible { outline: 2px solid ${config.color1}; outline-offset: 4px; }
    #sa-widget-bubble.sa-dragging { cursor: grabbing !important; transition: none !important; will-change: transform !important; }
    #sa-widget-bubble.sa-docked-sideline {
      width: 5px !important; height: 42px !important; border-radius: 999px !important;
      background: ${config.color1} !important; box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.18), 0 0 0 2px rgba(255, 255, 255, 0.22) !important;
      animation: none !important; filter: none !important;
      cursor: pointer !important;
      opacity: 0.65 !important;
      transition: opacity 0.2s ease !important;
    }
    #sa-widget-bubble.sa-docked-sideline.sa-docked-right { right: 10px !important; left: auto !important; }
    #sa-widget-bubble.sa-docked-sideline.sa-docked-left { left: 10px !important; right: auto !important; }
    #sa-widget-bubble.sa-docked-sideline #sa-widget-bubble-inner { opacity: 0 !important; pointer-events: none !important; }
    #sa-widget-bubble.sa-docked-sideline::before { content: "" !important; position: absolute !important; inset: -10px -15px !important; cursor: pointer !important; }
    #sa-widget-bubble.sa-docked-sideline:hover { opacity: 1 !important; transform: none !important; }

    ${isBlob ? `
    #sa-widget-bubble-inner {
      width: 100%; height: 100%;
      transition: opacity 0.25s ease;
      display: flex; align-items: center; justify-content: center;
      position: relative; overflow: visible; background: transparent;
    }
    #sa-widget-blob-svg {
      width: 100%; height: 100%;
      filter: drop-shadow(0 8px 22px ${config.color1}4d) drop-shadow(0 2px 8px ${config.color1}33);
    }
    #sa-widget-blob-face { pointer-events: none; transition: transform 0.12s ease-out; }
    @keyframes sa-blob-float {
      0%, 100% { transform: translateY(0); }
      50% { transform: translateY(-5px); }
    }
    ` : `
    #sa-widget-bubble-inner {
      width: 100%; height: 100%;
      transition: opacity 0.25s ease;
      ${isLiquidGlass ? 'border-radius: 50%;' : `clip-path: ${CIRCLE};`}
      ${launcherBackground(config)}
      display: flex; align-items: center; justify-content: center;
      position: relative; overflow: hidden;
    }
    `}

    ${isLiquidGlass ? `
    @keyframes sa-glass-shimmer {
      0% { transform: translateX(-100%) rotate(45deg); }
      100% { transform: translateX(200%) rotate(45deg); }
    }
    #sa-widget-bubble-inner::before {
      content: ''; position: absolute;
      width: 40%; height: 200%;
      background: linear-gradient(90deg, transparent, rgba(255,255,255,0.15), transparent);
      animation: sa-glass-shimmer 4s ease-in-out infinite;
      pointer-events: none; z-index: 1;
    }
    #sa-widget-bubble-inner::after {
      content: ''; position: absolute; inset: 2px; border-radius: 50%;
      background: linear-gradient(135deg, rgba(255,255,255,0.12) 0%, transparent 50%);
      pointer-events: none; z-index: 1;
    }
    ` : ''}

    ${config.style === 'noise' ? `
    #sa-widget-bubble-inner::after {
      content: ''; position: absolute; inset: 0;
      background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
      opacity: 0.12; mix-blend-mode: overlay; pointer-events: none;
    }` : ''}

    #sa-widget-bubble-icon {
      position: relative; z-index: 2;
      display: flex; align-items: center; justify-content: center;
    }
    #sa-widget-bubble-icon svg {
      width: ${Math.round(config.size * 0.42)}px;
      height: ${Math.round(config.size * 0.42)}px;
    }

    /* Every property is set: the greeting sits in the merchant's page and must not inherit its styles. */
    #sa-widget-greet {
      position: fixed; ${positionRules(config.position, config.offset, config.size + 12)}
      z-index: 2147483646; box-sizing: border-box; margin: 0;
      max-width: min(320px, calc(100vw - ${config.offset * 2 + 8}px)); padding: 7px 14px; border-radius: 999px;
      background: ${p.chip}; color: ${p.textStrong}; border: 1px solid ${p.border}; box-shadow: ${p.chipShadow};
      font: 500 13px/1.5 ${FONT_STACK}; letter-spacing: -0.006em; text-align: left; cursor: pointer;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
      transform-origin: ${onLeft ? 'left' : 'right'} bottom;
      animation: sa-greet-in 0.32s cubic-bezier(0.2, 0.8, 0.2, 1);
      transition: opacity 0.25s ease, transform 0.25s ease;
    }
    #sa-widget-greet.out { opacity: 0; transform: translateY(6px) scale(0.98); }
    @keyframes sa-greet-in { from { opacity: 0; transform: translateY(8px) scale(0.96); } }

    ${getGooStyles(config, p, positionRules(config.position, config.offset + 4))}

    ${config.rings ? `
    @keyframes sa-ring-pulse {
      0% { transform: scale(1); opacity: 0.4; }
      100% { transform: scale(1.8); opacity: 0; }
    }
    #sa-widget-ring-1, #sa-widget-ring-2 {
      position: fixed; ${positionRules(config.position, config.offset)}
      width: ${config.size}px; height: ${config.size}px;
      z-index: 2147483646; clip-path: ${CIRCLE};
      background: ${config.color1}22; pointer-events: none;
    }
    #sa-widget-ring-1 { animation: sa-ring-pulse 2s cubic-bezier(0,0,0.2,1) infinite; }
    #sa-widget-ring-2 { animation: sa-ring-pulse 2.5s cubic-bezier(0,0,0.2,1) infinite; animation-delay: 0.3s; }
    ` : ''}

    ${pinned(`
    #sa-widget-iframe {
      position: fixed; ${positionRules(config.position, config.offset + 4)}
      margin: 0; min-width: 0; min-height: 0;
      /* min() keeps the panel on screen on narrow phones. */
      width: min(${BUBBLE_PANEL.width}px, calc(100vw - ${config.offset * 2 + 8}px));
      height: ${BUBBLE_PANEL.height}px; max-height: calc(100vh - ${config.offset * 2 + 8}px);
      border: none; z-index: 2147483647; border-radius: ${PANEL_RADIUS}px;
      box-shadow: 0 4px 24px rgba(0,0,0,0.12), 0 1px 4px rgba(0,0,0,0.06);
      opacity: 0; transform: translateY(8px) scale(0.98);
      transform-origin: ${config.position === 'bottom-left' ? 'left' : 'right'} bottom;
      pointer-events: none;
      /* Hidden after the fade, so a closed panel leaves the tab order and screen readers. */
      visibility: hidden;
      transition: opacity 0.2s ease, transform 0.22s cubic-bezier(0.2, 0.8, 0.2, 1), visibility 0s 0.22s;
    }
    #sa-widget-iframe.open {
      opacity: 1; transform: none; pointer-events: auto;
      visibility: visible; transition-delay: 0s;
    }
    #sa-widget-iframe.sa-goo { transform: none; transition: visibility 0s 0.5s, box-shadow 0.3s ease; }
    #sa-widget-iframe.sa-goo.open { transition: visibility 0s, box-shadow 0.3s ease; }

    /* The search-bar iframe is a transparent stage; the bar and chips draw their own surfaces. */
    #sa-widget-iframe.search-bar-mode {
      position: fixed;
      bottom: ${config.offset + 4 - STAGE_PAD}px; left: 50%; right: auto;
      width: ${config.barWidth + 2 * STAGE_PAD}px; max-width: calc(90vw + ${2 * STAGE_PAD}px); height: ${config.barHeight + 8 + 2 * STAGE_PAD}px;
      border: none; background: transparent; box-shadow: none; border-radius: 0;
      z-index: 2147483647;
      opacity: 1; transform: translateX(-50%); pointer-events: auto; visibility: visible;
      transition: height 0.42s cubic-bezier(0.22, 1, 0.36, 1),
                  width 0.5s cubic-bezier(0.22, 1, 0.36, 1),
                  border-radius 0.4s ease,
                  box-shadow 0.4s ease;
    }

    #sa-widget-iframe.search-bar-mode.sa-docked-sideline {
      left: auto;
      right: 0;
      width: 24px;
      max-width: 24px;
      height: 52px;
      min-height: 52px;
      background: transparent;
      box-shadow: none;
      border-radius: 999px;
      cursor: pointer;
      z-index: 2147483647;
      transform: none;
      transition: width 0.25s cubic-bezier(0.16, 1, 0.3, 1),
                  height 0.25s cubic-bezier(0.16, 1, 0.3, 1),
                  transform 0.3s cubic-bezier(0.16, 1, 0.3, 1);
    }
    #sa-widget-iframe.search-bar-mode.sa-docked-sideline.sa-docked-left {
      left: 0;
      right: auto;
    }

    /* Room for three question chips above the bar. */
    #sa-widget-iframe.search-bar-mode.primed {
      height: ${config.barHeight + 198 + 2 * STAGE_PAD}px;
    }

    #sa-widget-iframe.search-bar-mode.open {
      left: 50%; right: auto;
      width: ${Math.max(config.barWidth + 128, 520)}px; max-width: 90vw;
      height: calc(100vh - 32px);
      height: calc(100dvh - 32px);
      max-height: 98dvh;
      border-radius: 0; transform: translateX(-50%);
      background: transparent; box-shadow: none;
    }
    @media (max-width: 900px) {
      #sa-widget-iframe.search-bar-mode { width: calc(92vw + ${2 * STAGE_PAD}px); }
      #sa-widget-iframe.search-bar-mode.primed { width: calc(92vw + ${2 * STAGE_PAD}px); height: ${config.barHeight + 216 + 2 * STAGE_PAD}px; }
      #sa-widget-iframe.search-bar-mode.open {
        bottom: 0px;
        width: 92vw;
        height: calc(100vh - 4vw);
        height: calc(100dvh - 4vw);
        max-height: calc(100dvh - 4vw);
      }
    }
    `)}
    /* Bubble widget mobile: same full-screen panel size as the search-bar widget.
     * These rules must be OUTSIDE pinned() so they override the pinned !important base sizes. */
    @media (max-width: 900px) {
      #sa-widget-iframe:not(.search-bar-mode) {
        left: 4vw !important;
        right: auto !important;
        bottom: 2vw !important;
        width: 92vw !important;
        height: calc(100vh - 4vw) !important;
        height: calc(100dvh - 4vw) !important;
        max-height: calc(100dvh - 4vw) !important;
        border-radius: 22px !important;
        transform-origin: center bottom !important;
      }
    }

    ${config.panelSurface === 'glass' ? pinned(glassPageStyles()) : ''}

    @media (prefers-reduced-motion: reduce) {
      #sa-widget-bubble, #sa-widget-blob-svg, #sa-widget-ring-1, #sa-widget-ring-2,
      #sa-widget-bubble-inner::before, #sa-widget-greet { animation: none !important; }
      #sa-widget-greet { transition: none !important; }
      #sa-widget-iframe:not(.search-bar-mode) { transform: none !important; }
      #sa-widget-iframe.search-bar-mode, #sa-widget-glass { transition: none !important; }
    }
  `;
}
