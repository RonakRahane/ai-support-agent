// ─── Chat Panel (inside iframe) ──────────────────────────────
// Pure DOM. Replicates React ChatWidget exactly: dark theme,
// 4 tabs (Home, Messages, Help, News), bottom tab bar.

import type { WidgetApi } from './api';

// ─── SVG Icons (inline, no deps) ─────────────────────────────
const ICONS = {
  botIcon: `<svg width="24" height="24" viewBox="0 0 48 48" fill="none"><defs><linearGradient id="holo" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#c4b5fd"/><stop offset="35%" stop-color="#a7f3d0"/><stop offset="65%" stop-color="#e0e7ff"/><stop offset="100%" stop-color="#bbf7d0"/></linearGradient></defs><path d="M14 8h20a4 4 0 0 1 4 4v20l-10 7a4 4 0 0 1-4.5 0L14 32V12a4 4 0 0 1 4-4z" fill="url(#holo)"/><rect x="19" y="22" width="10" height="2.5" rx="1.25" fill="#1a1a2e"/><path d="M38 8l1 3 3 1-3 1-1 3-1-3-3-1 3-1 1-3z" fill="white" opacity="0.9"/></svg>`,
  close: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`,
  chevron: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><polyline points="9 18 15 12 9 6"/></svg>`,
  search: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>`,
  back: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/></svg>`,
  send: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>`,
  paperclip: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>`,
  smile: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>`,
  mic: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/></svg>`,
  // Tab bar icons
  home: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>`,
  messages: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`,
  help: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
  news: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M22 17H2a3 3 0 0 0 3-3V9a7 7 0 0 1 14 0v5a3 3 0 0 0 3 3zm-8.27 4a2 2 0 0 1-3.46 0"/></svg>`,
};

// ─── Static data (same as React component) ───────────────────
const HELP_COLLECTIONS = [
  { title: 'Getting Started', desc: 'Everything you need to know to get started.', articles: 24 },
  { title: 'API Reference', desc: 'Technical documentation for developers.', articles: 31 },
  { title: 'Billing & Plans', desc: 'Subscriptions, invoices, and payment methods.', articles: 18 },
  { title: 'Troubleshooting', desc: 'Common issues and how to resolve them.', articles: 42 },
  { title: 'Account & Security', desc: 'Password resets, 2FA, and permissions.', articles: 15 },
];

const NEWS_ITEMS = [
  { title: 'v2.4 Release — Confidence Scoring', desc: 'The agent now shows confidence scores with every response, so you always know how sure it is.', date: 'Feb 24, 2026', tag: 'Product Update', tagClass: 'update' },
  { title: 'New: Knowledge Gap Detection', desc: "Automatically surfaces topics your agent can't answer yet. Check the dashboard weekly.", date: 'Feb 20, 2026', tag: 'New Feature', tagClass: 'feature' },
  { title: 'Policy Engine is Live', desc: 'Configure refund limits, legal blocks, and brand tone enforcement from Settings.', date: 'Feb 15, 2026', tag: 'New Feature', tagClass: 'feature' },
  { title: 'Maintenance Window — Feb 12', desc: 'Scheduled maintenance from 2:00 AM to 4:00 AM UTC. Expect brief downtime.', date: 'Feb 10, 2026', tag: 'Maintenance', tagClass: 'maint' },
];

const QUICK_LINKS = [
  { label: 'Getting Started Guide', count: '24 articles' },
  { label: 'API Reference', count: '31 articles' },
  { label: 'Billing & Plans', count: '18 articles' },
];

// ─── Types ───────────────────────────────────────────────────
export interface ChatConfig {
  color1: string;
  color2: string;
  greeting: string;
  agentId: string;
  agentName?: string;
}

type TabId = 'home' | 'messages' | 'help' | 'news';

