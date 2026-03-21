(function(){"use strict";function V(e){return`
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
      background: ${e.color1}; color: #fff;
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
    .sa-send-btn.active { background: ${e.color1}; color: #fff; }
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
  `}const H={circle:"circle(50% at 50% 50%)",squircle:"polygon(50% 0%, 93% 7%, 100% 50%, 93% 93%, 50% 100%, 7% 93%, 0% 50%, 7% 7%)",flower:"polygon(50% 0%, 65% 15%, 85% 5%, 85% 25%, 100% 40%, 90% 55%, 100% 75%, 80% 80%, 70% 100%, 55% 85%, 35% 100%, 25% 80%, 5% 80%, 15% 60%, 0% 40%, 15% 30%, 5% 10%, 25% 15%)",stamp:"polygon(10% 0%, 20% 5%, 30% 0%, 40% 5%, 50% 0%, 60% 5%, 70% 0%, 80% 5%, 90% 0%, 95% 10%, 100% 20%, 95% 30%, 100% 40%, 95% 50%, 100% 60%, 95% 70%, 100% 80%, 95% 90%, 90% 100%, 80% 95%, 70% 100%, 60% 95%, 50% 100%, 40% 95%, 30% 100%, 20% 95%, 10% 100%, 5% 90%, 0% 80%, 5% 70%, 0% 60%, 5% 50%, 0% 40%, 5% 30%, 0% 20%, 5% 10%)"};function F(e){const m=e.style==="solid"?`background: ${e.color1};`:e.style==="glass"?`background: ${e.color1}44; backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); border: 1px solid ${e.color1}55;`:`background: linear-gradient(135deg, ${e.color1}, ${e.color2||e.color1});`,a=H[e.shape]||H.circle;return`
    #sa-widget-bubble {
      position: fixed; bottom: 20px; right: 20px;
      width: ${e.size}px; height: ${e.size}px;
      z-index: 2147483647; cursor: pointer;
      transition: transform 0.2s ease;
      -webkit-tap-highlight-color: transparent;
      ${e.shadow?"filter: drop-shadow(0 6px 20px rgba(0,0,0,0.18));":""}
    }
    #sa-widget-bubble:hover { transform: scale(1.08); }
    #sa-widget-bubble:active { transform: scale(0.94); }

    #sa-widget-bubble-inner {
      width: 100%; height: 100%; clip-path: ${a}; ${m}
      display: flex; align-items: center; justify-content: center;
      position: relative; overflow: hidden;
    }

    ${e.style==="noise"?`
    #sa-widget-bubble-inner::after {
      content: ''; position: absolute; inset: 0;
      background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
      opacity: 0.12; mix-blend-mode: overlay; pointer-events: none;
    }`:""}

    #sa-widget-bubble-icon {
      position: relative; z-index: 1;
      display: flex; align-items: center; justify-content: center;
    }
    #sa-widget-bubble-icon svg {
      width: ${Math.round(e.size*.42)}px;
      height: ${Math.round(e.size*.42)}px;
    }

    ${e.rings?`
    @keyframes sa-ring-pulse {
      0% { transform: scale(1); opacity: 0.4; }
      100% { transform: scale(1.8); opacity: 0; }
    }
    #sa-widget-ring-1, #sa-widget-ring-2 {
      position: fixed; bottom: 20px; right: 20px;
      width: ${e.size}px; height: ${e.size}px;
      z-index: 2147483646; clip-path: ${a};
      background: ${e.color1}22; pointer-events: none;
    }
    #sa-widget-ring-1 { animation: sa-ring-pulse 2s cubic-bezier(0,0,0.2,1) infinite; }
    #sa-widget-ring-2 { animation: sa-ring-pulse 2.5s cubic-bezier(0,0,0.2,1) infinite; animation-delay: 0.3s; }
    `:""}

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
  `}const j="sa_widget_session_id";function _(){let e=localStorage.getItem(j);return e||(e=crypto.randomUUID?.()||`${Date.now()}-${Math.random().toString(36).slice(2)}`,localStorage.setItem(j,e)),e}function W(e){const m=_();return{sessionId:m,async sendMessage(a,l,p,b,h){try{const u=await fetch(`${e}/api/v1/chat/stream`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({message:a,session_id:m,agent_id:l})});if(!u.ok)throw new Error(`API error: ${u.status}`);if(!u.body){const v=await u.json();p(v.response||v.message||""),b();return}const k=u.body.getReader(),o=new TextDecoder;let c="";for(;;){const{done:v,value:E}=await k.read();if(v)break;c+=o.decode(E,{stream:!0});const M=c.split(`
`);c=M.pop()||"";for(const T of M)if(T.startsWith("data: ")){const $=T.slice(6).trim();if($==="[DONE]"){b();return}try{const C=JSON.parse($);C.content&&p(C.content),C.text&&p(C.text),C.token&&p(C.token)}catch{$&&p($)}}}b()}catch(u){h(u instanceof Error?u:new Error(String(u)))}},async sendMessageSimple(a,l){const p=await fetch(`${e}/api/v1/chat`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({message:a,session_id:m,agent_id:l})});if(!p.ok)throw new Error(`API error: ${p.status}`);const b=await p.json();return b.response||b.message||""}}}const r={botIcon:'<svg width="24" height="24" viewBox="0 0 48 48" fill="none"><defs><linearGradient id="holo" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#c4b5fd"/><stop offset="35%" stop-color="#a7f3d0"/><stop offset="65%" stop-color="#e0e7ff"/><stop offset="100%" stop-color="#bbf7d0"/></linearGradient></defs><path d="M14 8h20a4 4 0 0 1 4 4v20l-10 7a4 4 0 0 1-4.5 0L14 32V12a4 4 0 0 1 4-4z" fill="url(#holo)"/><rect x="19" y="22" width="10" height="2.5" rx="1.25" fill="#1a1a2e"/><path d="M38 8l1 3 3 1-3 1-1 3-1-3-3-1 3-1 1-3z" fill="white" opacity="0.9"/></svg>',close:'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',chevron:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><polyline points="9 18 15 12 9 6"/></svg>',search:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',back:'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/></svg>',send:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>',paperclip:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>',smile:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>',mic:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/></svg>',home:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>',messages:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',help:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',news:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M22 17H2a3 3 0 0 0 3-3V9a7 7 0 0 1 14 0v5a3 3 0 0 0 3 3zm-8.27 4a2 2 0 0 1-3.46 0"/></svg>'},q=[{title:"Getting Started",desc:"Everything you need to know to get started.",articles:24},{title:"API Reference",desc:"Technical documentation for developers.",articles:31},{title:"Billing & Plans",desc:"Subscriptions, invoices, and payment methods.",articles:18},{title:"Troubleshooting",desc:"Common issues and how to resolve them.",articles:42},{title:"Account & Security",desc:"Password resets, 2FA, and permissions.",articles:15}],I=[{title:"v2.4 Release — Confidence Scoring",desc:"The agent now shows confidence scores with every response, so you always know how sure it is.",date:"Feb 24, 2026",tag:"Product Update",tagClass:"update"},{title:"New: Knowledge Gap Detection",desc:"Automatically surfaces topics your agent can't answer yet. Check the dashboard weekly.",date:"Feb 20, 2026",tag:"New Feature",tagClass:"feature"},{title:"Policy Engine is Live",desc:"Configure refund limits, legal blocks, and brand tone enforcement from Settings.",date:"Feb 15, 2026",tag:"New Feature",tagClass:"feature"},{title:"Maintenance Window — Feb 12",desc:"Scheduled maintenance from 2:00 AM to 4:00 AM UTC. Expect brief downtime.",date:"Feb 10, 2026",tag:"Maintenance",tagClass:"maint"}],D=[{label:"Getting Started Guide",count:"24 articles"},{label:"API Reference",count:"31 articles"},{label:"Billing & Plans",count:"18 articles"}];function G(e,m,a,l){const p=a.agentName||"AI Support";let b=!1;const h=e.createElement("div");h.className="sa-panel";const u=M(),k=T(),o=$(),c=C(),v=R();return h.appendChild(u),h.appendChild(k),h.appendChild(o),h.appendChild(c),h.appendChild(v),E("home"),h;function E(n){[u,k,o,c].forEach(t=>t.classList.remove("active")),{home:u,messages:k,help:o,news:c}[n].classList.add("active"),v.querySelectorAll(".sa-tab").forEach(t=>{const s=t.dataset.tab;t.className=`sa-tab ${s===n?"active":"inactive"}`;const w=s===n?"2.2":"1.6";t.querySelectorAll("svg").forEach(y=>y.setAttribute("stroke-width",w))})}function M(){const n=e.createElement("div");return n.className="sa-view",n.innerHTML=`
      <div class="sa-home-header">
        <div class="sa-bot-icon-wrap">${r.botIcon}</div>
        <button class="sa-close-btn">${r.close}</button>
      </div>
      <div class="sa-home-greeting">
        <p class="sub">Hello there.</p>
        <p class="main">How can we help?</p>
      </div>
      <div class="sa-home-scroll">
        <button class="sa-card" data-action="ask">
          <div>
            <div class="title">Ask a question</div>
            <div class="desc">AI Agent and team can help</div>
          </div>
          <span style="display:flex;align-items:center;gap:8px">
            <span style="width:20px;height:20px;display:flex;align-items:center;justify-content:center">${r.botIcon.replace(/width="24"/g,'width="20"').replace(/height="24"/g,'height="20"')}</span>
            ${r.chevron}
          </span>
        </button>
        <button class="sa-search-card" data-action="search">
          ${r.search}
          <span>Search for help</span>
        </button>
        <div class="sa-section-label">Quick links</div>
        ${D.map(i=>`
          <button class="sa-quick-link" data-action="help">
            <span class="label">${i.label}</span>
            <span class="count">${i.count}</span>
          </button>
        `).join("")}
        ${I[0]?`
          <button class="sa-news-card" data-action="news">
            <div class="tag">${I[0].tag}</div>
            <div class="headline">${I[0].title}</div>
            <div class="body">${I[0].desc}</div>
          </button>
        `:""}
      </div>
    `,n.querySelector('[data-action="ask"]')?.addEventListener("click",()=>E("messages")),n.querySelector('[data-action="search"]')?.addEventListener("click",()=>E("help")),n.querySelectorAll('[data-action="help"]').forEach(i=>i.addEventListener("click",()=>E("help"))),n.querySelector('[data-action="news"]')?.addEventListener("click",()=>E("news")),n.querySelector(".sa-close-btn")?.addEventListener("click",l),n}function T(){const n=e.createElement("div");n.className="sa-view";const i=e.createElement("div");i.className="sa-msg-header",i.innerHTML=`
      <div class="sa-msg-header-left">
        <button class="sa-back-btn">${r.back}</button>
        <div class="sa-bot-icon-wrap">${r.botIcon}</div>
        <span class="name">${p}</span>
      </div>
      <button class="sa-close-btn">${r.close}</button>
    `,i.querySelector(".sa-back-btn")?.addEventListener("click",()=>E("home")),i.querySelector(".sa-close-btn")?.addEventListener("click",l);const t=e.createElement("div");if(t.className="sa-messages",a.greeting){const d=e.createElement("div"),f=e.createElement("div");f.className="sa-msg-bot",f.textContent=a.greeting,d.appendChild(f);const g=e.createElement("div");g.className="sa-msg-meta",g.textContent=`${p} • AI Agent • Just now`,d.appendChild(g),t.appendChild(d)}const s=e.createElement("div");s.className="sa-input-wrap",s.innerHTML=`
      <div class="sa-input-box">
        <input type="text" placeholder="Ask a question..." />
        <div class="sa-input-actions">
          <div class="sa-input-icons">
            <button>${r.paperclip}</button>
            <button>${r.smile}</button>
            <button class="sa-gif-btn">GIF</button>
            <button>${r.mic}</button>
          </div>
          <button class="sa-send-btn inactive" disabled>${r.send}</button>
        </div>
      </div>
    `;const w=s.querySelector("input"),y=s.querySelector(".sa-send-btn");w.addEventListener("input",()=>{const d=w.value.trim().length>0;y.className=`sa-send-btn ${d?"active":"inactive"}`,y.disabled=!d}),w.addEventListener("keydown",d=>{d.key==="Enter"&&!d.shiftKey&&(d.preventDefault(),L())}),y.addEventListener("click",L);async function L(){const d=w.value.trim();if(!d||b)return;w.value="",y.className="sa-send-btn inactive",y.disabled=!0;const f=e.createElement("div");f.style.display="flex",f.style.justifyContent="flex-end";const g=e.createElement("div");g.className="sa-msg-user",g.textContent=d,f.appendChild(g),t.appendChild(f),t.scrollTop=t.scrollHeight,b=!0;const x=e.createElement("div");x.className="sa-typing",x.innerHTML="<span></span><span></span><span></span>",t.appendChild(x),t.scrollTop=t.scrollHeight;let z="";try{await m.sendMessage(d,a.agentId,O=>{if(x.parentNode&&x.remove(),z){z+=O;const N=t.querySelector('.sa-msg-bot[data-streaming="true"]:last-of-type');N&&(N.textContent=z)}else{z=O;const N=e.createElement("div"),B=e.createElement("div");B.className="sa-msg-bot",B.setAttribute("data-streaming","true"),B.textContent=z,N.appendChild(B);const A=e.createElement("div");A.className="sa-msg-meta",A.textContent=`${p} • AI Agent • Just now`,N.appendChild(A),t.appendChild(N)}t.scrollTop=t.scrollHeight},()=>{x.parentNode&&x.remove(),z||S("I'm sorry, I couldn't generate a response. Please try again."),b=!1},()=>{x.parentNode&&x.remove(),S("Sorry, something went wrong. Please try again later."),b=!1})}catch{x.parentNode&&x.remove(),S("Sorry, something went wrong. Please try again later."),b=!1}}function S(d){const f=e.createElement("div"),g=e.createElement("div");g.className="sa-msg-bot",g.textContent=d,f.appendChild(g);const x=e.createElement("div");x.className="sa-msg-meta",x.textContent=`${p} • AI Agent • Just now`,f.appendChild(x),t.appendChild(f),t.scrollTop=t.scrollHeight}return n.appendChild(i),n.appendChild(t),n.appendChild(s),n}function $(){const n=e.createElement("div");n.className="sa-view";const i=e.createElement("div");i.className="sa-help-header",i.innerHTML=`<span class="title">Help</span><button class="sa-close-btn">${r.close}</button>`,i.querySelector(".sa-close-btn")?.addEventListener("click",l);const t=e.createElement("div");t.className="sa-help-scroll";const s=e.createElement("div");s.className="sa-help-search-wrap",s.innerHTML=`<div class="sa-help-search">${r.search}<input type="text" placeholder="Search for help" /></div>`;const w=e.createElement("div");w.className="sa-help-count",w.textContent=`${q.length} collections`;const y=e.createElement("div");function L(d){const f=q.filter(g=>g.title.toLowerCase().includes(d)||g.desc.toLowerCase().includes(d));w.textContent=`${f.length} collections`,y.innerHTML=f.map(g=>`
        <div class="sa-help-item">
          <div style="min-width:0;flex:1">
            <div class="title">${g.title}</div>
            <div class="desc">${g.desc}</div>
            <div class="articles">${g.articles} articles</div>
          </div>
          <span class="chevron">${r.chevron}</span>
        </div>
      `).join("")}L("");const S=s.querySelector("input");return S.addEventListener("input",()=>L(S.value.toLowerCase())),t.appendChild(s),t.appendChild(w),t.appendChild(y),n.appendChild(i),n.appendChild(t),n}function C(){const n=e.createElement("div");n.className="sa-view";const i=e.createElement("div");i.className="sa-news-header",i.innerHTML=`<span class="title">News</span><button class="sa-close-btn">${r.close}</button>`,i.querySelector(".sa-close-btn")?.addEventListener("click",l);const t=e.createElement("div");return t.className="sa-news-scroll",t.innerHTML=I.map(s=>`
      <div class="sa-news-item">
        <div class="tag-row">
          <span class="tag ${s.tagClass}">${s.tag}</span>
          <span class="date">${s.date}</span>
        </div>
        <div class="headline">${s.title}</div>
        <div class="body">${s.desc}</div>
      </div>
    `).join(""),n.appendChild(i),n.appendChild(t),n}function R(){const n=e.createElement("div");return n.className="sa-tab-bar",[{id:"home",label:"Home",icon:r.home},{id:"messages",label:"Messages",icon:r.messages},{id:"help",label:"Help",icon:r.help},{id:"news",label:"News",icon:r.news}].forEach(t=>{const s=e.createElement("button");s.className="sa-tab inactive",s.dataset.tab=t.id,s.innerHTML=`<div class="icon-wrap">${t.icon}</div><span class="label">${t.label}</span>`,s.addEventListener("click",()=>E(t.id)),n.appendChild(s)}),n}}function Y(){const e=window.AgentConfig||{},a=document.querySelector('script[src*="widget"]')?.dataset||{};return{agentId:e.agentId||a.agentId||"default",apiBase:e.apiBase||a.apiBase||window.location.origin,shape:e.shape||a.shape||"circle",style:e.style||a.style||"gradient",color1:e.color1||a.color1||"#6366f1",color2:e.color2||a.color2||"#8b5cf6",icon:e.icon||a.icon||"chat",iconColor:e.iconColor||a.iconColor||"#ffffff",size:e.size||Number(a.size)||64,shadow:e.shadow??a.shadow!=="false",rings:e.rings??a.rings==="true",greeting:e.greeting||a.greeting||"Hi there 👋 How can I help you today?"}}function J(e,m){const a=`fill="none" stroke="${m}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"`;switch(e){case"chat":return`<svg viewBox="0 0 24 24" ${a}><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`;case"smiley":return`<svg viewBox="0 0 24 24" ${a}><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>`;case"arrow-up":return`<svg viewBox="0 0 24 24" ${a}><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;case"grid":return`<svg viewBox="0 0 24 24" ${a}><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>`;case"lines":return`<svg viewBox="0 0 24 24" fill="${m}"><rect x="5" y="4" width="14" height="1.5" rx="0.5"/><rect x="5" y="8" width="14" height="1.5" rx="0.5"/><rect x="5" y="12" width="14" height="1.5" rx="0.5"/><rect x="5" y="16" width="14" height="1.5" rx="0.5"/><rect x="5" y="20" width="14" height="1.5" rx="0.5"/></svg>`;default:return""}}function P(){const e=Y(),m=W(e.apiBase);let a=!1,l=null,p=!1;const b=document.createElement("style");if(b.textContent=F({size:e.size,shape:e.shape,style:e.style,color1:e.color1,color2:e.color2,shadow:e.shadow,rings:e.rings}),document.head.appendChild(b),e.rings){const o=document.createElement("div");o.id="sa-widget-ring-1",document.body.appendChild(o);const c=document.createElement("div");c.id="sa-widget-ring-2",document.body.appendChild(c)}const h=document.createElement("div");h.id="sa-widget-bubble",h.innerHTML=`
    <div id="sa-widget-bubble-inner">
      <div id="sa-widget-bubble-icon">
        ${J(e.icon,e.iconColor)}
      </div>
    </div>
  `,document.body.appendChild(h),l=document.createElement("iframe"),l.id="sa-widget-iframe",l.title="Support Chat",l.setAttribute("loading","lazy"),document.body.appendChild(l);function u(){if(p||!l?.contentDocument)return;const o=l.contentDocument,c=o.createElement("style");c.textContent=V({color1:e.color1}),o.head.appendChild(c);const v=G(o,m,{color1:e.color1,color2:e.color2,greeting:e.greeting,agentId:e.agentId},()=>k());o.body.appendChild(v),requestAnimationFrame(()=>{v.classList.add("open")}),p=!0}function k(){if(a=!a,a){if(h.style.display="none",e.rings){const o=document.getElementById("sa-widget-ring-1"),c=document.getElementById("sa-widget-ring-2");o&&(o.style.display="none"),c&&(c.style.display="none")}l.classList.add("open"),p||(l.addEventListener("load",u,{once:!0}),setTimeout(u,50))}else l.classList.remove("open"),setTimeout(()=>{if(h.style.display="",e.rings){const o=document.getElementById("sa-widget-ring-1"),c=document.getElementById("sa-widget-ring-2");o&&(o.style.display=""),c&&(c.style.display="")}},350)}h.addEventListener("click",k),document.addEventListener("keydown",o=>{o.key==="Escape"&&a&&k()})}document.readyState==="loading"?document.addEventListener("DOMContentLoaded",P):P()})();
