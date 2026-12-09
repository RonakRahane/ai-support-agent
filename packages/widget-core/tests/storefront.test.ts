import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test, { afterEach } from 'node:test';

import { setHTML } from '../src/html.ts';
import { createApi } from '../src/transport/index.ts';
import { catchUp, openReplyChannel } from '../src/transport/live.ts';
import { createConversationCursor, createWithSession, getSessionId } from '../src/transport/session.ts';

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8');
const realFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = realFetch; });
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

test('concurrent requests share one session handshake', async () => {
  let handshakes = 0;
  globalThis.fetch = (async (url: string) => {
    if (String(url).endsWith('/session')) { handshakes += 1; await new Promise((r) => setTimeout(r, 20)); return json({ token: `t${handshakes}` }); }
    return json({});
  }) as typeof fetch;
  const withSession = createWithSession('http://api/session');
  const send = (bearer: string) => fetch('http://api/x', { headers: { Authorization: bearer } });
  await Promise.all([withSession('agent_x', send), withSession('agent_x', send), withSession('agent_x', send)]);
  assert.equal(handshakes, 1, 'the history read and the channel each minted a token');
});

test('two requests refused together re-mint once, and a failed handshake is tried again', async () => {
  let handshakes = 0;
  let failNext = false;
  const refused = new Set<string>();
  globalThis.fetch = (async (url: string, init?: RequestInit) => {
    if (String(url).endsWith('/session')) {
      handshakes += 1;
      if (failNext) { failNext = false; return json({}, 500); }
      return json({ token: `t${handshakes}` });
    }
    const bearer = (init?.headers as Record<string, string>).Authorization;
    return json({}, refused.has(bearer ?? '') ? 401 : 200);
  }) as typeof fetch;
  const send = (bearer: string) => fetch('http://api/x', { headers: { Authorization: bearer } });
  const withSession = createWithSession('http://api/session');
  await withSession('agent_x', send);
  refused.add('t1');
  await Promise.all([withSession('agent_x', send), withSession('agent_x', send)]);
  assert.equal(handshakes, 2, 'each refused request minted its own replacement');
  const fresh = createWithSession('http://api/session');
  failNext = true;
  await assert.rejects(fresh('agent_x', send));
  await fresh('agent_x', send);
  assert.equal(handshakes, 4);
});

test('the visitor id stays the same for the page even where storage throws', () => {
  // Node has no localStorage, which is the throwing case.
  assert.equal(getSessionId(), getSessionId());
});

test('catch-up says null when it failed, and [] only when there is nothing', async () => {
  const cursor = createConversationCursor();
  const deps = { liveBase: 'http://api/c', cursor, withSession: async (_a: string, send: (b: string) => Promise<Response>) => send('t') };
  assert.deepEqual(await catchUp(deps, 'agent_x'), [], 'no conversation yet');
  cursor.remember('c1');
  globalThis.fetch = (async () => json({}, 500)) as typeof fetch;
  assert.equal(await catchUp(deps, 'agent_x', { fromTheStart: true }), null);
  globalThis.fetch = (async () => { throw new TypeError('Failed to fetch'); }) as typeof fetch;
  assert.equal(await catchUp(deps, 'agent_x', { fromTheStart: true }), null);
  globalThis.fetch = (async () => json({ messages: [{ id: 'm1' }], cursor: null })) as typeof fetch;
  assert.deepEqual(await catchUp(deps, 'agent_x', { fromTheStart: true }), [{ id: 'm1' }]);
});

test('the reply channel stops once the widget is gone, instead of reconnecting', async () => {
  let opened = 0;
  globalThis.fetch = (async () => { opened += 1; return new Response('', { status: 200, headers: { 'content-type': 'text/event-stream' } }); }) as typeof fetch;
  const cursor = createConversationCursor();
  cursor.remember('c1');
  const deps = { liveBase: 'http://api/c', cursor, withSession: async (_a: string, send: (b: string) => Promise<Response>) => send('t') };
  let checks = 0;
  const stop = openReplyChannel(deps, 'agent_x', () => {}, () => (checks += 1) === 1);
  await new Promise((r) => setTimeout(r, 600));
  stop();
  assert.equal(opened, 1, 'the channel reconnected after the widget had been removed');
});

