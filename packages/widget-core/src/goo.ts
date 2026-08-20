// One clock drives the shape, the reveal and the fade, so the panel never lags behind its shape.

import { PANEL_RADIUS } from './config';
import { setHTML } from './html';

// WebKit draws SVG filters on HTML badly, so Safari and every iOS browser keep the plain fade.
const SAFARI = /^((?!chrome|android).)*safari/i;

// Blur, then an alpha cut that turns overlapping blur into a liquid join, then the sharp shapes on top.
const FILTER = '<svg><filter id="sa-widget-goo-f"><feGaussianBlur stdDeviation="5"/>'
  + '<feColorMatrix values="1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 18 -15" result="g"/>'
  + '<feComposite in="SourceGraphic" in2="g" operator="atop"/></filter></svg>';

export function gooAllowed(win: Window): boolean {
  return !SAFARI.test(win.navigator.userAgent) && !win.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

// A spring with a 0.2 bounce over t = 0..1, and an ease-in-out.
const spring = (t: number) => 1 - Math.exp(-8.38 * t) * (Math.cos(6.283 * t) + 1.333 * Math.sin(6.283 * t));
const ease = (t: number) => (t < 0.5 ? 2 * t * t : 1 - 2 * (1 - t) ** 2);

export interface GooFrame {
  // [side offset, bottom, width, height, radius], drawn 5px large because the filter eats about 5px per edge.
  shape: number[];
  // The panel's clip: [top, launcher side, bottom, far side, radius].
  clip: number[];
  show: number;
  twin: number;
}

// Where everything is at progress p (0..1) of an open or a close.
export function gooFrame(p: number, opening: boolean, size: number, w: number, h: number): GooFrame {
  const twin = [-9, -9, size + 10, size + 10, size / 2 + 5];
  const drop = [-14, size + 11, size + 20, size + 20, size / 2 + 10];
  const panel = [-5, -5, w + 10, h + 10, PANEL_RADIUS + 5];
  const [a, b, c] = opening ? [twin, drop, panel] : [panel, drop, twin];
  const split = opening ? 0.25 : 0.6;
  const first = p < split;
  const t = first ? p / split : (p - split) / (1 - split);
  const k = p >= 1 ? 1 : first || !opening ? ease(t) : spring(t);
  const from = first ? a : b;
  const to = first ? b : c;
  const shape = from.map((v, i) => v + (to[i]! - v) * k);
  const [o, bottom, width, height, radius] = shape as [number, number, number, number, number];
  return {
    shape,
    clip: [h - (bottom + height - 5), o + 5, bottom + 5, w - (o + width - 5), radius - 5].map((v) => Math.max(0, v)),
    show: opening ? Math.min(1, Math.max(0, (p - 0.27) / 0.13)) : Math.max(0, 1 - p / 0.2),
    twin: Math.min(1, (opening ? 1 - p : p) / 0.6),
  };
}

// Plays one open or close and returns a stop function that undoes everything it set.
export function playGoo(
  doc: Document, frame: HTMLElement, launcher: HTMLElement | null,
  design: { size: number; position: string; panelSurface?: string }, opening: boolean, isOpen: () => boolean,
): () => void {
  const win = doc.defaultView ?? window;
  const goo = doc.createElement('div');
  goo.id = 'sa-widget-goo';
  const w = frame.offsetWidth;
  const h = frame.offsetHeight;
  goo.style.width = `${w}px`;
  goo.style.height = `${h}px`;
  setHTML(goo, `${FILTER}<div></div><div></div>`);
  const [twin, blob] = Array.from(goo.querySelectorAll('div'));
  const left = design.position === 'bottom-left';
  const set = (prop: string, value: string) => frame.style.setProperty(prop, value, 'important');
  const clear = () => {
    for (const prop of ['clip-path', 'opacity', 'box-shadow']) frame.style.removeProperty(prop);
    if (launcher) launcher.style.opacity = '';
  };
  let stopped = false;
  let start = 0;
  const draw = (now: number) => {
    if (stopped) return;
    const p = start ? Math.min(1, Math.max(0, (now - start) / (opening ? 700 : 500))) : 0;
    const f = gooFrame(p, opening, design.size, w, h);
    const [o, bottom, width, height, radius] = f.shape;
    const [top, near, base, far, round] = f.clip;
    blob!.style.cssText = `${left ? 'left' : 'right'}:${o}px;bottom:${bottom}px;width:${width}px;height:${height}px;border-radius:${radius}px`;
    twin!.style.transform = `scale(${f.twin})`;
    set('clip-path', `inset(${top}px ${left ? far : near}px ${base}px ${left ? near : far}px round ${round}px)`);
    set('opacity', `${f.show}`);
    if (launcher) launcher.style.opacity = `${1 - f.show}`;
    // The filter needs an opaque drop, so a glass panel cross-fades with it.
    if (design.panelSurface === 'glass') goo.style.opacity = `${1 - f.show}`;
    if (p < 1) {
      // The clock starts on the first frame, so a slow first build does not skip the start.
      win.requestAnimationFrame((t) => {
        start ||= win.performance.now();
        draw(t);
      });
      return;
    }
    clear();
    // Faded rather than removed, so its shadow hands over to the panel's.
    goo.style.opacity = '';
    goo.classList.add('done');
    setTimeout(() => goo.remove(), 300);
    if (isOpen() && launcher) launcher.style.display = 'none';
  };
  if (launcher && !opening) launcher.style.display = '';
  // The panel's shadow would show past the clip; it comes back when the animation ends.
  set('box-shadow', 'none');
  doc.body.appendChild(goo);
  draw(0);
  return () => {
    stopped = true;
    clear();
    goo.remove();
  };
}
