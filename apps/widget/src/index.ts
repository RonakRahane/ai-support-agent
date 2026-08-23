import {
  CSP_HELP, DESIGN_FIELDS, createApi, mountWidget, resolveDesign,
  type DesignField, type DesignOverrides,
} from '@repo/widget-core';

interface AgentConfigInput {
  agentId?: string;
  apiBase?: string;
  overrides?: DesignOverrides;
  preview?: boolean;
  design?: Record<string, unknown>;
}

declare global {
  interface Window {
    AgentConfig?: AgentConfigInput;
    __saWidgetMounted?: boolean;
  }
}

// currentScript is null when a tag manager injects the script, so fall back to finding the snippet's tag.
const currentScriptEl = (typeof document !== 'undefined'
  ? (document.currentScript
    || document.querySelector('script[data-agent-id]')
    || document.querySelector('script[src*="widget.js"]'))
  : null) as HTMLScriptElement | null;

const LOG_PREFIX = '[support-widget]';

function abort(reason: string): void {
  console.error(`${LOG_PREFIX} not started — ${reason}`);
}

function servedFrom(): string | null {
  const src = currentScriptEl?.src;
  if (!src) return null;
  try {
    return new URL(src, window.location.href).origin;
  } catch {
    return null;
  }
}

interface SnippetInput {
  agentId: string;
  apiBase: string;
  overrides: DesignOverrides;
}

function overrideKey(field: DesignField): string {
  return `override${field.charAt(0).toUpperCase()}${field.slice(1)}`;
}

function readSnippet(): SnippetInput {
  const wc = window.AgentConfig || {};
  const ds = (currentScriptEl?.dataset || {}) as Record<string, string | undefined>;

  // No default agent id: a mis-pasted snippet must never answer as someone else's agent.
  const agentId = (wc.agentId || ds.agentId || '').trim();

  const apiBase = (wc.apiBase || ds.apiBase || servedFrom() || '').replace(/\/+$/, '');

  const overrides: DesignOverrides = {};
  const stale: string[] = [];

  for (const field of DESIGN_FIELDS) {
    const fromAttr = ds[overrideKey(field)];
    const fromObject = wc.overrides?.[field];
    if (fromObject !== undefined) overrides[field] = String(fromObject);
    else if (fromAttr !== undefined) overrides[field] = fromAttr;

    if (ds[field] !== undefined) stale.push(field);
  }

  if (stale.length) {
    console.warn(
      `${LOG_PREFIX} ignoring design attributes on the snippet (${stale.join(', ')}). ` +
      'The design now comes from Dashboard → Playground and syncs on its own. ' +
      'Copy the shorter snippet to silence this, or rename an attribute to ' +
      'data-override-* to keep pinning it on this page.',
    );
  }

  return { agentId, apiBase, overrides };
}

// Preview only skips the config fetch; the chat handshake still checks the origin allowlist.
function readPreview(): Record<string, unknown> | null {
  const wc = window.AgentConfig;
  if (!wc?.preview || !wc.design) return null;
  return wc.design;
}

type ConfigResult =
  | { ok: true; config: Record<string, unknown> }
  | { ok: false; reason: string };

const CONFIG_RETRY_MS = 1200;

async function fetchPublicConfig(apiBase: string, agentId: string): Promise<ConfigResult> {
  const url = `${apiBase}/api/v1/agents/public/${encodeURIComponent(agentId)}/config`;
  let lastReason = `${apiBase} did not respond`;

  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const res = await fetch(url, { credentials: 'omit' });
      if (res.ok) return { ok: true, config: await res.json() };

      if (res.status === 404) {
        return { ok: false, reason: `${apiBase} does not know agent "${agentId}"` };
      }
      if (res.status === 403) {
        return {
          ok: false,
          reason:
            `this page (${window.location.origin}) is not a registered domain for agent ` +
            `"${agentId}". Register it in the dashboard under Deploy → Registered domains, ` +
            `then reload.`,
        };
      }
      if (res.status < 500) {
        return { ok: false, reason: `${apiBase} refused the config request (HTTP ${res.status})` };
      }
      lastReason = `${apiBase} returned HTTP ${res.status}`;
    } catch {
      lastReason = `could not reach ${apiBase} (network error, or its CORS policy does not allow ${window.location.origin})`;
    }

    if (attempt === 0) {
      await new Promise((resolve) => setTimeout(resolve, CONFIG_RETRY_MS));
    }
  }

  return { ok: false, reason: lastReason };
}

async function init() {
  const snippet = readSnippet();

  if (!snippet.agentId) {
    return abort('the snippet has no data-agent-id. Copy it again from Dashboard → Deploy.');
  }
  if (!snippet.apiBase) {
    return abort('the snippet has no data-api-base and this script was not loaded from a URL, so there is no API to talk to.');
  }

  const preview = readPreview();
  let serverConfig: Record<string, unknown>;

  if (preview) {
    serverConfig = preview;
  } else {
    const preflight = await fetchPublicConfig(snippet.apiBase, snippet.agentId);
    if (!preflight.ok) return abort(preflight.reason);
    serverConfig = preflight.config;
  }

  try {
    unmount = mountWidget({
      doc: document,
      design: resolveDesign(serverConfig, snippet.overrides),
      agentId: snippet.agentId,
      api: createApi(snippet.apiBase),
    });
  } catch (err) {
    // A page policy (usually Trusted Types) can stop mounting part-way: clean up and explain why.
    document.querySelectorAll('[id^="sa-widget"]').forEach((el) => el.remove());
    abort(`${CSP_HELP} (${err instanceof Error ? err.message : err})`);
  }
}

let unmount: (() => void) | null = null;

export function destroy(): void {
  unmount?.();
  unmount = null;
}

function boot() {
  if (typeof document === 'undefined') return;
  if (window.__saWidgetMounted || document.getElementById('sa-widget-iframe')) return;
  window.__saWidgetMounted = true;
  const start = () => { void init().finally(() => { window.__saWidgetMounted = false; }); };
  if (!document.body) {
    window.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', boot);
} else {
  boot();
}
