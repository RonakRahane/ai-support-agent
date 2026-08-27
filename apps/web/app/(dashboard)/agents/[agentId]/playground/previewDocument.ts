import type { WidgetDesign } from '@repo/widget-core/config';

export type PreviewScene = 'storefront' | 'blank';

export interface PreviewOptions {
    agentId: string;
    apiBase: string;
    scene: PreviewScene;
    agentName: string;
  // Must be deterministic: a changing value would reload the iframe and cut the widget off.
  cacheToken: number;
}

// Merchant text lands in a script body: escaping < stops a </script> in a value from closing the tag.
function inlineJson(value: unknown): string {
    return JSON.stringify(value).replace(/</g, '\\u003c');
}

const STOREFRONT_BODY = `
  <header>
    <span class="brand">Demo Storefront</span>
    <nav><a>Shop</a><a>Journal</a><a>Delivery</a><a>Contact</a></nav>
  </header>
  <main>
    <section class="hero">
      <p class="eyebrow">Sample page — not your site</p>
      <h1>Everyday things, made to last</h1>
      <p class="lede">This page exists so you can see the launcher against real
        content: headings, images and a footer it has to sit above without
        covering anything that matters.</p>
      <span class="cta">Shop the range</span>
    </section>
    <section class="grid">
      <article><div class="thumb t1"></div><h3>Stoneware mug</h3><p>£18</p></article>
      <article><div class="thumb t2"></div><h3>Linen apron</h3><p>£42</p></article>
      <article><div class="thumb t3"></div><h3>Oak board</h3><p>£65</p></article>
    </section>
    <section class="copy">
      <h2>Delivery &amp; returns</h2>
      <p>Orders leave the workshop within two working days. Returns are accepted
        for thirty days, unused and in the original packaging.</p>
      <p>Long-form content matters to the preview: the search-bar launcher is
        anchored to the bottom of the viewport, and a page that scrolls is the
        only way to see whether it stays out of the reader's way.</p>
    </section>
  </main>
  <footer>Demo Storefront — a sample page rendered by the playground.</footer>
`;

const STOREFRONT_CSS = `
  body { background: #faf9f7; color: #1c1917; }
  header { display: flex; align-items: center; justify-content: space-between;
    padding: 18px 28px; border-bottom: 1px solid #e7e5e4; background: #fff; }
  .brand { font-weight: 700; letter-spacing: -0.02em; }
  nav { display: flex; gap: 18px; font-size: 13px; color: #78716c; }
  main { max-width: 880px; margin: 0 auto; padding: 40px 28px 120px; }
  .eyebrow { font-size: 11px; text-transform: uppercase; letter-spacing: 0.12em; color: #a8a29e; }
  h1 { font-size: 34px; letter-spacing: -0.03em; margin: 10px 0 12px; }
  .lede { color: #57534e; max-width: 52ch; line-height: 1.6; }
  .cta { display: inline-block; margin-top: 18px; padding: 10px 18px; border-radius: 999px;
    background: #1c1917; color: #fafaf9; font-size: 13px; font-weight: 600; }
  .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin: 44px 0; }
  article { background: #fff; border: 1px solid #e7e5e4; border-radius: 14px; padding: 14px; }
  .thumb { height: 110px; border-radius: 10px; margin-bottom: 12px; }
  .t1 { background: linear-gradient(135deg, #e7e5e4, #d6d3d1); }
  .t2 { background: linear-gradient(135deg, #ddd6fe, #c7d2fe); }
  .t3 { background: linear-gradient(135deg, #fed7aa, #fecaca); }
  article h3 { font-size: 14px; margin-bottom: 4px; }
  article p { font-size: 13px; color: #78716c; }
  .copy h2 { font-size: 18px; margin-bottom: 10px; }
  .copy p { color: #57534e; line-height: 1.7; margin-bottom: 12px; max-width: 62ch; }
  footer { padding: 20px 28px 60px; font-size: 12px; color: #a8a29e; text-align: center; }
`;

const BLANK_CSS = 'body { background: #ffffff; }';
const BLANK_BODY = '';

export function previewDocument(design: WidgetDesign, options: PreviewOptions): string {
    const storefront = options.scene === 'storefront';

    return `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    min-height: 100vh; -webkit-font-smoothing: antialiased; }
  ${storefront ? STOREFRONT_CSS : BLANK_CSS}
</style></head>
<body>
${storefront ? STOREFRONT_BODY : BLANK_BODY}
<script>
  // Preview mode: the widget renders this design instead of fetching the
  // published one, because a draft by definition is not on the server yet.
  // It grants nothing — the chat handshake still exchanges the agent id for a
  // token against the API's own origin allowlist.
  window.AgentConfig = {
    agentId: ${inlineJson(options.agentId)},
    apiBase: ${inlineJson(options.apiBase)},
    preview: true,
    design: ${inlineJson({ ...design, name: options.agentName })}
  };
</script>
<script>
  // A mount watchdog. The loader reports a refusal to the console as
  // "[support-widget] not started — <reason>", and a merchant looking at a
  // blank preview has no console open. Three seconds after load, if there is
  // no widget frame, the reason is printed where they are looking.
  (function () {
    var reasons = [];
    var original = console.error;
    console.error = function () {
      var text = Array.prototype.join.call(arguments, ' ');
      if (text.indexOf('[support-widget]') === 0) reasons.push(text);
      return original.apply(console, arguments);
    };
    window.addEventListener('error', function (e) { reasons.push('script error: ' + (e.message || e)); });
    setTimeout(function () {
      if (document.getElementById('sa-widget-iframe')) return;
      var note = document.createElement('div');
      note.setAttribute('role', 'alert');
      note.style.cssText = 'position:fixed;left:16px;right:16px;bottom:16px;padding:12px 14px;border-radius:12px;background:#fff1f2;color:#9f1239;border:1px solid #fecdd3;font:13px/1.5 system-ui;z-index:2147483647';
      note.textContent = 'The widget did not mount. ' + (reasons[0] || 'No reason was reported — check that /widget.js is being served.');
      document.body.appendChild(note);
    }, 3000);
  })();
</script>
<!-- Cache-busted: the preview must never show a widget older than the build
     the dashboard is running. -->
<script src="/widget.js?v=${options.cacheToken}"></script>
</body></html>`;
}
