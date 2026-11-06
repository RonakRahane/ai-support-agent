import type { Palette } from './palette';

// The hairline keeps a pale send colour visible on a pale surface.
export function sendStyles(button: string, idle: string, p: Palette): string {
  return `
    ${button} {
      width: 32px; height: 32px; border-radius: 50%; flex-shrink: 0;
      display: flex; align-items: center; justify-content: center;
      color: ${p.onSend}; background: ${p.send}; box-shadow: inset 0 0 0 1px ${p.border};
      transition: background-color 0.15s, color 0.15s, opacity 0.15s;
    }
    ${button}:hover { opacity: 0.88; }
    ${idle}:not(.sa-stop) { background: ${p.send}; color: ${p.onSend}; opacity: 0.6; box-shadow: inset 0 0 0 1px ${p.border}; cursor: default; }
  `;
}
