import type { WidgetDesign } from '../config';
import type { Palette } from './palette';

export function getGooStyles(config: Pick<WidgetDesign, 'position' | 'size'>, p: Pick<Palette, 'frame'>, place: string): string {
  const s = config.size;
  return `
    #sa-widget-goo {
      position: fixed; ${place}
      z-index: 2147483646; pointer-events: none;
      filter: url(#sa-widget-goo-f) drop-shadow(0 8px 20px rgba(0,0,0,0.16));
    }
    #sa-widget-goo.done { opacity: 0; transition: opacity 0.25s; }
    #sa-widget-goo svg { position: absolute; width: 0; height: 0; }
    #sa-widget-goo div {
      position: absolute; ${config.position === 'bottom-left' ? 'left' : 'right'}: -9px; bottom: -9px; margin: 0;
      width: ${s + 10}px; height: ${s + 10}px; border-radius: 50%; background: ${p.frame};
    }
  `;
}
