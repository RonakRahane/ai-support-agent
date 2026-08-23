import type { WidgetDesign, WidgetTheme } from '../config';

export interface Palette {
  theme: WidgetTheme;
  surface: string;
  // Opaque: an iframe cannot blur what is behind it, so page text would show through.
  surfaceAlt: string;
  frame: string;
  well: string;
  raised: string;
  chip: string;
  chipHover: string;
  field: string;
  border: string;
  borderSubtle: string;
  borderStrong: string;
  text: string;
  textStrong: string;
  textMuted: string;
  textFaint: string;
  chipShadow: string;
  hoverWash: string;
  focusRing: string;
  scrollThumb: string;
  // Colour of the message box's > prompt mark.
  prompt: string;
  accent: string;
  onAccent: string;
  accentBlend: string;
  accentSoft: string;
  ink: string;
  onInk: string;
  send: string;
  onSend: string;
}

type Tones = Omit<
  Palette,
  'theme' | 'accent' | 'onAccent' | 'accentBlend' | 'accentSoft' | 'send' | 'onSend'
>;

const DARK: Tones = {
  surface: '#090a0f',
  surfaceAlt: '#131316',
  frame: '#131316',
  well: '#0b0b0e',
  raised: '#1f1f23',
  chip: '#1c1c20',
  chipHover: '#27272c',
  field: '#18181b',
  border: 'rgba(255,255,255,0.09)',
  borderSubtle: 'rgba(255,255,255,0.06)',
  borderStrong: 'rgba(255,255,255,0.22)',
  text: '#e4e4e7',
  textStrong: '#fafafa',
  textMuted: '#a1a1aa',
  textFaint: '#76767f',
  chipShadow: '0 1px 2px rgba(0,0,0,0.3), 0 6px 16px rgba(0,0,0,0.3)',
  hoverWash: 'rgba(255,255,255,0.07)',
  focusRing: 'rgba(255,255,255,0.55)',
  scrollThumb: 'rgba(255,255,255,0.15)',
  prompt: '#56c271',
  ink: '#f4f4f5',
  onInk: '#0b0c10',
};

const LIGHT: Tones = {
  surface: '#ffffff',
  surfaceAlt: '#ffffff',
  frame: '#f4f4f5',
  well: '#ffffff',
  raised: '#f4f4f5',
  chip: '#ffffff',
  chipHover: '#f4f4f5',
  field: '#ffffff',
  border: 'rgba(0,0,0,0.08)',
  borderSubtle: 'rgba(0,0,0,0.06)',
  borderStrong: 'rgba(0,0,0,0.2)',
  text: '#27272a',
  textStrong: '#09090b',
  textMuted: '#6b6b74',
  textFaint: '#8e8e98',
  chipShadow: '0 1px 2px rgba(0,0,0,0.05), 0 4px 12px rgba(0,0,0,0.07)',
  hoverWash: 'rgba(0,0,0,0.05)',
  focusRing: 'rgba(0,0,0,0.45)',
  scrollThumb: 'rgba(0,0,0,0.15)',
  prompt: '#1a7f37',
  ink: '#18181b',
  onInk: '#fafafa',
};

// A non-hex colour reads as mid-grey, which picks white text: the safer failure.
export function relativeLuminance(hex: string): number {
  const raw = hex.trim().replace(/^#/, '');
  const full = raw.length === 3 ? raw.split('').map((c) => c + c).join('') : raw;
  if (!/^[0-9a-f]{6}$/i.test(full)) return 0.2;
  const channel = (i: number) => {
    const c = parseInt(full.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(0) + 0.7152 * channel(2) + 0.0722 * channel(4);
}

// Threshold above 0.18 so mid-tones like the default indigo get white text, which still passes 4.4:1.
export function readableOn(hex: string): string {
  return relativeLuminance(hex) > 0.3 ? '#0f1115' : '#ffffff';
}

export function midpoint(a: string, b: string): string {
  const pair = (hex: string, i: number) => parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16);
  const mix = [0, 1, 2].map((i) => Math.round((pair(a, i) + pair(b, i)) / 2));
  return `#${mix.map((v) => v.toString(16).padStart(2, '0')).join('')}`;
}

export function palette(design: Pick<WidgetDesign, 'theme' | 'color1'> & Partial<Pick<WidgetDesign, 'color2'>>): Palette {
  const tones = design.theme === 'dark' ? DARK : LIGHT;
  const color2 = design.color2 ?? design.color1;
  const blended = color2.toLowerCase() !== design.color1.toLowerCase();
  return {
    ...tones,
    theme: design.theme,
    accent: design.color1,
    onAccent: readableOn(blended ? midpoint(design.color1, color2) : design.color1),
    accentBlend: blended ? `linear-gradient(135deg, ${design.color1}, ${color2})` : design.color1,
    accentSoft: withAlpha(design.color1, design.theme === 'dark' ? 0.22 : 0.16),
    send: color2,
    onSend: readableOn(color2),
  };
}

export function withAlpha(hex: string, alpha: number): string {
  const m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return `rgba(127,127,127,${alpha})`;
  let h = m[1]!;
  if (h.length === 3) h = h.split('').map((c) => c + c).join('');
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
  return `rgba(${r},${g},${b},${alpha})`;
}