test('a message the server refuses for length is called too long, not a lost connection', async () => {
  globalThis.fetch = (async (url: string) => (String(url).endsWith('/session') ? json({ token: 't' }) : json({ error: { message: 'x' } }, 422))) as typeof fetch;
  const api = createApi('http://api');
  const errors: string[] = [];
  await api.sendAgentMessage('x', 'agent_x', { onChunk: () => {}, onDone: () => {}, onError: (e: Error) => errors.push(e.message) });
  assert.match(errors[0] ?? '', /too long — keep it under 2,000 characters/);
  const transcript = read('../src/chat/turn.ts');
  assert.match(transcript, /Too many messages\|Busier\|too long/, 'the reason must be shown, not the generic notice');
});

test('both composers stop at 2,000 characters, including text set from code', () => {
  const markup = read('../src/chat/markup.ts');
  assert.equal((markup.match(/maxlength="2000"/g) ?? []).length, 2);
  assert.match(read('../src/chat/dictation.ts'), /box\.value = join\(kept, heard\)\.slice\(0, 2000\);/, 'dictation');
});

function fakeElement(win: unknown) {
  const el = { ownerDocument: { defaultView: win }, written: undefined as unknown };
  Object.defineProperty(el, 'innerHTML', { set(v) { el.written = v; } });
  return el as unknown as Element & { written: unknown };
}

test('HTML goes through a Trusted Types policy where the browser has them', () => {
  let created = 0;
  const win = { trustedTypes: { createPolicy: (_name: string, rules: { createHTML(s: string): string }) => { created += 1; return { createHTML: (s: string) => ({ trusted: rules.createHTML(s) }) }; } } };
  const a = fakeElement(win); const b = fakeElement(win);
  setHTML(a, '<b>1</b>'); setHTML(b, '<b>2</b>');
  assert.deepEqual(a.written, { trusted: '<b>1</b>' });
  assert.equal(created, 1, 'one policy per window');
  const plain = fakeElement({});
  setHTML(plain, '<i>x</i>');
  assert.equal(plain.written, '<i>x</i>');
  const refused = fakeElement({ trustedTypes: { createPolicy: () => { throw new Error('not allowed'); } } });
  setHTML(refused, '<i>y</i>');
  assert.equal(refused.written, '<i>y</i>');
});

test('nothing in the widget writes innerHTML except through setHTML', () => {
  for (const path of ['../src/mount.ts', '../src/chat/panel.ts', '../src/chat/searchBar.ts', '../src/chat/bubblePanel.ts', '../src/chat/privacyNote.ts', '../src/chat/resizeGrip.ts', '../src/chat/transcript.ts', '../src/chat/turn.ts', '../src/chat/cards.ts']) {
    assert.doesNotMatch(read(path), /\.innerHTML\s*=/, path);
  }
});

