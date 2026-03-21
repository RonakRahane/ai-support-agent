// ─── Widget Styles ───────────────────────────────────────────
// All CSS as JS strings. Matches the React ChatWidget exactly.
// Dark theme (#1a1a2e), 4 tabs, Intercom-style layout.

export function getWidgetStyles(config: {
  color1: string;
  color2: string;
}): string {
  return `
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    body {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      background: transparent;
      overflow: hidden;
    }

    /* ─── Panel shell ─── */
    .sa-panel {
      width: 380px; height: 600px;
      display: flex; flex-direction: column;
      background: #1a1a2e; border-radius: 16px; overflow: hidden;
      color: #e5e5e5; font-size: 13px;
    }

    /* ─── Tabs (views) ─── */
    .sa-view { display: none; flex-direction: column; flex: 1; min-height: 0; }
    .sa-view.active { display: flex; }

    /* ─── HOME TAB ─── */
    .sa-home-header {
      display: flex; align-items: center; justify-content: space-between;
      padding: 20px 20px 0;
    }

    .sa-bot-icon-wrap {
      width: 32px; height: 32px; border-radius: 8px; background: #1c1c1c;
      display: flex; align-items: center; justify-content: center;
    }

    .sa-close-btn {
      background: none; border: none; color: #78716c; cursor: pointer;
      padding: 4px; transition: color 0.2s; font-size: 18px; line-height: 1;
    }
    .sa-close-btn:hover { color: #fff; }

    .sa-home-greeting { padding: 20px 20px 16px; }
    .sa-home-greeting .sub { color: #a8a29e; font-size: 15px; }
    .sa-home-greeting .main { color: #fff; font-size: 20px; font-weight: 700; margin-top: 2px; }

    .sa-home-scroll { flex: 1; overflow-y: auto; padding: 0 16px 16px; }
    .sa-home-scroll::-webkit-scrollbar { width: 4px; }
    .sa-home-scroll::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.1); border-radius: 99px; }

    /* Cards */
    .sa-card {
      width: 100%; display: flex; align-items: center; justify-content: space-between;
      padding: 14px 16px; border-radius: 12px; cursor: pointer; border: none;
      background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.06);
      color: inherit; font: inherit; text-align: left; transition: background 0.2s;
      margin-bottom: 12px;
    }
    .sa-card:hover { background: rgba(255,255,255,0.12); }
    .sa-card .title { font-size: 13px; font-weight: 600; color: #fff; }
    .sa-card .desc { font-size: 11px; color: #a8a29e; margin-top: 2px; }

    .sa-search-card {
      display: flex; align-items: center; gap: 12px;
      padding: 12px 16px; border-radius: 12px; cursor: pointer; border: none;
      background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.06);
      color: #78716c; font: inherit; font-size: 12px; width: 100%; text-align: left;
      margin-bottom: 12px; transition: background 0.2s;
    }
    .sa-search-card:hover { background: rgba(255,255,255,0.08); }

    .sa-section-label {
      font-size: 10px; font-weight: 700; color: #78716c; text-transform: uppercase;
      letter-spacing: 0.08em; padding: 0 4px; margin-bottom: 8px;
    }

    .sa-quick-link {
      width: 100%; display: flex; align-items: center; justify-content: space-between;
      padding: 10px 12px; border-radius: 8px; cursor: pointer;
      background: transparent; border: none; color: inherit; font: inherit;
      transition: background 0.2s; text-align: left;
    }
    .sa-quick-link:hover { background: rgba(255,255,255,0.05); }
    .sa-quick-link .label { font-size: 12px; color: #d6d3d1; font-weight: 500; }
    .sa-quick-link .count { font-size: 10px; color: #78716c; }

    .sa-news-card {
      width: 100%; border-radius: 12px; overflow: hidden; cursor: pointer; border: none;
      background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.06);
      text-align: left; color: inherit; font: inherit; padding: 12px 16px;
      margin-top: 8px; transition: background 0.2s;
    }
    .sa-news-card:hover { background: rgba(255,255,255,0.1); }
    .sa-news-card .tag {
      font-size: 9px; font-weight: 700; color: #34d399; text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    .sa-news-card .headline { font-size: 12px; color: #fff; font-weight: 600; margin-top: 4px; }
    .sa-news-card .body { font-size: 11px; color: #a8a29e; margin-top: 2px; line-height: 1.5; }

    /* ─── MESSAGES TAB ─── */
    .sa-msg-header {
      display: flex; align-items: center; justify-content: space-between;
      padding: 12px 16px; border-bottom: 1px solid rgba(255,255,255,0.08);
    }
    .sa-msg-header-left { display: flex; align-items: center; gap: 12px; }
    .sa-back-btn {
      background: none; border: none; color: #a8a29e; cursor: pointer;
      padding: 0; transition: color 0.2s; display: flex;
    }
    .sa-back-btn:hover { color: #fff; }
    .sa-msg-header .name { color: #fff; font-weight: 600; font-size: 14px; }

    .sa-messages {
      flex: 1; overflow-y: auto; padding: 20px 16px;
      display: flex; flex-direction: column; gap: 16px;
    }
    .sa-messages::-webkit-scrollbar { width: 4px; }
    .sa-messages::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.1); border-radius: 99px; }

    .sa-msg-bot {
      max-width: 85%; padding: 12px 16px; font-size: 13px; line-height: 1.6;
      background: rgba(255,255,255,0.08); color: #e5e5e5;
      border-radius: 16px 16px 16px 4px; white-space: pre-line;
      animation: sa-msgIn 0.25s ease;
    }
    .sa-msg-meta {
      font-size: 10px; color: #6b7280; margin-top: 6px; margin-left: 4px;
    }
    .sa-msg-user {
      max-width: 85%; padding: 12px 16px; font-size: 13px; line-height: 1.6;
      background: ${config.color1}; color: #fff;
      border-radius: 16px 16px 4px 16px; align-self: flex-end;
      animation: sa-msgIn 0.25s ease;
    }

    @keyframes sa-msgIn {
      from { opacity: 0; transform: translateY(6px); }
      to { opacity: 1; transform: translateY(0); }
    }

    .sa-typing {
      display: flex; gap: 4px; padding: 12px 16px;
      background: rgba(255,255,255,0.08); border-radius: 16px 16px 16px 4px;
      align-self: flex-start;
    }
    .sa-typing span {
      width: 6px; height: 6px; border-radius: 50%; background: #a1a1aa;
      animation: sa-bounce 1.2s infinite;
    }
    .sa-typing span:nth-child(2) { animation-delay: 0.15s; }
    .sa-typing span:nth-child(3) { animation-delay: 0.3s; }

    @keyframes sa-bounce {
      0%, 60%, 100% { transform: translateY(0); }
      30% { transform: translateY(-4px); }
    }

    /* Input area */
    .sa-input-wrap { padding: 8px 12px 12px; }
    .sa-input-box {
      padding: 10px 16px 8px; border-radius: 12px;
      background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.12);
    }
    .sa-input-box input {
      width: 100%; background: transparent; border: none; outline: none;
      font-size: 13px; color: #e5e5e5; font-family: inherit; margin-bottom: 8px;
    }
    .sa-input-box input::placeholder { color: #6b7280; }

    .sa-input-actions { display: flex; align-items: center; justify-content: space-between; }
    .sa-input-icons { display: flex; align-items: center; gap: 8px; }
    .sa-input-icons button {
      background: none; border: none; color: #6b7280; cursor: pointer;
      padding: 4px; display: flex; transition: color 0.2s;
    }
    .sa-input-icons button:hover { color: #a8a29e; }
    .sa-gif-btn {
      background: none; border: 1px solid rgba(255,255,255,0.1); color: #6b7280;
      font-size: 11px; font-weight: 700; padding: 2px 6px; border-radius: 4px;
      cursor: pointer; transition: color 0.2s;
    }
    .sa-gif-btn:hover { color: #a8a29e; }

    .sa-send-btn {
      width: 32px; height: 32px; border-radius: 50%; border: none; cursor: pointer;
      display: flex; align-items: center; justify-content: center; transition: all 0.2s;
    }
    .sa-send-btn.active { background: ${config.color1}; color: #fff; }
    .sa-send-btn.inactive { background: rgba(255,255,255,0.08); color: #6b7280; }
    .sa-send-btn:disabled { cursor: not-allowed; }

    /* ─── HELP TAB ─── */
    .sa-help-header {
      display: flex; align-items: center; justify-content: space-between;
      padding: 14px 20px; border-bottom: 1px solid rgba(255,255,255,0.08);
    }
    .sa-help-header .title { color: #fff; font-weight: 600; font-size: 14px; }

    .sa-help-scroll { flex: 1; overflow-y: auto; }
    .sa-help-scroll::-webkit-scrollbar { width: 4px; }
    .sa-help-scroll::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.1); border-radius: 99px; }

    .sa-help-search-wrap { padding: 12px 16px; }
    .sa-help-search {
      display: flex; align-items: center; gap: 10px;
      padding: 10px 14px; border-radius: 8px;
      background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.1);
    }
    .sa-help-search input {
      flex: 1; background: transparent; border: none; outline: none;
      font-size: 12px; color: #fff; font-family: inherit;
    }
    .sa-help-search input::placeholder { color: #78716c; }

    .sa-help-count { padding: 0 20px 8px; font-size: 13px; font-weight: 700; color: #fff; }

    .sa-help-item {
      display: flex; align-items: center; justify-content: space-between;
      padding: 16px 20px; border-bottom: 1px solid rgba(255,255,255,0.06);
      cursor: pointer; transition: background 0.2s; text-align: left;
    }
    .sa-help-item:hover { background: rgba(255,255,255,0.05); }
    .sa-help-item .title { font-size: 13px; color: #fff; font-weight: 600; }
    .sa-help-item .desc { font-size: 11px; color: #a8a29e; margin-top: 2px; line-height: 1.4; }
    .sa-help-item .articles { font-size: 10px; color: #78716c; margin-top: 4px; }
    .sa-help-item .chevron { color: #78716c; flex-shrink: 0; margin-left: 12px; }

    /* ─── NEWS TAB ─── */
    .sa-news-header {
      display: flex; align-items: center; justify-content: space-between;
      padding: 14px 20px; border-bottom: 1px solid rgba(255,255,255,0.08);
    }
    .sa-news-header .title { color: #fff; font-weight: 600; font-size: 14px; }

    .sa-news-scroll { flex: 1; overflow-y: auto; }
    .sa-news-scroll::-webkit-scrollbar { width: 4px; }
    .sa-news-scroll::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.1); border-radius: 99px; }

    .sa-news-item {
      padding: 16px 20px; border-bottom: 1px solid rgba(255,255,255,0.06);
      cursor: pointer; transition: background 0.2s;
    }
    .sa-news-item:hover { background: rgba(255,255,255,0.05); }
    .sa-news-item .tag-row { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
    .sa-news-item .tag {
      font-size: 9px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em;
      padding: 2px 8px; border-radius: 99px;
    }
    .sa-news-item .tag.feature { color: #34d399; background: rgba(52,211,153,0.1); }
    .sa-news-item .tag.update { color: #60a5fa; background: rgba(96,165,250,0.1); }
    .sa-news-item .tag.maint { color: #fbbf24; background: rgba(251,191,36,0.1); }
    .sa-news-item .date { font-size: 10px; color: #78716c; }
    .sa-news-item .headline { font-size: 13px; color: #fff; font-weight: 600; }
    .sa-news-item .body { font-size: 11px; color: #a8a29e; margin-top: 4px; line-height: 1.5; }

    /* ─── BOTTOM TAB BAR ─── */
    .sa-tab-bar {
      display: flex; height: 56px; background: #141425;
      border-top: 1px solid rgba(255,255,255,0.08); flex-shrink: 0;
    }
    .sa-tab {
      flex: 1; display: flex; flex-direction: column; align-items: center;
      justify-content: center; gap: 2px; background: none; border: none;
      cursor: pointer; transition: color 0.2s; font-family: inherit;
    }
    .sa-tab .icon-wrap {
      width: 28px; height: 28px; border-radius: 50%;
      display: flex; align-items: center; justify-content: center;
      transition: background 0.2s;
    }
    .sa-tab.active { color: #fff; }
    .sa-tab.active .icon-wrap { background: rgba(255,255,255,0.12); }
    .sa-tab.inactive { color: #6b7280; }
    .sa-tab.inactive .icon-wrap { background: transparent; }
    .sa-tab .label { font-size: 10px; font-weight: 500; }
    .sa-tab.active .label { font-weight: 600; }
  `;
}

