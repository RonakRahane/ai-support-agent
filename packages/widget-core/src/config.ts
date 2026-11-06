// Mirrors apps/api/app/core/widget/config.py; tests/contract.test.ts checks the numbers match.

export const LAUNCHER_LAYOUTS = ['bubble', 'search-bar'] as const;
export type LauncherLayout = (typeof LAUNCHER_LAYOUTS)[number];

export const LAUNCHER_STYLES = [
  'gradient', 'solid', 'noise', 'glass', 'liquid-glass', 'blob',
  'aurora', 'sunset', 'ocean', 'neon', 'candy', 'emerald', 'midnight',
  'fire', 'frost',
] as const;

export const LAUNCHER_SHAPES = ['circle'] as const;
export const LAUNCHER_ICONS = ['chat', 'smiley', 'arrow-up', 'grid', 'lines'] as const;

export const LAUNCHER_POSITIONS = ['bottom-right', 'bottom-left'] as const;
export type LauncherPosition = (typeof LAUNCHER_POSITIONS)[number];

export const WIDGET_THEMES = ['light', 'dark'] as const;
export type WidgetTheme = (typeof WIDGET_THEMES)[number];

export const PANEL_SURFACES = ['solid', 'glass'] as const;
export type PanelSurface = (typeof PANEL_SURFACES)[number];

export interface WidgetDesign {
  layout: LauncherLayout;
  style: string;
  // theme is the panel's; barTheme is the search bar's own.
  theme: WidgetTheme;
  barTheme: WidgetTheme;
  panelSurface: PanelSurface;
  shape: string;
  color1: string;
  color2: string;
  icon: string;
  iconColor: string;
  size: number;
  shadow: boolean;
  rings: boolean;
  greeting: string;
  placeholder: string;
  position: LauncherPosition;
  offset: number;
  suggestions: string[];
  showSuggestions: boolean;
  showSources: boolean;
  showActivity: boolean;
  barWidth: number;
  barHeight: number;
  panelHeight: number;
  privacyUrl: string;
}

// poweredBy comes from the plan, not the design, so a snippet cannot override it.
export type ResolvedWidget = WidgetDesign & { agentName: string; poweredBy: boolean };

// Margin around the bar so its shadow fits inside the iframe instead of being clipped.
export const STAGE_PAD = 24;

export const PANEL_RADIUS = 22;

export const GREETING_MS = 3000;

export const BUBBLE_PANEL = {
  width: 400,
  height: 680,
  minWidth: 320,
  minHeight: 440,
  maxWidthShare: 0.75,
} as const;

export const SEARCH_CARD = {
  minWidth: 420,
  maxWidth: 1100,
  minHeight: 360,
  maxHeight: 960,
} as const;

export const DESIGN_DEFAULTS: Readonly<WidgetDesign> = {
  layout: 'bubble',
  style: 'gradient',
  theme: 'light',
  barTheme: 'light',
  panelSurface: 'solid',
  shape: 'circle',
  color1: '#6366f1',
  color2: '#8b5cf6',
  icon: 'chat',
  iconColor: '#ffffff',
  size: 64,
  shadow: true,
  rings: false,
  greeting: 'Hi there 👋 How can I help you today?',
  placeholder: 'Ask a question',
  position: 'bottom-right',
  offset: 20,
  suggestions: [
    'What can I ask you about?',
    'How do returns work?',
    'How long does delivery take?',
  ],
  showSuggestions: true,
  showSources: true,
  showActivity: true,
  barWidth: 520,
  barHeight: 54,
  panelHeight: 520,
  privacyUrl: '',
};

export const DEFAULT_AGENT_NAME = 'AI Support';

// Mirrored by WidgetDesignModel in the API. Below size.min a launcher is too small to tap.
export const DESIGN_LIMITS = {
  greeting: 400,
  placeholder: 120,
  agentName: 60,
  token: 32,
  size: { min: 36, max: 160 },
  offset: { min: 0, max: 120 },
  suggestion: 120,
  suggestions: 3,
  barWidth: { min: 320, max: 900 },
  barHeight: { min: 44, max: 72 },
  panelHeight: { min: 360, max: 1200 },
  privacyUrl: 300,
} as const;

export const DESIGN_FIELDS = Object.keys(DESIGN_DEFAULTS) as readonly DesignField[];

export type DesignField = keyof WidgetDesign;

export type DesignOverrides = Partial<Record<DesignField, string>>;

export const HEX_PATTERN = /^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/i;

