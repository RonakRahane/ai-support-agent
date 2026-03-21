// ─── AI Support Widget Entry Point ────────────────────────────
// Self-contained. Creates bubble + iframe. Zero external deps.
// Under 15KB minified + gzipped target.
//
// Usage on any website:
//   <script>
//     window.AgentConfig = { agentId: "abc123", ... };
//   </script>
//   <script src="https://yourdomain.com/widget.js" async></script>

import { getWidgetStyles, getBubbleStyles, CLIP_PATHS } from './styles';
import { createApi } from './api';
import { createChatPanel } from './chat';

// ─── Types ───────────────────────────────────────────────────
interface AgentConfig {
  agentId: string;
  apiBase?: string;
  shape?: string;
  style?: string;
  color1?: string;
  color2?: string;
  icon?: string;
  iconColor?: string;
  size?: number;
  shadow?: boolean;
  rings?: boolean;
  greeting?: string;
}

declare global {
  interface Window {
    AgentConfig?: AgentConfig;
  }
}

// ─── Read config ─────────────────────────────────────────────
function getConfig(): AgentConfig {
  // Priority 1: window.AgentConfig
  const wc = (window.AgentConfig || {}) as Partial<AgentConfig>;

  // Priority 2: data attributes on the script tag
  const script = document.querySelector('script[src*="widget"]') as HTMLScriptElement | null;
  const ds = (script?.dataset || {}) as Record<string, string | undefined>;

  return {
    agentId: wc.agentId || ds.agentId || 'default',
    apiBase: wc.apiBase || ds.apiBase || window.location.origin,
    shape: wc.shape || ds.shape || 'circle',
    style: wc.style || ds.style || 'gradient',
    color1: wc.color1 || ds.color1 || '#6366f1',
    color2: wc.color2 || ds.color2 || '#8b5cf6',
    icon: wc.icon || ds.icon || 'chat',
    iconColor: wc.iconColor || ds.iconColor || '#ffffff',
    size: wc.size || Number(ds.size) || 64,
    shadow: wc.shadow ?? (ds.shadow !== 'false'),
    rings: wc.rings ?? (ds.rings === 'true'),
    greeting: wc.greeting || ds.greeting || 'Hi there 👋 How can I help you today?',
  };
}

// ─── Icon SVGs ───────────────────────────────────────────────
function getIconSvg(icon: string, color: string): string {
  const attrs = `fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"`;

  switch (icon) {
    case 'chat':
      return `<svg viewBox="0 0 24 24" ${attrs}><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`;
    case 'smiley':
      return `<svg viewBox="0 0 24 24" ${attrs}><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>`;
    case 'arrow-up':
      return `<svg viewBox="0 0 24 24" ${attrs}><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;
    case 'grid':
      return `<svg viewBox="0 0 24 24" ${attrs}><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>`;
    case 'lines':
      return `<svg viewBox="0 0 24 24" fill="${color}"><rect x="5" y="4" width="14" height="1.5" rx="0.5"/><rect x="5" y="8" width="14" height="1.5" rx="0.5"/><rect x="5" y="12" width="14" height="1.5" rx="0.5"/><rect x="5" y="16" width="14" height="1.5" rx="0.5"/><rect x="5" y="20" width="14" height="1.5" rx="0.5"/></svg>`;
    default:
      return '';
  }
}

// ─── Initialize ──────────────────────────────────────────────
function init() {
  const config = getConfig();
  const api = createApi(config.apiBase!);

  let isOpen = false;
  let iframe: HTMLIFrameElement | null = null;
  let chatInitialized = false;

  // ─── Inject bubble styles into host page ───
  const styleEl = document.createElement('style');
  styleEl.textContent = getBubbleStyles({
    size: config.size!,
    shape: config.shape!,
    style: config.style!,
    color1: config.color1!,
    color2: config.color2!,
    shadow: config.shadow!,
    rings: config.rings!,
  });
  document.head.appendChild(styleEl);

  // ─── Create rings (if enabled) ───
  if (config.rings) {
    const ring1 = document.createElement('div');
    ring1.id = 'sa-widget-ring-1';
    document.body.appendChild(ring1);

    const ring2 = document.createElement('div');
    ring2.id = 'sa-widget-ring-2';
    document.body.appendChild(ring2);
  }

  // ─── Create bubble button ───
  const bubble = document.createElement('div');
  bubble.id = 'sa-widget-bubble';
  bubble.innerHTML = `
    <div id="sa-widget-bubble-inner">
      <div id="sa-widget-bubble-icon">
        ${getIconSvg(config.icon!, config.iconColor!)}
      </div>
    </div>
  `;
  document.body.appendChild(bubble);

  // ─── Create iframe (lazy, but early in DOM) ───
  iframe = document.createElement('iframe');
  iframe.id = 'sa-widget-iframe';
  iframe.title = 'Support Chat';
  iframe.setAttribute('loading', 'lazy');
  document.body.appendChild(iframe);

  // ─── Initialize chat inside iframe ───
  function initChat() {
    if (chatInitialized || !iframe?.contentDocument) return;

    const iframeDoc = iframe.contentDocument;

    // Inject styles
    const iframeStyle = iframeDoc.createElement('style');
    iframeStyle.textContent = getWidgetStyles({
      color1: config.color1!,
      color2: config.color2!,
    });
    iframeDoc.head.appendChild(iframeStyle);

    // Create chat panel
    const chatPanel = createChatPanel(
      iframeDoc,
      api,
      {
        color1: config.color1!,
        color2: config.color2!,
        greeting: config.greeting!,
        agentId: config.agentId,
      },
      () => toggleChat(),
    );

    iframeDoc.body.appendChild(chatPanel);

    // Open the panel inside the iframe immediately
    requestAnimationFrame(() => {
      chatPanel.classList.add('open');
    });

    chatInitialized = true;
  }

  // ─── Toggle chat ───
  function toggleChat() {
    isOpen = !isOpen;

    if (isOpen) {
      bubble.style.display = 'none';
      if (config.rings) {
        const r1 = document.getElementById('sa-widget-ring-1');
        const r2 = document.getElementById('sa-widget-ring-2');
        if (r1) r1.style.display = 'none';
        if (r2) r2.style.display = 'none';
      }
      iframe!.classList.add('open');
      if (!chatInitialized) {
        // Wait for iframe to be ready
        iframe!.addEventListener('load', initChat, { once: true });
        // Also try immediately (blank iframe might already be ready)
        setTimeout(initChat, 50);
      }
    } else {
      iframe!.classList.remove('open');
      setTimeout(() => {
        bubble.style.display = '';
        if (config.rings) {
          const r1 = document.getElementById('sa-widget-ring-1');
          const r2 = document.getElementById('sa-widget-ring-2');
          if (r1) r1.style.display = '';
          if (r2) r2.style.display = '';
        }
      }, 350); // Wait for close animation
    }
  }

  bubble.addEventListener('click', toggleChat);

  // ─── Close on Escape ───
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && isOpen) toggleChat();
  });
}

// ─── Boot ────────────────────────────────────────────────────
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