test('a mount the page blocks is taken down and explained', () => {
  const loader = read('../../../apps/widget/src/index.ts');
  assert.match(loader, /document\.querySelectorAll\('\[id\^="sa-widget"\]'\)\.forEach\(\(el\) => el\.remove\(\)\);\s*abort\(`\$\{CSP_HELP\}/);
  const mount = read('../src/mount.ts');
  assert.match(mount, /console\.error\(`\[support-widget\] stopped — \$\{CSP_HELP\}/);
  assert.match(mount, /styleEl\.id = 'sa-widget-styles';/, 'the sheet must be removable with the rest');
});

test('the loader can start again: a swapped body or a failed start is not permanent', () => {
  const loader = read('../../../apps/widget/src/index.ts');
  assert.match(loader, /if \(window\.__saWidgetMounted \|\| document\.getElementById\('sa-widget-iframe'\)\) return;/);
  assert.match(loader, /void init\(\)\.finally\(\(\) => \{ window\.__saWidgetMounted = false; \}\);/);
  assert.match(loader, /export function destroy\(\): void \{\s*unmount\?\.\(\);/);
});

test('destroy removes the elements, the listeners and the channel; a hidden tab lets the channel go', () => {
  const mount = read('../src/mount.ts');
  assert.match(mount, /function destroy\(\) \{\s*panel\?\.suspend\(\);\s*doc\.removeEventListener\('keydown', onEscape\);\s*doc\.removeEventListener\('pointerdown', onOutside\);\s*doc\.removeEventListener\('visibilitychange', onVisibility\);/);
  assert.match(mount, /if \(doc\.hidden\) panel\?\.suspend\(\);\s*else panel\?\.resume\(\);/);
  assert.match(mount, /return destroy;\n\}/);
  const transcript = read('../src/chat/transcript.ts');
  assert.match(transcript, /api\.openReplyChannel\(agentId, renderInbound, \(\) => !!doc\.defaultView\)/);
});

test('history counts as restored only after it was read, and the channel opens alongside the read', () => {
  const t = read('../src/chat/transcript.ts');
  assert.match(t, /const messages = await api\.history\(agentId\);[\s\S]*?if \(!messages \|\| restored\) return;\s*restored = true;/);
  // Not awaited: the history's box keeps a reply that arrives first under it (history.test.ts).
  assert.match(t, /void restoreHistory\(liveTarget\);\s*else for \(const message of \(await api\.catchUp\(agentId\)\) \?\? \[\]\) renderInbound\(message\);\s*if \(!stopped\) closeChannel = api\.openReplyChannel/);
  assert.match(t, /if \(!liveTarget \|\| seen\.has\(message\.id\) \|\| !message\.from_human\) return;\s*seen\.add/);
});

test('what is final is announced once; a closed panel is out of reach', () => {
  const t = read('../src/chat/transcript.ts');
  assert.match(t, /live\.setAttribute\('aria-live', 'polite'\);/);
  assert.match(read('../src/chat/turn.ts'), /announce\(notice \|\| answer\);/);
  assert.match(t, /announce\(`A person replied: \$\{message\.content\}`\);/);
  assert.match(read('../src/styles/panel.ts'), /\.sa-sr \{/);
  const host = read('../src/styles/launcher.ts');
  assert.match(host, /visibility: hidden;\s*transition:[^;]*transform 0\.22s[^;]*visibility 0s 0\.22s;/);
  assert.match(host, /#sa-widget-iframe\.open \{[^}]*visibility: visible; transition-delay: 0s;/);
});

test('the greeting plays on every page load for GREETING_MS, whatever is stored, and steals no focus', () => {
  const mount = read('../src/mount.ts');
  assert.match(mount, /if \(triggerEl && design\.greeting\) \{/, 'no greeting set, nothing above the launcher');
  assert.doesNotMatch(mount.slice(mount.indexOf('let greetEl')), /hasConversation/, 'a stored conversation must not hide it on live sites only');
  assert.match(mount, /greet\.setAttribute\('aria-hidden', 'true'\);\s*greet\.textContent = design\.greeting;/, 'text, never markup');
  assert.match(mount, /if \(open\) \{\s*dropGreeting\(\);/, 'opening the panel takes it down at once');
  assert.match(mount, /doc\.removeEventListener\('visibilitychange', onVisibility\);\s*dropGreeting\(\);/, 'and so does destroy');
  const panel = read('../src/chat/searchBar.ts');
  assert.match(panel, /if \(intro && config\.greeting\) setGreeting\(true\);/, 'no greeting set, nothing above the bar');
  assert.match(panel, /let intro = true;/, 'the bar greets and offers the questions whatever is stored');
  assert.match(read('../src/chat/bubblePanel.ts'), /setHTML\(suggestions, bubbleSuggestionsMarkup\(config\)\);/, 'the bubble panel offers the questions with a stored conversation too');
  assert.match(panel, /const setState = \(next: BarState\) => \{\s*state = next;\s*greeting = false;/, 'any move of the bar puts the greeting away');
  assert.match(panel, /if \(greeting && !target\.closest\('\.sa-sb-pill'\)\) \{\s*settle\(\);\s*return;\s*\}/, 'a press beside the bar settles the greeting');
  assert.match(panel, /close: \(\) => \{ if \(state !== 'collapsed'\) collapse\(\); else settle\(\); \}/, 'a press on the page ends the intro');
  assert.match(panel, /setTimeout\(\(\) => \{\s*if \(!intro\) return;\s*intro = false;\s*setState\(suggestionsFor\(config\)\.length \? 'primed' : 'collapsed'\);\s*\}, GREETING_MS\);/);
  for (const step of ['const prime = () => {', 'const expand = (initialQuery?: string) => {', 'const collapse = () => {']) {
    assert.match(panel.slice(panel.indexOf(step)), /^[^\n]*\n\s*intro = false;/, `${step} must stop the timer from moving the bar`);
  }
  const intro = panel.slice(panel.indexOf('let greeting = false;'), panel.indexOf('const prime'));
  assert.doesNotMatch(intro, /focus\(/);
});

test('the greeting stage is one chip row above the bar', async () => {
  const { greetingHeight, primedHeight } = await import('../src/mount.ts');
  const { DESIGN_DEFAULTS } = await import('../src/config.ts');
  const oneQuestion = { ...DESIGN_DEFAULTS, suggestions: ['Only one'] };
  assert.equal(greetingHeight(DESIGN_DEFAULTS), primedHeight(oneQuestion), 'a chip row, and no terms line under the bar');
  assert.match(read('../src/mount.ts'), /const tall = state === 'primed' \|\| greeting;/);
});

test('the privacy note closes for good on this site, and storage that throws only brings it back', async () => {
  const { bindPrivacyNote } = await import('../src/chat/panel.ts');
  const make = (storage: { getItem(k: string): string | null; setItem(k: string, v: string): void }) => {
    let removed = false;
    let onClose: (() => void) | null = null;
    const close = { addEventListener: (_: string, fn: () => void) => { onClose = fn; } };
    const note = { remove: () => { removed = true; }, querySelector: () => close };
    const root = { ownerDocument: { defaultView: { localStorage: storage } }, querySelector: () => note };
    bindPrivacyNote(root as unknown as HTMLElement);
    return { removed: () => removed, close: () => onClose?.() };
  };
  const saved = new Map<string, string>();
  const store = { getItem: (k: string) => saved.get(k) ?? null, setItem: (k: string, v: string) => { saved.set(k, v); } };
  const first = make(store);
  assert.equal(first.removed(), false, 'shown until read');
  first.close();
  assert.equal(first.removed(), true);
  assert.equal(make(store).removed(), true, 'a later page does not show it again');
  const broken = { getItem: () => { throw new Error('denied'); }, setItem: () => { throw new Error('denied'); } };
  const shown = make(broken);
  assert.equal(shown.removed(), false);
  assert.doesNotThrow(() => shown.close());
  assert.equal(shown.removed(), true);
});

test('focus goes into the panel when it opens and back to the launcher when it closes', () => {
  const mount = read('../src/mount.ts');
  assert.match(mount, /querySelector<HTMLElement>\('\[aria-label="Ask a question"\]'\)\?\.focus\(\)/);
  assert.match(mount, /if \(focusWasInside\) triggerEl\?\.focus\(\);/);
  assert.match(mount, /if \(isSearchBar\) panel\?\.close\(\);\s*else if \(isOpen\) setOpen\(false\);/, 'Escape folds a primed bar too');
});

test("every rule the host sheet has for the frame is !important, and so are its inline sizes", async () => {
  const { getBubbleStyles } = await import('../src/styles/launcher.ts');
  const { DESIGN_DEFAULTS } = await import('../src/config.ts');
  const css = getBubbleStyles({ ...DESIGN_DEFAULTS, layout: 'search-bar' } as never).replace(/\/\*[\s\S]*?\*\//g, '');
  const frameRules = css.match(/#sa-widget-iframe[^{]*\{[^}]*\}/g) ?? [];
  assert.ok(frameRules.length >= 5);
  for (const rule of frameRules) {
    for (const decl of rule.replace(/^[^{]*\{|\}$/g, '').split(';').map((d) => d.trim()).filter(Boolean)) {
      assert.match(decl, /!important$/, `${decl}`);
    }
  }
  assert.doesNotMatch(read('../src/mount.ts'), /iframe\.style\.(width|height|maxWidth)\s*=/);
});

test('the open card offers a person, with the AI notice, and the dead shortcut hint is gone', () => {
  const markup = read('../src/chat/markup.ts');
  assert.match(markup, /<div class="sa-fin-messages"><\/div>[\s\S]*?<p class="sa-sb-foot">\$\{noticeLine\(config\)\}<\/p>\s*<\/div>/);
  assert.match(markup, /export function noticeLine[^{]*\{\s*return `\$\{footerNotice\(config\)\} <button type="button" class="sa-fin-person-link">Talk to a person<\/button>`;/);
  assert.doesNotMatch(markup, /sa-sb-kbd|⌘I/);
  const panel = read('../src/chat/searchBar.ts');
  assert.match(panel, /panel\.querySelectorAll\('\.sa-fin-person-link'\)\.forEach/);
  assert.match(panel, /expand\(\);\s*void transcript\.requestPerson\(\);/);
  assert.match(read('../src/chat/transcript.ts'), /if \(!api\.hasConversation\(\)\) \{\s*const first = 'Ask your question first/);
});

test('a turn the server sheds as busy is sent once more after the wait it asked for', async () => {
  const chats: number[] = [];
  const statuses: string[] = [];
  globalThis.fetch = (async (url: string) => {
    if (String(url).endsWith('/session')) return json({ token: 't' });
    chats.push(Date.now());
    if (chats.length === 1) return new Response('{}', { status: 503, headers: { 'Retry-After': '0.05' } });
    return json({ response: 'Ships in 3 days.', conversation_id: 'c1', action: 'answer', citations: [] });
  }) as typeof fetch;
  const api = createApi('http://api');
  let done = false;
  const errors: string[] = [];
  await api.sendAgentMessage('when?', 'agent_x', {
    onStatus: (s: string) => statuses.push(s),
    onChunk: () => {},
    onDone: () => { done = true; },
    onError: (e: Error) => errors.push(e.message),
  });
  assert.equal(chats.length, 2, 'asked exactly twice');
  const waited = (chats[1] ?? 0) - (chats[0] ?? 0);
  assert.ok(waited >= 40, `waited ${waited} ms of the 50 asked for`);
  assert.deepEqual(errors, []);
  assert.ok(done, 'the second answer reached the customer');
  assert.ok(statuses.some((s) => s.startsWith('Busier than usual')));
});

test('a second busy answer is told to the customer, not retried for ever', async () => {
  let chats = 0;
  globalThis.fetch = (async (url: string) => {
    if (String(url).endsWith('/session')) return json({ token: 't' });
    chats += 1;
    return new Response('{}', { status: 503, headers: { 'Retry-After': '0.01' } });
  }) as typeof fetch;
  const api = createApi('http://api');
  const errors: string[] = [];
  await api.sendAgentMessage('when?', 'agent_x', { onChunk: () => {}, onDone: () => {}, onError: (e: Error) => errors.push(e.message) });
  assert.equal(chats, 2);
  assert.equal(errors.length, 1);
  assert.match(errors[0] ?? '', /^Busier than usual/);
});

test('requestPerson surfaces the 429 rate-limit message to the visitor', async () => {
  globalThis.fetch = (async (url: string) => {
    if (String(url).endsWith('/session')) return json({ token: 't' });
    if (String(url).endsWith('/chat')) {
      return json({ response: 'Sure.', conversation_id: 'c1', action: 'answer', citations: [] });
    }
    if (String(url).endsWith('/handoff')) {
      return new Response(
        JSON.stringify({
          error: {
            code: 'rate_limited',
            message: "You've opened several support requests recently. Please wait a little while before opening another.",
          },
        }),
        { status: 429, headers: { 'Content-Type': 'application/json' } },
      );
    }
    return json({});
  }) as typeof fetch;

  const api = createApi('http://api');
  await api.sendAgentMessage('hi', 'agent_x', { onChunk: () => {}, onDone: () => {}, onError: () => {} });
  const res = await api.requestPerson('agent_x');
  assert.ok(res);
  assert.equal(res.ticket_id, null);
  assert.match(res.error ?? '', /opened several support requests recently/i);
});