// ─── Clip paths for bubble shapes ─────────────────────────────
export const CLIP_PATHS: Record<string, string> = {
  circle: 'circle(50% at 50% 50%)',
  squircle: 'polygon(50% 0%, 93% 7%, 100% 50%, 93% 93%, 50% 100%, 7% 93%, 0% 50%, 7% 7%)',
  flower: 'polygon(50% 0%, 65% 15%, 85% 5%, 85% 25%, 100% 40%, 90% 55%, 100% 75%, 80% 80%, 70% 100%, 55% 85%, 35% 100%, 25% 80%, 5% 80%, 15% 60%, 0% 40%, 15% 30%, 5% 10%, 25% 15%)',
  stamp: 'polygon(10% 0%, 20% 5%, 30% 0%, 40% 5%, 50% 0%, 60% 5%, 70% 0%, 80% 5%, 90% 0%, 95% 10%, 100% 20%, 95% 30%, 100% 40%, 95% 50%, 100% 60%, 95% 70%, 100% 80%, 95% 90%, 90% 100%, 80% 95%, 70% 100%, 60% 95%, 50% 100%, 40% 95%, 30% 100%, 20% 95%, 10% 100%, 5% 90%, 0% 80%, 5% 70%, 0% 60%, 5% 50%, 0% 40%, 5% 30%, 0% 20%, 5% 10%)',
};

