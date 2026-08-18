import assert from 'node:assert/strict';
import test from 'node:test';

import {
  DESIGN_DEFAULTS, DESIGN_FIELDS, DESIGN_LIMITS,
  LAUNCHER_ICONS, LAUNCHER_LAYOUTS, LAUNCHER_POSITIONS, LAUNCHER_SHAPES, LAUNCHER_STYLES,
  PANEL_SURFACES, WIDGET_THEMES,
  readDesign, resolveDesign, sameDesign,
  type WidgetDesign,
} from '../src/config.ts';

test('server config beats the built-in defaults', () => {
  const design = resolveDesign({ color1: '#010203', size: 96 });
  assert.equal(design.color1, '#010203');
  assert.equal(design.size, 96);
  assert.equal(design.color2, DESIGN_DEFAULTS.color2);
});

test('an explicit data-override-* beats the server', () => {
  const design = resolveDesign({ color1: '#010203' }, { color1: '#0a0b0c' });
  assert.equal(design.color1, '#0a0b0c');
});

test('a blank override is not a choice and does not shadow the server', () => {
  const design = resolveDesign({ color1: '#010203' }, { color1: '' });
  assert.equal(design.color1, '#010203');
});

test('the API snake_case spelling is read as well as camelCase', () => {
  const design = resolveDesign({ icon_color: '#112233' });
  assert.equal(design.iconColor, '#112233');
});

test('one invalid field degrades that field alone', () => {
  const design = resolveDesign({ color1: 'rebeccapurple', color2: '#abcdef', size: 'huge' });
  assert.equal(design.color1, DESIGN_DEFAULTS.color1, 'bad hex falls back');
  assert.equal(design.color2, '#abcdef', 'the neighbouring good value survives');
  assert.equal(design.size, DESIGN_DEFAULTS.size, 'non-numeric size falls back');
});

test('size and offset are clamped to the bounds the renderer can draw', () => {
  assert.equal(resolveDesign({ size: 4 }).size, DESIGN_LIMITS.size.min);
  assert.equal(resolveDesign({ size: 9000 }).size, DESIGN_LIMITS.size.max);
  assert.equal(resolveDesign({ offset: -40 }).offset, DESIGN_LIMITS.offset.min);
  assert.equal(resolveDesign({ offset: 10_000 }).offset, DESIGN_LIMITS.offset.max);
});

test('merchant free text is capped so one paste cannot break the layout', () => {
  const long = 'x'.repeat(5000);
  const design = resolveDesign({ greeting: long, placeholder: long, name: long });
  assert.equal(design.greeting.length, DESIGN_LIMITS.greeting);
  assert.equal(design.placeholder.length, DESIGN_LIMITS.placeholder);
  assert.equal(design.agentName.length, DESIGN_LIMITS.agentName);
});

test('a greeting cleared on purpose stays empty; one never set is the default', () => {
  assert.equal(resolveDesign({ greeting: '' }).greeting, '');
  assert.equal(resolveDesign({ greeting: '   ' }).greeting, '');
  assert.equal(resolveDesign({}).greeting, DESIGN_DEFAULTS.greeting);
  assert.equal(resolveDesign({ greeting: 42 }).greeting, DESIGN_DEFAULTS.greeting);
});

test('the privacy link is kept only as a full http(s) address', () => {
  assert.equal(resolveDesign({ privacy_url: ' https://shop.example/policies/privacy ' }).privacyUrl, 'https://shop.example/policies/privacy');
  for (const bad of ['javascript:alert(1)', 'www.shop.example', 'https://shop.example/a b', `https://x.example/${'a'.repeat(DESIGN_LIMITS.privacyUrl)}`, 42]) {
    assert.equal(resolveDesign({ privacyUrl: bad }).privacyUrl, '', String(bad).slice(0, 40));
  }
  assert.equal(DESIGN_DEFAULTS.privacyUrl, '', 'no policy address until the merchant gives one');
  assert.equal(DESIGN_LIMITS.privacyUrl, 300, 'apps/api MAX_PRIVACY_URL says the same');
});

test('the agent name comes from the server and cannot be overridden', () => {
  assert.ok(!DESIGN_FIELDS.includes('agentName' as never));
  const design = resolveDesign(
    { name: 'Acme Support' },
    { greeting: 'hi' } as Record<string, string>,
  );
  assert.equal(design.agentName, 'Acme Support');
});

test('an unknown layout is the bubble, never an unrenderable third thing', () => {
  assert.equal(resolveDesign({ layout: 'carousel' }).layout, 'bubble');
  assert.equal(resolveDesign({ layout: 'search-bar' }).layout, 'search-bar');
});

test('sameDesign compares every field in the contract', () => {
  for (const field of DESIGN_FIELDS) {
    const a = { ...DESIGN_DEFAULTS } as WidgetDesign;
    const b = { ...DESIGN_DEFAULTS, [field]: mutate(a[field]) } as WidgetDesign;
    assert.equal(
      sameDesign(a, b), false,
      `sameDesign ignored a change to "${field}", so an edit to it would never be saved or published`,
    );
  }
});

function mutate(value: WidgetDesign[keyof WidgetDesign]): unknown {
  if (typeof value === 'boolean') return !value;
  if (typeof value === 'number') return value + 1;
  if (Array.isArray(value)) return [...value, 'a new question'];
  return `${value}-changed`;
}