// Only full http(s) addresses pass, since the privacy note links here.
export const URL_PATTERN = /^https?:\/\/[^\s"'<>]+$/i;

export function asText(value: unknown, max: number, fallback: string): string {
  if (typeof value !== 'string') return fallback;
  const trimmed = value.trim();
  return trimmed ? trimmed.slice(0, max) : fallback;
}

const LEGACY_PLACEHOLDER = 'Ask a question or click to open AI assistant...';

function asPlaceholder(value: unknown, fallback: string): string {
  const text = asText(value, DESIGN_LIMITS.placeholder, fallback);
  return text === LEGACY_PLACEHOLDER ? fallback : text;
}

function asTheme(value: unknown, fallback: WidgetTheme): WidgetTheme {
  return (WIDGET_THEMES as readonly string[]).includes(value as string) ? (value as WidgetTheme) : fallback;
}

export function asHex(value: unknown, fallback: string): string {
  return typeof value === 'string' && HEX_PATTERN.test(value.trim())
    ? value.trim().toLowerCase()
    : fallback;
}

// A greeting never set gets the default; one cleared on purpose stays empty.
function asGreeting(value: unknown, fallback: string): string {
  return typeof value === 'string' ? value.trim().slice(0, DESIGN_LIMITS.greeting) : fallback;
}

export function asUrl(value: unknown): string {
  const url = typeof value === 'string' ? value.trim() : '';
  return url.length <= DESIGN_LIMITS.privacyUrl && URL_PATTERN.test(url) ? url : '';
}

export function asBool(value: unknown, fallback: boolean): boolean {
  if (typeof value === 'boolean') return value;
  if (value === 'true') return true;
  if (value === 'false') return false;
  return fallback;
}

export function asBounded(
  value: unknown,
  bounds: { min: number; max: number },
  fallback: number,
): number {
  const n = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(n)) return fallback;
  return Math.min(bounds.max, Math.max(bounds.min, Math.round(n)));
}

export function snakeCase(key: string): string {
  return key.replace(/[A-Z]/g, (c) => `_${c.toLowerCase()}`);
}

export function readDesign(raw: unknown): WidgetDesign {
  const source = (raw ?? {}) as Record<string, unknown>;
  const pick = (field: DesignField): unknown => {
    const camel = source[field];
    if (camel !== undefined && camel !== null) return camel;
    return source[snakeCase(field)];
  };
  const d = DESIGN_DEFAULTS;
  const theme = asTheme(pick('theme'), d.theme);

  return {
    layout: pick('layout') === 'search-bar' ? 'search-bar' : 'bubble',
    style: asText(pick('style'), DESIGN_LIMITS.token, d.style),
    theme,
    // Older designs without barTheme keep the bar in the card's theme.
    barTheme: asTheme(pick('barTheme'), theme),
    panelSurface: pick('panelSurface') === 'glass' ? 'glass' : 'solid',
    shape: asText(pick('shape'), DESIGN_LIMITS.token, d.shape),
    color1: asHex(pick('color1'), d.color1),
    color2: asHex(pick('color2'), d.color2),
    icon: asText(pick('icon'), DESIGN_LIMITS.token, d.icon),
    iconColor: asHex(pick('iconColor'), d.iconColor),
    size: asBounded(pick('size'), DESIGN_LIMITS.size, d.size),
    shadow: asBool(pick('shadow'), d.shadow),
    rings: asBool(pick('rings'), d.rings),
    greeting: asGreeting(pick('greeting'), d.greeting),
    placeholder: asPlaceholder(pick('placeholder'), d.placeholder),
    position: pick('position') === 'bottom-left' ? 'bottom-left' : 'bottom-right',
    offset: asBounded(pick('offset'), DESIGN_LIMITS.offset, d.offset),
    suggestions: asSuggestions(pick('suggestions')),
    showSuggestions: asBool(pick('showSuggestions'), d.showSuggestions),
    showSources: asBool(pick('showSources'), d.showSources),
    showActivity: asBool(pick('showActivity'), d.showActivity),
    barWidth: asBounded(pick('barWidth'), DESIGN_LIMITS.barWidth, d.barWidth),
    barHeight: asBounded(pick('barHeight'), DESIGN_LIMITS.barHeight, d.barHeight),
    panelHeight: asBounded(pick('panelHeight'), DESIGN_LIMITS.panelHeight, d.panelHeight),
    privacyUrl: asUrl(pick('privacyUrl')),
  };
}

function asSuggestions(raw: unknown): string[] {
  const cleaned = Array.isArray(raw)
    ? raw
        .filter((entry): entry is string => typeof entry === 'string' && entry.trim() !== '')
        .map((entry) => entry.trim().slice(0, DESIGN_LIMITS.suggestion))
        .slice(0, DESIGN_LIMITS.suggestions)
    : [];
  // Empty means the defaults: older drafts saved [], which would open an empty box.
  return cleaned.length ? cleaned : [...DESIGN_DEFAULTS.suggestions];
}

// The server's design wins; a snippet overrides it only through data-override-* attributes.
export function resolveDesign(
  server: Record<string, unknown>,
  overrides: DesignOverrides = {},
): ResolvedWidget {
  const merged: Record<string, unknown> = { ...server };
  for (const field of DESIGN_FIELDS) {
    const own = overrides[field];
    if (own !== undefined && own !== '') merged[field] = own;
  }

  return {
    ...readDesign(merged),
    agentName: asText(server.name, DESIGN_LIMITS.agentName, DEFAULT_AGENT_NAME),
    poweredBy: server.powered_by === true,
  };
}

export function sameDesign(a: WidgetDesign, b: WidgetDesign): boolean {
  return DESIGN_FIELDS.every((field) => {
    const left = a[field];
    const right = b[field];
    if (Array.isArray(left) || Array.isArray(right)) {
      const l = Array.isArray(left) ? left : [];
      const r = Array.isArray(right) ? right : [];
      return l.length === r.length && l.every((item, i) => item === r[i]);
    }
    return left === right;
  });
}
