import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import {
  DESIGN_DEFAULTS, LAUNCHER_ICONS, LAUNCHER_SHAPES, LAUNCHER_STYLES,
  type ResolvedWidget,
} from '../src/config.ts';
import { getBubbleStyles } from '../src/styles/launcher.ts';
import { bubbleInputMarkup, esc, noteMarkup, noticeLine, personCardMarkup, searchBarMarkup, setRichText } from '../src/chat/markup.ts';
import { getIconSvg } from '../src/launcher.ts';
import { reconnectDelayMs } from '../src/transport/live.ts';

// No DOM here, so mountWidget is not exercised; the stylesheet, markup and icons it emits are tested as strings.

function design(overrides: Partial<ResolvedWidget> = {}): ResolvedWidget {
  return { ...DESIGN_DEFAULTS, agentName: 'Acme Support', poweredBy: false, ...overrides };
}

test('every launcher treatment paints something', () => {
  for (const style of LAUNCHER_STYLES) {
    const css = getBubbleStyles(design({ style }));
    const paints = /background:\s*(?:linear-gradient|#|rgba|transparent)/.test(css);
    assert.ok(paints, `style "${style}" emitted no usable background declaration`);
  }
});

test('the three launcher styles the spec names each render differently', () => {
  const bubble = getBubbleStyles(design({ style: 'gradient' }));
  const orb = getBubbleStyles(design({ style: 'blob' }));
  const bar = getBubbleStyles(design({ layout: 'search-bar' }));

  assert.match(bubble, /background: linear-gradient\(135deg, #6366f1, #8b5cf6\)/);
  assert.doesNotMatch(bubble, /sa-blob-float/);

  assert.match(orb, /animation: sa-blob-float/);
  assert.match(orb, /#sa-widget-blob-svg/);

  assert.match(bar, /#sa-widget-iframe\.search-bar-mode/);
});

test('every shape resolves to a clip-path, and an unknown one to the circle', () => {
  for (const shape of LAUNCHER_SHAPES) {
    assert.match(getBubbleStyles(design({ shape })), /clip-path: circle\(50%/);
  }
  assert.match(getBubbleStyles(design({ shape: 'hexagon' })), /clip-path: circle\(50%/);
});

test('a design saved with a retired shape renders as the circle', () => {
  for (const shape of ['squircle', 'flower', 'stamp']) {
    assert.match(getBubbleStyles(design({ shape })), /clip-path: circle\(50%/);
    assert.doesNotMatch(getBubbleStyles(design({ shape })), /clip-path: polygon/);
  }
});

test('the corner and offset reach the CSS, on the launcher and its panel', () => {
  const right = getBubbleStyles(design({ position: 'bottom-right', offset: 20 }));
  assert.match(right, /#sa-widget-bubble \{[^}]*bottom: 20px; right: 20px; left: auto;/);
  assert.match(right, /#sa-widget-iframe \{[^}]*bottom: 24px !important; right: 24px !important; left: auto !important;/);

  const left = getBubbleStyles(design({ position: 'bottom-left', offset: 48 }));
  assert.match(left, /#sa-widget-bubble \{[^}]*bottom: 48px; left: 48px; right: auto;/);
  assert.match(left, /left: 48px; right: auto;/);
});

test('the bubble panel never hangs off the edge of a phone', () => {
  const styles = getBubbleStyles(design({ position: 'bottom-right', offset: 20 }));
  assert.match(styles, /width: min\(400px, calc\(100vw - 48px\)\)/);

  const wide = getBubbleStyles(design({ position: 'bottom-right', offset: 48 }));
  assert.match(wide, /width: min\(400px, calc\(100vw - 104px\)\)/);
});

test('the pulsing rings follow the launcher into its corner', () => {
  const css = getBubbleStyles(design({ rings: true, position: 'bottom-left', offset: 30 }));
  const ringRule = css.slice(css.indexOf('#sa-widget-ring-1, #sa-widget-ring-2'));
  assert.match(ringRule, /bottom: 30px; left: 30px; right: auto;/);
});

test('rings are only emitted when the merchant asked for them', () => {
  assert.doesNotMatch(getBubbleStyles(design({ rings: false })), /sa-ring-pulse/);
  assert.match(getBubbleStyles(design({ rings: true })), /sa-ring-pulse/);
});

test('every named icon draws, and an unnamed one draws nothing', () => {
  for (const icon of LAUNCHER_ICONS) {
    assert.match(getIconSvg(icon, '#ffffff'), /^<svg /, `icon "${icon}" rendered nothing`);
  }
  assert.equal(getIconSvg('unicorn', '#ffffff'), '');
});

test('merchant free text cannot become markup in the panel', () => {
  const attack = '"><img src=x onerror=alert(1)>';
  const hostile = design({ greeting: attack, placeholder: attack, agentName: attack });

  for (const markup of [searchBarMarkup(hostile), bubbleInputMarkup(hostile)]) {
    assert.ok(!markup.includes('<img'), 'the payload opened a tag');
    assert.ok(markup.includes('&lt;img'), 'the payload should still be readable, escaped');
    assert.ok(!markup.includes(`"${attack}`), 'the payload closed its attribute');
  }
  assert.equal(esc('<a href="x">&'), '&lt;a href=&quot;x&quot;&gt;&amp;');
});

test('the reconnect loop backs off, then switches to a delivery interval', () => {
  assert.equal(reconnectDelayMs(0, false), 250, 'a clean close reconnects immediately');
  assert.equal(reconnectDelayMs(1, false), 1000);
  assert.equal(reconnectDelayMs(4, false), 8000);
  assert.equal(reconnectDelayMs(20, false), 30_000, 'the backoff is capped');
  assert.equal(reconnectDelayMs(20, true), 5000);
});

type Fake = {
    tag: string; tagName: string; className: string; children: Fake[]; attrs: Record<string, string>; text: string;
    ownerDocument: unknown; textContent: string; href: string; target: string; rel: string;
    lastElementChild: Fake | null;
    appendChild: (c: Fake) => Fake; querySelector: (sel: string) => Fake | null;
    querySelectorAll: (sel: string) => Fake[];
    getAttribute: (name: string) => string | null;
};
function fakeElement(tag: string, text = ''): Fake {
    const node: Fake = {
        tag, tagName: tag.toUpperCase(), children: [], attrs: {}, text, ownerDocument: null, href: '', target: '', rel: '',
        get className() { return node.attrs.class ?? ''; },
        set className(value: string) { node.attrs.class = value; },
        get lastElementChild() { return node.children.filter((c) => c.tag !== '#text').at(-1) ?? null; },
        querySelectorAll(sel: string) {
            const out: Fake[] = [];
            for (const c of node.children) { if (c.tag === sel) out.push(c); out.push(...c.querySelectorAll(sel)); }
            return out;
        },
        get textContent() {
            return node.tag === '#text' ? node.text : node.children.map((c) => c.textContent).join('');
        },
        set textContent(value: string) { node.children = value ? [fakeElement('#text', value)] : []; },
        appendChild(c: Fake) { node.children.push(c); return c; },
        querySelector(sel: string) {
            for (const c of node.children) {
                if (c.tag === sel) return c;
                const deep = c.querySelector(sel); if (deep) return deep;
            }
            return null;
        },
        getAttribute(name: string) {
            return name === 'href' ? node.href || null : name === 'rel' ? node.rel || null : node.attrs[name] ?? null;
        },
    };
    node.ownerDocument = {
        createElement: (t: string) => fakeElement(t),
        createTextNode: (value: string) => fakeElement('#text', value),
    };
    return node;
}

test('an answer renders its little markdown as nodes, never as HTML', () => {
    const el = fakeElement('div');
    setRichText(el as unknown as HTMLElement, 'Damage is **not** covered.\n- see `STONE-24`\n[claim](https://x.test/claim) <b>raw</b>');
    assert.equal(el.querySelector('strong')?.textContent, 'not');
    assert.equal(el.querySelector('code')?.textContent, 'STONE-24');
    const a = el.querySelector('a');
    assert.equal(a?.getAttribute('href'), 'https://x.test/claim');
    assert.equal(a?.getAttribute('rel'), 'noopener noreferrer');
    assert.equal(el.querySelector('b'), null, 'raw HTML in model output must stay text');
    assert.ok(el.textContent?.includes('<b>raw</b>'));
    assert.equal(el.querySelector('ul')?.querySelector('li')?.textContent, 'see STONE-24');
});

test('headings, numbered steps with nested bullets, and a table render as their elements', () => {
    const el = fakeElement('div');
    setRichText(el as unknown as HTMLElement, [
        '## Resetting the grinder',
        '1. Unplug it',
        '2. Hold the button',
        '   - for ten seconds',
        '3. Plug it back in',
        '',
        '| Model | Time |',
        '|---|---|',
        '| G1 | 10 s |',
    ].join('\n'));
    assert.equal(el.querySelector('h3')?.textContent, 'Resetting the grinder');
    const ol = el.querySelector('ol')!;
    assert.equal(ol.children.length, 3, 'three numbered steps');
    assert.equal(ol.children[1]!.querySelector('ul')?.querySelector('li')?.textContent, 'for ten seconds', 'the bullet nests under step 2');
    assert.equal(el.querySelector('th')?.textContent, 'Model');
    assert.equal(el.querySelectorAll('td').map((c) => c.textContent).join('|'), 'G1|10 s');
});

test('the Free tier names the product in the footer; a paid one does not', () => {
  assert.ok(noticeLine(design({ poweredBy: true })).includes('Powered by'));
  assert.ok(!noticeLine(design({ poweredBy: false })).includes('Powered by'));
  assert.ok(searchBarMarkup(design({ poweredBy: true })).includes('Powered by'));
});

test('the hand-off card asks for an email only when nobody is online to reply in the chat', () => {
  const waiting = personCardMarkup(undefined, 'pending');
  assert.ok(waiting.includes('Getting a person'), 'in flight it says so');
  assert.ok(!waiting.includes('<form'), 'nothing to fill in until the server has answered');

  const online = personCardMarkup('Someone will reply right here. Your reference is TKT-1234.', 'here');
  assert.ok(online.includes('A person will reply here') && online.includes('TKT-1234'));
  assert.ok(!online.includes('<form'), 'a person is online: they answer in this chat, so no email is asked for');

  const offline = personCardMarkup(undefined, 'email');
  assert.ok(offline.includes('A person will reply by email'));
  assert.ok(offline.includes('Leave your email and the team will reply to you there.'), 'says where the reply will go');
  assert.ok(offline.includes('<form') && offline.includes('type="email"'));

  const sent = personCardMarkup('Thanks — the team will reply to a@b.co.', 'sent');
  assert.ok(sent.includes('a@b.co') && !sent.includes('<form'), 'not asked twice');
});

test('the note after a thumbs-down is optional and offers a person', () => {
  const markup = noteMarkup();
  assert.ok(!markup.includes('required'), 'the note never blocks the rating');
  assert.ok(markup.includes('Talk to a person'));
});

test('a merchant sentence on the hand-off card cannot become markup', () => {
  const filed = personCardMarkup('<img src=x onerror=alert(1)>', 'email');
  assert.ok(!filed.includes('<img'), 'the payload opened a tag');
  assert.ok(filed.includes('&lt;img'));
});

test('a column of figures is marked numeric; prose beside it is not', () => {
  const el = fakeElement('div');
  setRichText(el as unknown as HTMLElement, '| Model | Price | Note |\n|---|---|---|\n| G1 | $10.00 | Good |\n| G2 | $1,299.00 | Better |');
  const cells = el.querySelectorAll('td');
  assert.deepEqual(cells.map((c) => c.className), ['', 'sa-num', '', '', 'sa-num', '']);
});

test('a follow-up chip that repeats the answer is not drawn', () => {
  const source = readFileSync(new URL('../src/chat/transcript.ts', import.meta.url), 'utf8');

  assert.ok(source.includes('const same = follow && answered'), 'the comparison is gone');
  assert.ok(source.includes('if (follow && !same)'), 'the chip is drawn without checking');
});

test('the person card reads the hand-off result before telling the visitor anything', () => {
  const source = ['transcript', 'cards', 'turn'].map((f) => readFileSync(new URL(`../src/chat/${f}.ts`, import.meta.url), 'utf8')).join('\n');
  assert.match(source, /requestPerson\(agentId, email, ''\)\.then\(\(result\) =>/);
  assert.match(source, /result \? `The team will reply to \$\{email\}\.` : COULD_NOT_REACH_A_PERSON/);
  assert.doesNotMatch(source, /We'll write to/, 'the unconditional promise is back');
});

test('nothing in the widget promises an email the product does not send', () => {
  const markup = readFileSync(new URL('../src/chat/markup.ts', import.meta.url), 'utf8');
  const richText = readFileSync(new URL('../src/chat/richText.ts', import.meta.url), 'utf8');
  const transcript = ['transcript', 'cards', 'turn'].map((f) => readFileSync(new URL(`../src/chat/${f}.ts`, import.meta.url), 'utf8')).join('\n');
  for (const [name, source] of [['markup', markup], ['richText', richText], ['transcript', transcript]] as const) {
    assert.doesNotMatch(source, /email (me|you) the answer/i, `${name} promises an emailed answer`);
  }
});