test('readDesign of a stored design round-trips it unchanged', () => {
  const stored: WidgetDesign = {
    ...DESIGN_DEFAULTS,
    layout: 'search-bar', style: 'blob', shape: 'circle', color1: '#123456',
    color2: '#654321', icon: 'lines', iconColor: '#000000', size: 120,
    shadow: false, rings: true, greeting: 'Hello', placeholder: 'Ask',
    position: 'bottom-left', offset: 40,
  };
  assert.deepEqual(readDesign(stored), stored);
});

test('every enumerated value is a value the contract can hold', () => {
  for (const layout of LAUNCHER_LAYOUTS) {
    assert.equal(readDesign({ layout }).layout, layout);
  }
  for (const style of LAUNCHER_STYLES) {
    assert.equal(readDesign({ style }).style, style);
  }
  for (const shape of LAUNCHER_SHAPES) {
    assert.equal(readDesign({ shape }).shape, shape);
  }
  for (const icon of LAUNCHER_ICONS) {
    assert.equal(readDesign({ icon }).icon, icon);
  }
  for (const position of LAUNCHER_POSITIONS) {
    assert.equal(readDesign({ position }).position, position);
  }
  for (const theme of WIDGET_THEMES) {
    assert.equal(readDesign({ theme }).theme, theme);
  }
});

test('the panel is solid unless glass was chosen, in either theme', () => {
  assert.equal(DESIGN_DEFAULTS.panelSurface, 'solid');
  for (const panelSurface of PANEL_SURFACES) {
    assert.equal(readDesign({ panelSurface }).panelSurface, panelSurface);
    assert.equal(readDesign({ theme: 'dark', panel_surface: panelSurface }).panelSurface, panelSurface, 'snake_case from the API');
  }
  assert.equal(readDesign({ panelSurface: 'frosted' }).panelSurface, 'solid', 'an unknown surface is the solid one');
});

test('the bar keeps the card\'s theme until it is given its own', () => {
  assert.equal(readDesign({ theme: 'dark' }).barTheme, 'dark', 'a design saved before the field');
  assert.equal(readDesign({ theme: 'dark', bar_theme: 'light' }).barTheme, 'light', 'snake_case from the API');
  assert.equal(readDesign({ theme: 'light', barTheme: 'dark' }).barTheme, 'dark');
  assert.equal(readDesign({ theme: 'dark', barTheme: 'sepia' }).barTheme, 'dark', 'an unknown one falls back to the card\'s');
});

test('the theme is light unless dark was chosen', () => {
  assert.equal(readDesign({}).theme, 'light');
  assert.equal(readDesign({ theme: 'dark' }).theme, 'dark');
  assert.equal(readDesign({ theme: 'sepia' }).theme, 'light', 'an unknown theme is not a third look');
});

test('sameDesign compares the suggestions by value, not by identity', () => {
  const a = { ...DESIGN_DEFAULTS, suggestions: ['one', 'two'] } as WidgetDesign;
  const b = { ...DESIGN_DEFAULTS, suggestions: ['one', 'two'] } as WidgetDesign;
  assert.equal(sameDesign(a, b), true, 'two equal designs were reported as different');

  const reordered = { ...DESIGN_DEFAULTS, suggestions: ['two', 'one'] } as WidgetDesign;
  assert.equal(sameDesign(a, reordered), false, 'order is what the visitor sees');

  const shorter = { ...DESIGN_DEFAULTS, suggestions: ['one'] } as WidgetDesign;
  assert.equal(sameDesign(a, shorter), false, 'a removed question is a change');
});

test('readDesign refuses anything that is not a real question', () => {
  const design = readDesign({
    suggestions: ['  Where is my order?  ', '', null, 42, 'Returns?', 'Sizing?', 'A fourth'],
  });
  assert.deepEqual(design.suggestions, ['Where is my order?', 'Returns?', 'Sizing?']);
});

test('the bar invites a question, and the old shipped placeholder counts as unset', () => {
    assert.equal(DESIGN_DEFAULTS.placeholder, 'Ask a question');
    assert.equal(DESIGN_DEFAULTS.showSuggestions, true);
    const legacy = resolveDesign({ placeholder: 'Ask a question or click to open AI assistant...' }, {});
    assert.equal(legacy.placeholder, 'Ask a question');
    const own = resolveDesign({ placeholder: 'How can we help?' }, {});
    assert.equal(own.placeholder, 'How can we help?');
    const off = resolveDesign({ showSuggestions: false, suggestions: [] }, {});
    assert.equal(off.showSuggestions, false);
    assert.equal(off.suggestions.length, 3, 'the list still falls back; the switch is what turns chips off');
});

test('sources and activity show under answers until the merchant turns them off', () => {
  assert.equal(DESIGN_DEFAULTS.showSources, true);
  assert.equal(DESIGN_DEFAULTS.showActivity, true);
  const off = resolveDesign({ show_sources: false, show_activity: 'false' });
  assert.equal(off.showSources, false, 'the API spelling is read');
  assert.equal(off.showActivity, false);
  assert.equal(resolveDesign({ showSources: 'maybe' }).showSources, true, 'an unreadable value keeps the default');
});