// ─── Bubble button styles (injected into host page) ───────────
export function getBubbleStyles(config: {
  size: number;
  shape: string;
  style: string;
  color1: string;
  color2: string;
  shadow: boolean;
  rings: boolean;
}): string {
  const bg =
    config.style === 'solid' ? `background: ${config.color1};` :
    config.style === 'glass' ? `background: ${config.color1}44; backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); border: 1px solid ${config.color1}55;` :
    `background: linear-gradient(135deg, ${config.color1}, ${config.color2 || config.color1});`;

  const clip = CLIP_PATHS[config.shape] || CLIP_PATHS.circle;

  return `
    #sa-widget-bubble {
      position: fixed; bottom: 20px; right: 20px;
      width: ${config.size}px; height: ${config.size}px;
      z-index: 2147483647; cursor: pointer;
      transition: transform 0.2s ease;
      -webkit-tap-highlight-color: transparent;
      ${config.shadow ? 'filter: drop-shadow(0 6px 20px rgba(0,0,0,0.18));' : ''}
    }
    #sa-widget-bubble:hover { transform: scale(1.08); }
    #sa-widget-bubble:active { transform: scale(0.94); }

    #sa-widget-bubble-inner {
      width: 100%; height: 100%; clip-path: ${clip}; ${bg}
      display: flex; align-items: center; justify-content: center;
      position: relative; overflow: hidden;
    }

    ${config.style === 'noise' ? `
    #sa-widget-bubble-inner::after {
      content: ''; position: absolute; inset: 0;
      background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
      opacity: 0.12; mix-blend-mode: overlay; pointer-events: none;
    }` : ''}

    #sa-widget-bubble-icon {
      position: relative; z-index: 1;
      display: flex; align-items: center; justify-content: center;
    }
    #sa-widget-bubble-icon svg {
      width: ${Math.round(config.size * 0.42)}px;
      height: ${Math.round(config.size * 0.42)}px;
    }

    ${config.rings ? `
    @keyframes sa-ring-pulse {
      0% { transform: scale(1); opacity: 0.4; }
      100% { transform: scale(1.8); opacity: 0; }
    }
    #sa-widget-ring-1, #sa-widget-ring-2 {
      position: fixed; bottom: 20px; right: 20px;
      width: ${config.size}px; height: ${config.size}px;
      z-index: 2147483646; clip-path: ${clip};
      background: ${config.color1}22; pointer-events: none;
    }
    #sa-widget-ring-1 { animation: sa-ring-pulse 2s cubic-bezier(0,0,0.2,1) infinite; }
    #sa-widget-ring-2 { animation: sa-ring-pulse 2.5s cubic-bezier(0,0,0.2,1) infinite; animation-delay: 0.3s; }
    ` : ''}

    #sa-widget-iframe {
      position: fixed; bottom: 24px; right: 24px;
      width: 380px; height: 600px; max-height: calc(100vh - 100px);
      border: none; z-index: 2147483647; border-radius: 16px;
      box-shadow: 0 8px 40px rgba(0,0,0,0.2), 0 0 0 1px rgba(0,0,0,0.08);
      opacity: 0; transform: translateY(20px) scale(0.95);
      pointer-events: none;
      transition: opacity 0.3s ease, transform 0.35s cubic-bezier(0.16, 1, 0.3, 1);
    }
    #sa-widget-iframe.open {
      opacity: 1; transform: translateY(0) scale(1); pointer-events: auto;
    }
  `;
}