// ─── Main export ─────────────────────────────────────────────
export function createChatPanel(
  doc: Document,
  api: WidgetApi,
  config: ChatConfig,
  onClose: () => void,
): HTMLElement {
  const agentName = config.agentName || 'AI Support';
  let activeTab: TabId = 'home';
  let isProcessing = false;

  // ─── Panel container ───
  const panel = doc.createElement('div');
  panel.className = 'sa-panel';

  // ─── Create all 4 views ───
  const homeView = createHomeView();
  const messagesView = createMessagesView();
  const helpView = createHelpView();
  const newsView = createNewsView();
  const tabBar = createTabBar();

  panel.appendChild(homeView);
  panel.appendChild(messagesView);
  panel.appendChild(helpView);
  panel.appendChild(newsView);
  panel.appendChild(tabBar);

  switchTab('home');

  return panel;

  // ─── Tab switching ─────────────────────────────────────────
  function switchTab(tab: TabId) {
    activeTab = tab;
    [homeView, messagesView, helpView, newsView].forEach(v => v.classList.remove('active'));
    const views: Record<TabId, HTMLElement> = { home: homeView, messages: messagesView, help: helpView, news: newsView };
    views[tab].classList.add('active');
    // Update tab bar highlights
    tabBar.querySelectorAll('.sa-tab').forEach(btn => {
      const t = (btn as HTMLElement).dataset.tab as TabId;
      btn.className = `sa-tab ${t === tab ? 'active' : 'inactive'}`;
      const sw = t === tab ? '2.2' : '1.6';
      btn.querySelectorAll('svg').forEach(svg => svg.setAttribute('stroke-width', sw));
    });
  }

  // ═══════════════════════════════════════════════════════════
  // HOME VIEW
  // ═══════════════════════════════════════════════════════════
  function createHomeView(): HTMLElement {
    const view = doc.createElement('div');
    view.className = 'sa-view';
    view.innerHTML = `
      <div class="sa-home-header">
        <div class="sa-bot-icon-wrap">${ICONS.botIcon}</div>
        <button class="sa-close-btn">${ICONS.close}</button>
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
            <span style="width:20px;height:20px;display:flex;align-items:center;justify-content:center">${ICONS.botIcon.replace(/width="24"/g, 'width="20"').replace(/height="24"/g, 'height="20"')}</span>
            ${ICONS.chevron}
          </span>
        </button>
        <button class="sa-search-card" data-action="search">
          ${ICONS.search}
          <span>Search for help</span>
        </button>
        <div class="sa-section-label">Quick links</div>
        ${QUICK_LINKS.map(l => `
          <button class="sa-quick-link" data-action="help">
            <span class="label">${l.label}</span>
            <span class="count">${l.count}</span>
          </button>
        `).join('')}
        ${NEWS_ITEMS[0] ? `
          <button class="sa-news-card" data-action="news">
            <div class="tag">${NEWS_ITEMS[0].tag}</div>
            <div class="headline">${NEWS_ITEMS[0].title}</div>
            <div class="body">${NEWS_ITEMS[0].desc}</div>
          </button>
        ` : ''}
      </div>
    `;
    // Wire events
    view.querySelector('[data-action="ask"]')?.addEventListener('click', () => switchTab('messages'));
    view.querySelector('[data-action="search"]')?.addEventListener('click', () => switchTab('help'));
    view.querySelectorAll('[data-action="help"]').forEach(el => el.addEventListener('click', () => switchTab('help')));
    view.querySelector('[data-action="news"]')?.addEventListener('click', () => switchTab('news'));
    view.querySelector('.sa-close-btn')?.addEventListener('click', onClose);
    return view;
  }

  // ═══════════════════════════════════════════════════════════
  // MESSAGES VIEW
  // ═══════════════════════════════════════════════════════════
  function createMessagesView(): HTMLElement {
    const view = doc.createElement('div');
    view.className = 'sa-view';

    // Header
    const header = doc.createElement('div');
    header.className = 'sa-msg-header';
    header.innerHTML = `
      <div class="sa-msg-header-left">
        <button class="sa-back-btn">${ICONS.back}</button>
        <div class="sa-bot-icon-wrap">${ICONS.botIcon}</div>
        <span class="name">${agentName}</span>
      </div>
      <button class="sa-close-btn">${ICONS.close}</button>
    `;
    header.querySelector('.sa-back-btn')?.addEventListener('click', () => switchTab('home'));
    header.querySelector('.sa-close-btn')?.addEventListener('click', onClose);

    // Messages area
    const messagesEl = doc.createElement('div');
    messagesEl.className = 'sa-messages';

    // Add greeting
    if (config.greeting) {
      const greetWrap = doc.createElement('div');
      const greetMsg = doc.createElement('div');
      greetMsg.className = 'sa-msg-bot';
      greetMsg.textContent = config.greeting;
      greetWrap.appendChild(greetMsg);
      const meta = doc.createElement('div');
      meta.className = 'sa-msg-meta';
      meta.textContent = `${agentName} • AI Agent • Just now`;
      greetWrap.appendChild(meta);
      messagesEl.appendChild(greetWrap);
    }

    // Input area
    const inputWrap = doc.createElement('div');
    inputWrap.className = 'sa-input-wrap';
    inputWrap.innerHTML = `
      <div class="sa-input-box">
        <input type="text" placeholder="Ask a question..." />
        <div class="sa-input-actions">
          <div class="sa-input-icons">
            <button>${ICONS.paperclip}</button>
            <button>${ICONS.smile}</button>
            <button class="sa-gif-btn">GIF</button>
            <button>${ICONS.mic}</button>
          </div>
          <button class="sa-send-btn inactive" disabled>${ICONS.send}</button>
        </div>
      </div>
    `;

    const input = inputWrap.querySelector('input') as HTMLInputElement;
    const sendBtn = inputWrap.querySelector('.sa-send-btn') as HTMLButtonElement;

    input.addEventListener('input', () => {
      const hasText = input.value.trim().length > 0;
      sendBtn.className = `sa-send-btn ${hasText ? 'active' : 'inactive'}`;
      sendBtn.disabled = !hasText;
    });

    input.addEventListener('keydown', (e: KeyboardEvent) => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); }
    });
    sendBtn.addEventListener('click', handleSend);

    async function handleSend() {
      const text = input.value.trim();
      if (!text || isProcessing) return;
      input.value = '';
      sendBtn.className = 'sa-send-btn inactive';
      sendBtn.disabled = true;

      // User message
      const userWrap = doc.createElement('div');
      userWrap.style.display = 'flex';
      userWrap.style.justifyContent = 'flex-end';
      const userMsg = doc.createElement('div');
      userMsg.className = 'sa-msg-user';
      userMsg.textContent = text;
      userWrap.appendChild(userMsg);
      messagesEl.appendChild(userWrap);
      messagesEl.scrollTop = messagesEl.scrollHeight;

      isProcessing = true;

      // Typing indicator
      const typing = doc.createElement('div');
      typing.className = 'sa-typing';
      typing.innerHTML = '<span></span><span></span><span></span>';
      messagesEl.appendChild(typing);
      messagesEl.scrollTop = messagesEl.scrollHeight;

      let fullResponse = '';

      try {
        await api.sendMessage(
          text,
          config.agentId,
          (chunk: string) => {
            if (typing.parentNode) typing.remove();
            if (!fullResponse) {
              fullResponse = chunk;
              const wrap = doc.createElement('div');
              const msg = doc.createElement('div');
              msg.className = 'sa-msg-bot';
              msg.setAttribute('data-streaming', 'true');
              msg.textContent = fullResponse;
              wrap.appendChild(msg);
              const meta = doc.createElement('div');
              meta.className = 'sa-msg-meta';
              meta.textContent = `${agentName} • AI Agent • Just now`;
              wrap.appendChild(meta);
              messagesEl.appendChild(wrap);
            } else {
              fullResponse += chunk;
              const last = messagesEl.querySelector('.sa-msg-bot[data-streaming="true"]:last-of-type');
              if (last) last.textContent = fullResponse;
            }
            messagesEl.scrollTop = messagesEl.scrollHeight;
          },
          () => {
            if (typing.parentNode) typing.remove();
            if (!fullResponse) {
              addBotMsg("I'm sorry, I couldn't generate a response. Please try again.");
            }
            isProcessing = false;
          },
          () => {
            if (typing.parentNode) typing.remove();
            addBotMsg("Sorry, something went wrong. Please try again later.");
            isProcessing = false;
          },
        );
      } catch {
        if (typing.parentNode) typing.remove();
        addBotMsg("Sorry, something went wrong. Please try again later.");
        isProcessing = false;
      }
    }

    function addBotMsg(text: string) {
      const wrap = doc.createElement('div');
      const msg = doc.createElement('div');
      msg.className = 'sa-msg-bot';
      msg.textContent = text;
      wrap.appendChild(msg);
      const meta = doc.createElement('div');
      meta.className = 'sa-msg-meta';
      meta.textContent = `${agentName} • AI Agent • Just now`;
      wrap.appendChild(meta);
      messagesEl.appendChild(wrap);
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    view.appendChild(header);
    view.appendChild(messagesEl);
    view.appendChild(inputWrap);
    return view;
  }

  // ═══════════════════════════════════════════════════════════
  // HELP VIEW
  // ═══════════════════════════════════════════════════════════
  function createHelpView(): HTMLElement {
    const view = doc.createElement('div');
    view.className = 'sa-view';

    const header = doc.createElement('div');
    header.className = 'sa-help-header';
    header.innerHTML = `<span class="title">Help</span><button class="sa-close-btn">${ICONS.close}</button>`;
    header.querySelector('.sa-close-btn')?.addEventListener('click', onClose);

    const scroll = doc.createElement('div');
    scroll.className = 'sa-help-scroll';

    // Search
    const searchWrap = doc.createElement('div');
    searchWrap.className = 'sa-help-search-wrap';
    searchWrap.innerHTML = `<div class="sa-help-search">${ICONS.search}<input type="text" placeholder="Search for help" /></div>`;

    const countEl = doc.createElement('div');
    countEl.className = 'sa-help-count';
    countEl.textContent = `${HELP_COLLECTIONS.length} collections`;

    const listEl = doc.createElement('div');

    function renderCollections(filter: string) {
      const filtered = HELP_COLLECTIONS.filter(c =>
        c.title.toLowerCase().includes(filter) || c.desc.toLowerCase().includes(filter)
      );
      countEl.textContent = `${filtered.length} collections`;
      listEl.innerHTML = filtered.map(c => `
        <div class="sa-help-item">
          <div style="min-width:0;flex:1">
            <div class="title">${c.title}</div>
            <div class="desc">${c.desc}</div>
            <div class="articles">${c.articles} articles</div>
          </div>
          <span class="chevron">${ICONS.chevron}</span>
        </div>
      `).join('');
    }

    renderCollections('');
    const searchInput = searchWrap.querySelector('input') as HTMLInputElement;
    searchInput.addEventListener('input', () => renderCollections(searchInput.value.toLowerCase()));

    scroll.appendChild(searchWrap);
    scroll.appendChild(countEl);
    scroll.appendChild(listEl);
    view.appendChild(header);
    view.appendChild(scroll);
    return view;
  }

  // ═══════════════════════════════════════════════════════════
  // NEWS VIEW
  // ═══════════════════════════════════════════════════════════
  function createNewsView(): HTMLElement {
    const view = doc.createElement('div');
    view.className = 'sa-view';

    const header = doc.createElement('div');
    header.className = 'sa-news-header';
    header.innerHTML = `<span class="title">News</span><button class="sa-close-btn">${ICONS.close}</button>`;
    header.querySelector('.sa-close-btn')?.addEventListener('click', onClose);

    const scroll = doc.createElement('div');
    scroll.className = 'sa-news-scroll';
    scroll.innerHTML = NEWS_ITEMS.map(item => `
      <div class="sa-news-item">
        <div class="tag-row">
          <span class="tag ${item.tagClass}">${item.tag}</span>
          <span class="date">${item.date}</span>
        </div>
        <div class="headline">${item.title}</div>
        <div class="body">${item.desc}</div>
      </div>
    `).join('');

    view.appendChild(header);
    view.appendChild(scroll);
    return view;
  }

  // ═══════════════════════════════════════════════════════════
  // TAB BAR
  // ═══════════════════════════════════════════════════════════
  function createTabBar(): HTMLElement {
    const bar = doc.createElement('div');
    bar.className = 'sa-tab-bar';

    const tabs: { id: TabId; label: string; icon: string }[] = [
      { id: 'home', label: 'Home', icon: ICONS.home },
      { id: 'messages', label: 'Messages', icon: ICONS.messages },
      { id: 'help', label: 'Help', icon: ICONS.help },
      { id: 'news', label: 'News', icon: ICONS.news },
    ];

    tabs.forEach(t => {
      const btn = doc.createElement('button');
      btn.className = 'sa-tab inactive';
      btn.dataset.tab = t.id;
      btn.innerHTML = `<div class="icon-wrap">${t.icon}</div><span class="label">${t.label}</span>`;
      btn.addEventListener('click', () => switchTab(t.id));
      bar.appendChild(btn);
    });

    return bar;
  }
}
