var SupportWidget=(function(oe){"use strict";const dt=["light","dark"],V={width:400,height:680,minWidth:320,minHeight:440,maxWidthShare:.75},re={minWidth:420,maxWidth:1100,minHeight:360,maxHeight:960},ae={layout:"bubble",style:"gradient",theme:"light",barTheme:"light",panelSurface:"solid",shape:"circle",color1:"#6366f1",color2:"#8b5cf6",icon:"chat",iconColor:"#ffffff",size:64,shadow:!0,rings:!1,greeting:"Hi there 👋 How can I help you today?",placeholder:"Ask a question",position:"bottom-right",offset:20,suggestions:["What can I ask you about?","How do returns work?","How long does delivery take?"],showSuggestions:!0,showSources:!0,showActivity:!0,barWidth:520,barHeight:54,panelHeight:520,privacyUrl:""},ut="AI Support",B={greeting:400,placeholder:120,agentName:60,token:32,size:{min:36,max:160},offset:{min:0,max:120},suggestion:120,suggestions:3,barWidth:{min:320,max:900},barHeight:{min:44,max:72},panelHeight:{min:360,max:800},privacyUrl:300},xe=Object.keys(ae),pt=/^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/i,we=/^https?:\/\/[^\s"'<>]+$/i;function K(e,n,t){if(typeof e!="string")return t;const i=e.trim();return i?i.slice(0,n):t}const ft="Ask a question or click to open AI assistant...";function ht(e,n){const t=K(e,B.placeholder,n);return t===ft?n:t}function ye(e,n){return dt.includes(e)?e:n}function le(e,n){return typeof e=="string"&&pt.test(e.trim())?e.trim().toLowerCase():n}function gt(e,n){return typeof e=="string"?e.trim().slice(0,B.greeting):n}function mt(e){const n=typeof e=="string"?e.trim():"";return n.length<=B.privacyUrl&&we.test(n)?n:""}function X(e,n){return typeof e=="boolean"?e:e==="true"?!0:e==="false"?!1:n}function J(e,n,t){const i=typeof e=="number"?e:Number(e);return Number.isFinite(i)?Math.min(n.max,Math.max(n.min,Math.round(i))):t}function bt(e){return e.replace(/[A-Z]/g,n=>`_${n.toLowerCase()}`)}function xt(e){const n=e??{},t=o=>{const c=n[o];return c??n[bt(o)]},i=ae,s=ye(t("theme"),i.theme);return{layout:t("layout")==="search-bar"?"search-bar":"bubble",style:K(t("style"),B.token,i.style),theme:s,barTheme:ye(t("barTheme"),s),panelSurface:t("panelSurface")==="glass"?"glass":"solid",shape:K(t("shape"),B.token,i.shape),color1:le(t("color1"),i.color1),color2:le(t("color2"),i.color2),icon:K(t("icon"),B.token,i.icon),iconColor:le(t("iconColor"),i.iconColor),size:J(t("size"),B.size,i.size),shadow:X(t("shadow"),i.shadow),rings:X(t("rings"),i.rings),greeting:gt(t("greeting"),i.greeting),placeholder:ht(t("placeholder"),i.placeholder),position:t("position")==="bottom-left"?"bottom-left":"bottom-right",offset:J(t("offset"),B.offset,i.offset),suggestions:wt(t("suggestions")),showSuggestions:X(t("showSuggestions"),i.showSuggestions),showSources:X(t("showSources"),i.showSources),showActivity:X(t("showActivity"),i.showActivity),barWidth:J(t("barWidth"),B.barWidth,i.barWidth),barHeight:J(t("barHeight"),B.barHeight,i.barHeight),panelHeight:J(t("panelHeight"),B.panelHeight,i.panelHeight),privacyUrl:mt(t("privacyUrl"))}}function wt(e){const n=Array.isArray(e)?e.filter(t=>typeof t=="string"&&t.trim()!=="").map(t=>t.trim().slice(0,B.suggestion)).slice(0,B.suggestions):[];return n.length?n:[...ae.suggestions]}function yt(e,n={}){const t={...e};for(const i of xe){const s=n[i];s!==void 0&&s!==""&&(t[i]=s)}return{...xt(t),agentName:K(e.name,B.agentName,ut),poweredBy:e.powered_by===!0}}function ve(e,n){const t=e.ownerDocument;e.textContent="";const i=n.replace(/\r/g,"").split(`
`);let s=[],o=[],c=[];const a=()=>{if(!s.length)return;const f=t.createElement("p");te(f,s.join(" "),t),e.appendChild(f),s=[]},p=()=>{c=[]},u=()=>{const f=o.filter(h=>!h.every(m=>/^:?-+:?$/.test(m.trim())));if(o=[],!f.length)return;const r=$t(f.slice(1)),l=t.createElement("div");l.className="sa-md-table";const d=t.createElement("table");f.forEach((h,m)=>{const b=t.createElement("tr");h.forEach((y,v)=>{const x=t.createElement(m===0?"th":"td");r[v]&&(x.className="sa-num"),te(x,y.trim(),t),b.appendChild(x)}),d.appendChild(b)}),l.appendChild(d),e.appendChild(l)};for(const f of i){const r=f.replace(/\s+$/,""),l=r.trim();if(l.startsWith("|")&&(l.endsWith("|")||o.length)&&l.length>1){a(),p(),o.push(l.slice(1,l.endsWith("|")?-1:void 0).split("|"));continue}u();const d=/^([ \t]*)([-*•]|\d{1,3}[.)])\s+(.*)$/.exec(r);if(d){a();const m=Math.min(3,Math.floor(d[1].replace(/\t/g,"  ").length/2)),b=/\d/.test(d[2]);c.length=Math.min(c.length,m+1);let y=c[m];(!y||m===0&&y.tagName.toLowerCase()!==(b?"ol":"ul"))&&(y=t.createElement(b?"ol":"ul"),((m>0?c[m-1]?.lastElementChild:null)??e).appendChild(y),c[m]=y);const v=t.createElement("li");te(v,d[3].trim(),t),y.appendChild(v);continue}p();const h=/^(#{1,4})\s+(.*)$/.exec(l);if(h){a();const m=t.createElement(h[1].length<=2?"h3":"h4");te(m,h[2].trim(),t),e.appendChild(m);continue}if(!l){a();continue}s.push(l)}a(),u()}const vt=/^[^\w]*[+-]?[\d,]+(\.\d+)?\s*(%|[a-z]{1,12}(\s[a-z]{1,12})?)?$/i;function $t(e){const n=e.reduce((t,i)=>Math.max(t,i.length),0);return Array.from({length:n},(t,i)=>{let s=0;for(const o of e){const c=(o[i]??"").trim();if(!(!c||c==="—"||c==="-")){if(!vt.test(c))return!1;s+=1}}return s>0})}const kt=/(\*\*([^*]+)\*\*)|(`([^`]+)`)|(\[([^\]]+)\]\((https?:\/\/[^\s)]+)\))|(\*([^*\n]+)\*)/g;function te(e,n,t){let i=0;for(const s of n.matchAll(kt)){const o=s.index??0;if(o>i&&e.appendChild(t.createTextNode(n.slice(i,o))),s[2]!==void 0){const c=t.createElement("strong");c.textContent=s[2],e.appendChild(c)}else if(s[4]!==void 0){const c=t.createElement("code");c.textContent=s[4],e.appendChild(c)}else if(s[6]!==void 0&&s[7]!==void 0){const c=t.createElement("a");c.textContent=s[6],c.href=s[7],c.target="_blank",c.rel="noopener noreferrer",e.appendChild(c)}else if(s[9]!==void 0){const c=t.createElement("em");c.textContent=s[9],e.appendChild(c)}i=o+s[0].length}i<n.length&&e.appendChild(t.createTextNode(n.slice(i)))}const q={chevronDown:'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>',close:'<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',compose:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>',arrowUp:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>',mic:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>',thumb:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M7 21H4a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1h3m0 10 4 1a3 3 0 0 0 3-1l4-7a2 2 0 0 0-2-3h-4l1-4a2 2 0 0 0-2-2L7 9v12Z"/></svg>',person:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>'},$e="Stopped.",ke="That message didn't reach the assistant, so it hasn't been answered. Check your connection and try again.",St=`<button type="button" class="sa-fin-icon-btn sa-fin-new" title="New conversation" aria-label="New conversation">${q.compose}</button>`;function Se(e,n){return`
<div class="sa-fin-header-left">
<span class="sa-fin-title"><span class="sa-fin-dot" aria-hidden="true"></span><span class="sa-fin-name">${F(e)}</span></span>
</div>
<div class="sa-fin-header-right">${St}${n}</div>
`}const Ee='<span class="sa-fin-prompt" aria-hidden="true">&gt;</span>',Et="This chat is stored to answer you and improve our replies.";function Ce(e){const n=e.privacyUrl?` <a href="${F(e.privacyUrl)}" target="_blank" rel="noopener noreferrer">Read the privacy policy&nbsp;→</a>`:"";return`
<div class="sa-fin-privacy" role="note">
<p>${Et}${n}</p>
<button type="button" class="sa-fin-privacy-x" title="Dismiss" aria-label="Dismiss">${q.close}</button>
</div>
`}const Ae="Continue the conversation";function ce(e){return e.showSuggestions?e.suggestions:[]}const Ct="I'm sorry, I couldn't generate a response. Please try again.";function F(e){return e.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;")}function At(e){return e.length===0?"":`
<div class="sa-sb-suggestions" role="list">
${e.map(n=>`<button type="button" class="sa-sb-suggestion" role="listitem">${F(n)}</button>`).join("")}
</div>
`}function Lt(e){return`
<div class="sa-sb-card" role="dialog" aria-label="${F(e.agentName)}">
<div class="sa-fin-header">${Se(e.agentName,`<button type="button" class="sa-fin-icon-btn sa-close-btn sa-sb-collapse" title="Hide the conversation" aria-label="Hide the conversation">${q.chevronDown}</button>`)}</div>
<div class="sa-fin-well">
<div class="sa-fin-messages"></div>
${Ce(e)}
</div>
<button type="button" class="sa-sb-jump" title="Jump to the latest message" aria-label="Jump to the latest message">${q.chevronDown}</button>
<p class="sa-sb-foot">${Le(e)}</p>
</div>

${e.greeting?`<div class="sa-sb-greet">${F(e.greeting)}</div>`:""}
${At(ce(e))}
<form class="sa-sb-pill">
${Ee}
<textarea rows="1" maxlength="2000" placeholder="${F(e.placeholder)}" class="sa-sb-input" aria-label="Ask a question"></textarea>
<div class="sa-sb-actions">
<button type="button" class="sa-sb-tool sa-sb-mic" title="Speak your question" aria-label="Speak your question">${q.mic}</button>
<button type="submit" class="sa-sb-submit" aria-label="Send">${q.arrowUp}</button>
</div>
</form>
`}function Tt(e){return Se(e,`<button type="button" class="sa-fin-icon-btn sa-close-btn" title="Close" aria-label="Close">${q.close}</button>`)}function Mt(e){return!e.showSuggestions||!e.suggestions.length?"":`
<div class="sa-fin-suggestions" role="list">
${e.suggestions.slice(0,3).map(n=>`<button type="button" class="sa-fin-suggestion" role="listitem">${F(n)}</button>`).join("")}
</div>
`}const Z="That request didn't reach the team, so nobody has been notified. Please try again, or contact the store directly.";function _t(){return`
<input type="text" maxlength="300" placeholder="What was wrong? (optional)" aria-label="What was wrong?" />
<div class="sa-fin-note-row">
<button type="submit" class="sa-fin-note-send">Send</button>
<button type="button" class="sa-fin-note-person">${q.person} Talk to a person</button>
</div>
`}function Nt(e){const n=e?"Yes, pass it on":"Yes, leave my email";return`
<div class="sa-fin-offer-row">
<button type="button" class="sa-fin-offer-yes">${q.person} ${F(n)}</button>
<button type="button" class="sa-fin-offer-no">No thanks</button>
</div>
`}function Ht(){return`
<p class="sa-fin-card-title">${q.person} Where should we send it?</p>
<p class="sa-fin-card-line">Nobody is online right now. Leave an address and the team will reply there.</p>
<form class="sa-fin-card-form">
<input type="email" required placeholder="you@example.com" aria-label="Your email" />
<button type="submit">Send</button>
</form>
`}function It(e,n){if(n==="pending")return`<p class="sa-fin-card-title">${q.person} Getting a person…</p>`;const t=n==="here",i=e||(t?"Keep this chat open, or come back later: the reply will be waiting here.":"Leave your email and the team will reply to you there.");return`<p class="sa-fin-card-title">${q.person} A person will reply ${t?"here":"by email"}</p>
<p class="sa-fin-card-line">${F(i)}</p>`+(n==="email"?'<form class="sa-fin-card-form"><input type="email" required placeholder="you@example.com" aria-label="Your email" /><button type="submit">Send</button></form>':"")}function Pt(e){return e.poweredBy?' <span class="sa-powered">Powered by Questo</span>':""}function Dt(e){return`
${Ce(e)}
<div class="sa-fin-input-pill">
${Ee}
<input type="text" maxlength="2000" placeholder="${F(e.placeholder)}" aria-label="Ask a question" />
<button type="button" class="sa-fin-send-btn inactive" disabled aria-label="Send">${q.arrowUp}</button>
</div>
`}function Le(e){return`${Pt(e)} <button type="button" class="sa-fin-person-link"></button>`}const Te=new WeakMap;function O(e,n){const t=e.ownerDocument.defaultView??globalThis;let i=Te.get(t);if(i===void 0){try{i=t.trustedTypes?.createPolicy("support-widget",{createHTML:s=>s})??null}catch{i=null}Te.set(t,i)}e.innerHTML=i?i.createHTML(n):n}function Rt(e,n,t,i,s,o){function c(r,l,d){const h=e.createElement("button");return h.type="button",h.className=r,O(h,l),h.title=d,h.setAttribute("aria-label",d),h}function a(r){const l=e.createElement("div");return l.className="sa-fin-card",l.textContent=r?"Thank you — that goes straight to the team.":"Thank you — noted.",l}function p(r,l){const d=e.createElement("div");d.className="sa-fin-card sa-fin-offer",O(d,Nt(r)),d.querySelector(".sa-fin-offer-no")?.addEventListener("click",()=>{d.replaceWith(e.createTextNode(""))});const m=d.querySelector(".sa-fin-offer-yes");return m?.addEventListener("click",()=>{if(!m)return;if(m.disabled=!0,r){d.replaceWith(f("",void 0,"pending")),o(l);return}const b=e.createElement("div");b.className="sa-fin-card sa-fin-person",O(b,Ht()),d.replaceWith(b);const y=b.querySelector("input");y?.focus(),b.querySelector("form")?.addEventListener("submit",v=>{v.preventDefault();const x=(y?.value||"").trim();if(!x)return;const k=b.querySelector('button[type="submit"]');k&&(k.disabled=!0),n.requestPerson(t,x).then(E=>{b.replaceWith(E?f(E.ticket_id||"",`Thanks — the team will reply to ${x}.`,"sent"):u())})})}),d}function u(){const r=e.createElement("div");r.className="sa-fin-card sa-fin-person";const l=e.createElement("p");return l.className="sa-fin-card-line",l.textContent=Z,r.appendChild(l),s(Z),r}function f(r,l,d){const h=e.createElement("div");h.className="sa-fin-card sa-fin-person",O(h,It(l,d)),r&&d!=="pending"&&i.set(r,h),l&&s(l);const m=h.querySelector("form");return m?.addEventListener("submit",b=>{b.preventDefault();const y=m.querySelector("input").value.trim();if(!y)return;const v=m.querySelector("button");v&&(v.disabled=!0),n.requestPerson(t,y,"").then(x=>{m.replaceWith(e.createTextNode(""));const k=e.createElement("p");k.className="sa-fin-card-line",k.textContent=x?`The team will reply to ${y}.`:Z,h.appendChild(k),s(k.textContent)})}),h}return[c,a,p,f]}const Me="sa_widget_session_id",de="sa_widget_conversation_id",ne="sa_widget_cursor",ue="sa_widget_history";function ie(e){try{return localStorage.getItem(e)}catch{return null}}function U(e,n){try{localStorage.setItem(e,n)}catch{}}const _e=e=>new Promise(n=>setTimeout(n,e)),qt=5e3,zt=3e4,Wt=250;let pe=null;function Ne(){if(pe)return pe;const e=ie(Me)||crypto.randomUUID?.()||`${Date.now()}-${Math.random().toString(36).slice(2)}`;return U(Me,e),pe=e}function Bt(){let e=ie(de)||null,n=ie(ne);return{get conversationId(){return e},get cursor(){return n},remember(t){!t||t===e||(e=t,U(de,t),n=null,U(ne,""))},advance(t){t&&(n=t,U(ne,t))},forget(t){t&&t!==e||(e=n=null,U(de,""),U(ne,""),U(ue,""))}}}function He(e){const n=Number(e),t=Number.isFinite(n)&&n>0?Math.min(n,15):3;return new Promise(i=>setTimeout(i,t*1e3))}async function Ot(e,n){const t={...n.startsWith("wk_")?{key:n}:{agent_id:n},visitor:Ne()},i=()=>fetch(e,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(t)});let s=await i();if((s.status===503||s.status===429)&&(await He(s.headers.get("Retry-After")),s=await i()),!s.ok)throw s.status===503||s.status===429?new Error("Support is busier than usual right now. Please try again in a moment."):s.status===403?new Error("This site is not registered for the support agent. Add the domain in the dashboard under Settings › Deploy."):s.status===404?new Error("This support agent key is not recognised. If you rotated it recently, copy the new snippet from the dashboard under Settings › Deploy."):new Error(`Could not start a support session (${s.status})`);const o=await s.json();if(!o?.token)throw new Error("Session response carried no token");return o.token}function jt(e){let n=null;const t=i=>n=Ot(e,i).catch(s=>{throw n=null,s});return async function(s,o){const c=n??t(s);let a=await o(await c);return a.status===401&&(a=await o(await(n===c?t(s):n??t(s)))),a}}function Ie(e,n){try{const t=JSON.parse(ie(ue)||"{}");return t.a===e&&t.c===n&&t.m.every(i=>typeof i.content=="string")?t.m:[]}catch{return[]}}function Pe(e,n,t){U(ue,JSON.stringify({a:e,c:n,m:t.slice(-20)}))}function Gt(e,n,t){Pe(e,n,[...Ie(e,n),t])}function Ft(e,n,t){const i=e.createElement("div");i.style.display="contents";function s(o,c){i.parentElement||o.appendChild(i);let a=i.firstChild;for(const p of c){if(t.has(p.id)){a=null;continue}t.add(p.id);let u;if(p.role==="user"){u=e.createElement("div"),u.className="sa-fin-msg-user-wrap";const f=e.createElement("div");f.className="sa-fin-msg-user",f.textContent=p.content,u.appendChild(f)}else u=n("sa-fin-msg-bot",p.content,p.from_human?"Support agent • a person":void 0);i.insertBefore(u,a)}c.length&&(o.scrollTop=o.scrollHeight)}return[s,()=>i.remove()]}function Ut(e){const{id:n,label:t,kind:i,count:s}=e;return typeof t!="string"||!t||!["done","check","error"].includes(i)?null:{id:typeof n=="string"&&n?n.slice(0,24):t,label:t.slice(0,160),kind:i,count:typeof s=="number"&&s>1?s:1}}function De(e){return e.length>1&&e.reduce((n,t)=>n+(t.kind==="check"?0:t.count),0)>1}const fe='<path d="M6 1.2 1.6 3.6v4.8L6 10.8l4.4-2.4V3.6zM1.6 3.6 6 6l4.4-2.4M6 6v4.8"/>',Re='<circle cx="6" cy="4" r="2.2"/><path d="M2 11a4 4 0 0 1 8 0"/>',qe={dot:'<circle cx="6" cy="6" r=".8"/>',docs:'<circle cx="5" cy="5" r="3.5"/><path d="m7.6 7.6 3 3"/>',order:fe,products:fe,record:fe,account:Re,details:Re,history:'<path d="M2 2.5h8v6H5.5L3 10.5v-2H2z"/>',kb:'<path d="M3 1.5h4l2 2v7H3zM7 1.5v2h2"/>',check:'<path d="m2.5 6.5 2.2 2.2 4.8-5"/>',error:'<circle cx="6" cy="6" r="4.5"/><path d="M6 3.8v2.6m0 1.8v.1"/>'};function ze(e,n,t,i,s){const o=e.createElement("li");o.className=i,O(o,`<svg viewBox="0 0 12 12" aria-hidden="true">${qe[t]||qe.dot}</svg>`);let c;if(s){const a=e.createElement("a");a.href=s,a.target="_blank",a.rel="noopener noreferrer",c=a}else c=e.createElement("span");return c.textContent=n,o.appendChild(c),o}function We(e,n){return ze(e,n.label,n.kind==="done"?n.id:n.kind,`sa-${n.kind}`,"")}function Be(e,n){const t=e.createElement("ul");t.className="sa-tree";for(const i of n)t.appendChild(i);return t}function Oe(e,n,t,i){const s=e.createElement("details");s.open=t;const o=e.createElement("summary");return o.textContent=n,s.append(o,Be(e,i)),s}function Yt(e,n,t,i,s){const o=t.response_type;if(o!=="answer"&&o!=="escalate")return null;const c=e.createElement("div");c.className="sa-fin-trail",s.showActivity&&De(n)&&c.appendChild(Oe(e,`Checked ${n.length} things · ${(i/1e3).toFixed(1)}s`,!1,n.map(p=>We(e,p))));const a=(s.showSources?t.citations||[]:[]).filter(p=>p&&typeof p.title=="string"&&p.title);return a.length&&c.appendChild(Oe(e,`Sources (${a.length})`,o==="escalate",a.map(p=>ze(e,p.title,p.kind==="record"?"record":"kb","",typeof p.url=="string"&&we.test(p.url)?p.url:"")))),c.firstElementChild?c:null}function Vt(e,n){const t=e.createElement("div");t.className="sa-fin-work";const i=e.createElement("div");i.className="sa-fin-working";const s=e.createElement("span");s.className="sa-mx",s.setAttribute("aria-hidden","true"),O(s,"<i></i>".repeat(9));const o=e.createElement("span"),c=e.createElement("span");i.append(s,o,c),t.appendChild(i);const a=Be(e,[]);a.setAttribute("aria-hidden","true");const p=new Map,u=Date.now(),f=()=>{const l=Math.floor((Date.now()-u)/1e3);c.textContent=l?`${o.textContent?" · ":""}${l}s`:""},r=setInterval(f,1e3);return r.unref?.(),{el:t,line:i,say(l){const d=l.replace(/…$/,"");!d||d===o.textContent||(o.textContent=d,f(),n(d))},step(l){const d=We(e,l),h=p.get(l.id);h?h[1].replaceWith(d):a.appendChild(d),p.set(l.id,[l,d]),!a.parentElement&&De([...p.values()].map(([m])=>m))&&t.appendChild(a)},stop(){return clearInterval(r),Date.now()-u}}}function Kt(e){const n=e?.message||"";return/not registered|Register it|rotated|Too many messages|Busier|too long/i.test(n)}function Xt(e,n,t,i,s,o,c={showSources:!0,showActivity:!0}){let a=null;function p(f,r,l){const d=e.createElement("div");d.className="sa-fin-msg-bot-wrap";const h=e.createElement("div");if(h.className=f,ve(h,r),d.appendChild(h),l){const m=e.createElement("div");m.className="sa-fin-msg-meta",m.textContent=l,d.appendChild(m)}return d}async function u(f,r,l){const d=a=new AbortController;i(!0),r.scrollTop=r.scrollHeight;const h=Vt(e,o);r.appendChild(h.el),r.scrollTop=r.scrollHeight;const m=[];let b="",y=null,v="",x="",k=!1,E=null,A=2;const N=450,H=(S,L)=>{if(y)ve(y,S);else{const P=p("sa-fin-msg-bot",S,l);y=P.firstElementChild,r.appendChild(P),P.appendChild(h.el)}y.classList.toggle("sa-fin-msg-draft",L),r.scrollTop=r.scrollHeight},D=()=>{if(E=null,v.length>=x.length&&x.startsWith(v)){v=x,H(v,k);return}x.startsWith(v)||(v=x),v=x.slice(0,v.length+A),H(v,k||v.length<x.length),E=e.defaultView?.requestAnimationFrame(D)??null},j=(S,L)=>{x=S,k=L;const P=x.startsWith(v)?x.length-v.length:x.length;A=Math.max(2,Math.ceil(P/(N/16))),E===null&&D()},z=()=>{E!==null&&e.defaultView?.cancelAnimationFrame(E),E=null,x&&v!==x&&(v=x,H(v,k))},R=(S,L)=>{const P=h.stop();S&&z(),k&&y&&(E!==null&&e.defaultView?.cancelAnimationFrame(E),E=null,(y.parentElement??y).remove(),b="");const $=!S&&b&&L?Yt(e,m,L,P,c):null;$?h.el.replaceWith($):h.el.remove(),S&&r.appendChild(p("sa-fin-msg-bot",S,l)),!S&&b&&L&&r.appendChild(s(L)),r.scrollTop=r.scrollHeight,o(S||b),i(!1)};try{await n.sendAgentMessage(f,t,{onStatus:S=>{h.say(S),r.scrollTop=r.scrollHeight},onStep:S=>{const L=Ut(S);L&&S.live===!0?(h.step(L),r.scrollTop=r.scrollHeight):L&&m.push(L)},onDraft:S=>j(S,!0),onChunk:S=>{b=k?S:b+S,j(b,!1)},onDone:S=>R(b?void 0:Ct,S),onError:S=>R(d.signal.aborted?$e:Kt(S)?S.message:ke)},d.signal)}catch{R(d.signal.aborted?$e:ke)}}return[p,u,()=>a?.abort()]}function Jt(e,n,t,i,s){let o=!1;const c=$=>{o=$,i?.($)},a=new Map;let p=!1,u=null,f=null;const r=new Set,l=e.createElement("div");l.className="sa-sr",l.setAttribute("aria-live","polite"),e.body.appendChild(l);const d=$=>{l.textContent=$.replace(/[*_`#]/g,"")},[h,m,b]=Xt(e,n,t,c,j,d,s),[y,v,x,k]=Rt(e,n,t,a,d,z),[E,A]=Ft(e,h,r);function N($){Gt(t,n.getConversationId(),$),!(!f||r.has($.id)||!$.from_human)&&(r.add($.id),f.appendChild(h("sa-fin-msg-bot",$.content,"Support agent • a person • just now")),f.scrollTop=f.scrollHeight,d(`A person replied: ${$.content}`))}let H=!1;async function D($){const g=n.getConversationId();E($,Ie(t,g));const C=await n.history(t);if(n.getConversationId()!==g)return A();!C||H||(H=!0,E($,C),Pe(t,g,C))}function j($){const g=e.createElement("div");g.className="sa-fin-actions";const C=$.escalation||null;if(C?.offer)return g.appendChild(x(!!C.human_available,g)),g;if($.response_type==="escalate"||$.escalation){const w=String(C?.ticket_id||"");return(!w||!a.has(w))&&g.appendChild(k(w,void 0,C?.human_available?"here":"email")),g}const _=$.run_ref||"";if(_){const w=e.createElement("div");w.className="sa-fin-rate";const I=y("sa-fin-rate-btn",q.thumb,"This answer helped"),Y=y("sa-fin-rate-btn sa-flip",q.thumb,"This answer did not help");w.append(I,Y),g.appendChild(w),I.setAttribute("aria-pressed","false"),Y.setAttribute("aria-pressed","false");const at=G=>{I.classList.toggle("on",G==="up"),Y.classList.toggle("on",G==="down"),I.setAttribute("aria-pressed",String(G==="up")),Y.setAttribute("aria-pressed",String(G==="down")),I.disabled=Y.disabled=!1};I.addEventListener("click",()=>{at("up"),g.querySelector(".sa-fin-note")?.remove(),n.rate(t,_,"up")}),Y.addEventListener("click",()=>{if(at("down"),n.rate(t,_,"down"),g.querySelector(".sa-fin-note"))return;const G=e.createElement("form");G.className="sa-fin-note",O(G,_t()),g.appendChild(G);const lt=G.querySelector("input");lt.focus(),G.addEventListener("submit",Qn=>{Qn.preventDefault();const ct=lt.value.trim();n.rate(t,_,"down",ct),G.replaceWith(v(ct))}),G.querySelector(".sa-fin-note-person")?.addEventListener("click",()=>{G.replaceWith(k("",void 0,"pending")),z(g)})})}const T=($.follow_up_question||"").trim(),M=($.message||"").trim(),W=T&&M&&T.replace(/\s+/g," ").toLowerCase()===M.replace(/\s+/g," ").toLowerCase();if(T&&!W){const w=e.createElement("button");w.type="button",w.className="sa-fin-followup",w.textContent=T,w.title="Ask this",w.addEventListener("click",()=>{w.remove(),f&&S(T,f,void 0)}),g.appendChild(w)}return g}async function z($){const g=f;if(!g)return;if(!n.hasConversation()){const M="Ask your question first — a person picks up from the conversation.";g.appendChild(h("sa-fin-msg-bot",M)),d(M);return}const C=$?.querySelector(".sa-fin-person"),_=[...a.values()].reverse().find(M=>g.contains(M));if(p||_){C?.remove(),_&&R(_);return}p=!0;const T=k("",void 0,"pending");C?C.replaceWith(T):g.appendChild(T),g.scrollTop=g.scrollHeight;try{const M=await n.requestPerson(t);if(!f)return;if(!M||!M.ticket_id){T.classList.remove("sa-fin-person"),T.textContent=Z,d(Z);return}const W=a.get(M.ticket_id);if(W&&g.contains(W)){T.remove(),R(W);return}T.replaceWith(k(M.ticket_id,M.message,M.human_available?"here":"email")),g.scrollTop=g.scrollHeight}finally{p=!1}}function R($){$.scrollIntoView?.({block:"nearest"}),$.querySelector("input")?.focus()}async function S($,g,C){if(!$||o)return;H=!0;const _=e.createElement("div");_.className="sa-fin-msg-user-wrap";const T=e.createElement("div");T.className="sa-fin-msg-user",T.textContent=$,_.appendChild(T),g.appendChild(_),await m($,g,C)}function L(){if(u)return;let $=!1;u=()=>{$=!0},(async()=>{if(!H&&f&&n.hasConversation())D(f);else for(const g of await n.catchUp(t)??[])N(g);$||(u=n.openReplyChannel(t,N,()=>!!e.defaultView))})()}function P(){u?.(),u=null}return{bubble:h,busy:()=>o,stop:b,requestPerson:()=>z(null),attach($){f=$},send:S,startLive:L,stopLive:P,hasConversation:()=>n.hasConversation(),reset(){if(o)return!1;const $=!!u;return P(),n.forget(),r.clear(),a.clear(),H=!0,f&&(f.textContent=""),$&&L(),!0}}}const je="sa_widget_privacy_seen";function Ge(e){const n=e.querySelector(".sa-fin-privacy");if(!n)return;const t=e.ownerDocument.defaultView?.localStorage;try{if(t?.getItem(je)){n.remove();return}}catch{}n.querySelector(".sa-fin-privacy-x")?.addEventListener("click",()=>{n.remove();try{t?.setItem(je,"1")}catch{}})}function Fe(e,n,t,i,s=1){const o=e.defaultView;if(!o)return;const c=[["t",0,1]];(s>1||!t)&&c.push(["l",-1,0],["tl",-1,1]),(s>1||t)&&c.push(["r",1,0],["tr",1,1]);for(const[a,p,u]of c){const f=e.createElement("div");f.className=`sa-rz ${a}`,f.setAttribute("aria-hidden","true"),n.appendChild(f),f.addEventListener("pointerdown",r=>{r.preventDefault(),f.setPointerCapture(r.pointerId);const l={x:r.screenX,y:r.screenY,w:o.innerWidth,h:o.innerHeight};n.classList.add("resizing"),n.style.cursor=o.getComputedStyle(f).cursor,f.onpointermove=d=>i(l.w+(d.screenX-l.x)*p*s,l.h+(l.y-d.screenY)*u),f.onpointerup=f.onlostpointercapture=()=>{f.onpointermove=f.onpointerup=f.onlostpointercapture=null,n.classList.remove("resizing"),n.style.cursor=""}})}}function Zt(e,n,t,i,s,o){const a=e.createElement("div");a.className="sa-fin-header",O(a,Tt(t.agentName));const p=()=>{i.stopLive(),s()};a.querySelector(".sa-close-btn")?.addEventListener("click",p),n.appendChild(a);const u=e.createElement("div");u.className="sa-fin-messages";const f=e.createElement("div"),r=()=>{t.greeting&&u.appendChild(i.bubble("sa-fin-msg-bot",t.greeting,void 0)),O(f,Mt(t)),u.appendChild(f)};r(),i.attach(u),i.startLive();const l=e.createElement("div");l.className="sa-fin-input-container",O(l,Dt(t)),Ge(l);const d=e.createElement("div");d.className="sa-fin-well",d.append(u,l);const h=e.createElement("div");h.className="sa-fin-footer-notice",O(h,Le(t)),n.append(d,h);const m=l.querySelector("input"),b=l.querySelector(".sa-fin-send-btn");o&&Fe(e,n,t.position==="bottom-left",o),h.querySelector(".sa-fin-person-link")?.addEventListener("click",()=>{f.remove(),i.requestPerson()});const y=x=>{!x||i.busy()||(f.remove(),i.send(x,u,void 0))};f.addEventListener("click",x=>{const k=x.target.closest(".sa-fin-suggestion");k&&y(k.textContent??"")}),a.querySelector(".sa-fin-new")?.addEventListener("click",()=>{i.reset()&&(r(),m.focus())}),m.addEventListener("input",()=>{const x=m.value.trim().length>0;b.classList.toggle("active",x),b.classList.toggle("inactive",!x),b.disabled=!x&&!i.busy()});const v=()=>{const x=m.value.trim();!x||i.busy()||(m.value="",b.className="sa-fin-send-btn inactive",b.disabled=!0,y(x))};return m.addEventListener("keydown",x=>{x.key==="Enter"&&!x.shiftKey&&(x.preventDefault(),v())}),b.addEventListener("click",()=>i.busy()?i.stop():v()),{element:n,close:p,resume:i.startLive,suspend:i.stopLive}}const Qt=8e3,en=new Set(["not-allowed","service-not-allowed","audio-capture","network","language-not-supported"]),Ue=(e,n)=>[e.trim(),n.trim()].filter(Boolean).join(" ");function tn(e,n,t,i,s){let o=!1,c=null,a="",p;const u=(l=!1)=>{if(!o)return;o=!1,clearTimeout(p),i(!1);const d=c;l?(c=null,d?.abort()):d?.stop()},f=()=>{clearTimeout(p),p=setTimeout(()=>u(),Qt)},r=()=>{const l=new e;c=l,l.lang=t,l.continuous=!0,l.interimResults=!0;let d="";l.onresult=h=>{c===l&&(d=Array.from(h.results).map(m=>m[0]?.transcript??"").join(" ").replace(/\s+/g," "),n.value=Ue(a,d).slice(0,2e3),s(),f())},l.onerror=h=>{en.has(h.error)&&u()},l.onend=()=>{if(c===l){if(a=Ue(a,d),o){r();return}c=null,n.focus()}};try{l.start()}catch{u(!0)}};return{toggle(){if(o){u();return}o=!0,a=n.value,i(!0),f(),r()},stop:u}}function nn(e,n,t,i,s,o,c){let a="collapsed";O(e,Lt(n)),Ge(e);const p=e.querySelector(".sa-sb-pill"),u=e.querySelector(".sa-sb-input"),f=e.querySelector(".sa-close-btn"),r=e.querySelector(".sa-fin-messages"),l=e.querySelector(".sa-sb-jump"),d=Array.from(e.querySelectorAll(".sa-sb-suggestion")),h=e.querySelector(".sa-sb-mic"),m=window,b=m.SpeechRecognition||m.webkitSpeechRecognition,y=h&&b?tn(b,u,document.documentElement.lang||"en-US",w=>h.classList.toggle("listening",w),()=>{z(),u.scrollTop=u.scrollHeight}):null,v=()=>{n.greeting&&r.appendChild(t.bubble("sa-fin-msg-bot",n.greeting))};v(),t.attach(r),c&&Fe(e.ownerDocument,e.querySelector(".sa-sb-card"),!1,c,2);let x=t.hasConversation();x&&u&&(u.placeholder=Ae);const k=w=>{x=!0,t.send(w,r,void 0)},E=()=>{const w=r.scrollHeight-r.scrollTop-r.clientHeight;l.classList.toggle("visible",w>48)};r.addEventListener("scroll",E),l.addEventListener("click",w=>{w.stopPropagation(),r.scrollTo({top:r.scrollHeight,behavior:"smooth"})});let A=!1,N=!0;const H=w=>{A=w,e.classList.toggle("greeting",w),o?.(a,w)};let D=0;const j=()=>{const w=D;return u.style.height="",a!=="collapsed"&&u.value&&(u.style.height=`${u.scrollHeight}px`),D=u.offsetHeight,p.classList.toggle("sa-sb-multi",D>40),D!==w},z=()=>{j()&&o?.(a,A)},R=w=>{a=w,A=!1,e.classList.remove("collapsed","greeting","primed","expanded"),e.classList.add(w),j(),o?.(w,!1)},S=()=>{N=!1,A&&H(!1)};N&&n.greeting&&H(!0),N&&setTimeout(()=>{N&&(N=!1,R(ce(n).length?"primed":"collapsed"))},3e3);const L=()=>{if(N=!1,a!=="expanded"){if(x){_(),u.focus();return}R("primed"),u.focus()}},P=3e4;let $=null;const g=()=>{$&&(clearTimeout($),$=null),t.startLive()},C=()=>{$&&clearTimeout($),$=setTimeout(()=>{$=null,t.stopLive()},P)},_=w=>{N=!1,a!=="expanded"&&(R("expanded"),g(),s?.()),w&&(y?.stop(!0),k(w))},T=()=>{N=!1,y?.stop(!0),R("collapsed"),x?C():t.stopLive(),u.blur(),x&&(u.placeholder=Ae),i()},M=()=>{const w=u.value.trim();return u.value="",z(),w};e.addEventListener("pointerdown",w=>{const I=w.target;if(!I.closest(".sa-sb-greet")){if(a!=="collapsed"&&!I.closest(".sa-sb-card, .sa-sb-suggestion, .sa-sb-pill")){T();return}if(a==="collapsed"&&!I.closest(".sa-sb-card, .sa-sb-suggestion")){if(A&&!I.closest(".sa-sb-pill")){S();return}L()}}}),e.querySelectorAll(".sa-fin-person-link").forEach(w=>w.addEventListener("click",I=>{I.preventDefault(),I.stopPropagation(),_(),t.requestPerson()})),p.addEventListener("click",L),e.querySelector(".sa-sb-greet")?.addEventListener("click",L),u.addEventListener("focus",L),u.addEventListener("input",z),h&&y?(h.addEventListener("click",w=>{w.stopPropagation(),L(),y.toggle()}),u.addEventListener("input",()=>y.stop(!0))):h?.remove();const W=()=>{if(t.busy())return;y?.stop(!0);const w=M();w?_(w):L()};p.addEventListener("submit",w=>{w.preventDefault(),W()}),p.querySelector(".sa-sb-submit")?.addEventListener("click",w=>{t.busy()&&(w.preventDefault(),t.stop())}),u.addEventListener("keydown",w=>{w.key==="Enter"&&!w.shiftKey&&(w.preventDefault(),W())});for(const w of d)w.addEventListener("click",I=>{I.preventDefault(),I.stopPropagation(),_((w.textContent||"").trim())});return f.addEventListener("click",w=>{w.stopPropagation(),T()}),e.querySelector(".sa-fin-new")?.addEventListener("click",()=>{t.reset()&&(x=!1,u.placeholder=n.placeholder,v(),E(),u.focus())}),{element:e,close:()=>{a!=="collapsed"?T():S()},resume:t.startLive,suspend:t.stopLive}}function sn(e,n,t,i,s,o,c){const a=t.layout==="search-bar",p=e.createElement("div");p.className=a?"sa-panel-searchbar collapsed":"sa-panel-fin";const u=Jt(e,n,t.agentId,f=>{p.querySelectorAll(".sa-fin-new").forEach(r=>{r.disabled=f}),p.querySelectorAll(".sa-fin-send-btn, .sa-sb-submit").forEach(r=>{r.classList.toggle("sa-stop",f),r.setAttribute("aria-label",f?"Stop":"Send"),r.disabled=!f&&r.classList.contains("inactive")})},t);return a?nn(p,t,u,i,s,o,c):Zt(e,p,t,u,i,c)}const on=/^((?!chrome|android).)*safari/i,rn='<svg><filter id="sa-widget-goo-f"><feGaussianBlur stdDeviation="5"/><feColorMatrix values="1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 18 -15" result="g"/><feComposite in="SourceGraphic" in2="g" operator="atop"/></filter></svg>';function an(e){return!on.test(e.navigator.userAgent)&&!e.matchMedia("(prefers-reduced-motion: reduce)").matches}const ln=e=>1-Math.exp(-8.38*e)*(Math.cos(6.283*e)+1.333*Math.sin(6.283*e)),cn=e=>e<.5?2*e*e:1-2*(1-e)**2;function dn(e,n,t,i,s){const o=[-9,-9,t+10,t+10,t/2+5],c=[-14,t+11,t+20,t+20,t/2+10],a=[-5,-5,i+10,s+10,27],[p,u,f]=n?[o,c,a]:[a,c,o],r=n?.25:.6,l=e<r,d=l?e/r:(e-r)/(1-r),h=e>=1?1:l||!n?cn(d):ln(d),m=l?p:u,b=l?u:f,y=m.map((N,H)=>N+(b[H]-N)*h),[v,x,k,E,A]=y;return{shape:y,clip:[s-(x+E-5),v+5,x+5,i-(v+k-5),A-5].map(N=>Math.max(0,N)),show:n?Math.min(1,Math.max(0,(e-.27)/.13)):Math.max(0,1-e/.2),twin:Math.min(1,(n?1-e:e)/.6)}}function un(e,n,t,i,s,o){const c=e.defaultView??window,a=e.createElement("div");a.id="sa-widget-goo";const p=n.offsetWidth,u=n.offsetHeight;a.style.width=`${p}px`,a.style.height=`${u}px`,O(a,`${rn}<div></div><div></div>`);const[f,r]=Array.from(a.querySelectorAll("div")),l=i.position==="bottom-left",d=(v,x)=>n.style.setProperty(v,x,"important"),h=()=>{for(const v of["clip-path","opacity","box-shadow"])n.style.removeProperty(v);t&&(t.style.opacity="")};let m=!1,b=0;const y=v=>{if(m)return;const x=b?Math.min(1,Math.max(0,(v-b)/(s?700:500))):0,k=dn(x,s,i.size,p,u),[E,A,N,H,D]=k.shape,[j,z,R,S,L]=k.clip;if(r.style.cssText=`${l?"left":"right"}:${E}px;bottom:${A}px;width:${N}px;height:${H}px;border-radius:${D}px`,f.style.transform=`scale(${k.twin})`,d("clip-path",`inset(${j}px ${l?S:z}px ${R}px ${l?z:S}px round ${L}px)`),d("opacity",`${k.show}`),t&&(t.style.opacity=`${1-k.show}`),i.panelSurface==="glass"&&(a.style.opacity=`${1-k.show}`),x<1){c.requestAnimationFrame(P=>{b||(b=c.performance.now()),y(P)});return}h(),a.style.opacity="",a.classList.add("done"),setTimeout(()=>a.remove(),300),o()&&t&&(t.style.display="none")};return t&&!s&&(t.style.display=""),d("box-shadow","none"),e.body.appendChild(a),y(0),()=>{m=!0,h(),a.remove()}}function pn(e,n,t){const i=e.defaultView??window,s=e.createElement("div");s.id="sa-widget-glass",e.body.appendChild(s);const o=()=>{const a=n.getBoundingClientRect(),p=[["left",a.left+t.offsetLeft],["top",a.top+t.offsetTop],["width",t.offsetWidth],["height",t.offsetHeight]];for(const[u,f]of p)s.style.setProperty(u,`${f}px`,"important")},c=new(t.ownerDocument.defaultView??i).ResizeObserver(o);return c.observe(t),i.addEventListener("resize",o),{show(a){o(),s.classList.toggle("open",a)},remove(){c.disconnect(),i.removeEventListener("resize",o),s.remove()}}}function fn(e,n){const t=`fill="none" stroke="${n}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"`;switch(e){case"chat":return`<svg viewBox="0 0 24 24" ${t}><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`;case"smiley":return`<svg viewBox="0 0 24 24" ${t}><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>`;case"arrow-up":return`<svg viewBox="0 0 24 24" ${t}><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;case"grid":return`<svg viewBox="0 0 24 24" ${t}><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>`;case"lines":return`<svg viewBox="0 0 24 24" fill="${n}"><rect x="5" y="4" width="14" height="1.5" rx="0.5"/><rect x="5" y="8" width="14" height="1.5" rx="0.5"/><rect x="5" y="12" width="14" height="1.5" rx="0.5"/><rect x="5" y="16" width="14" height="1.5" rx="0.5"/><rect x="5" y="20" width="14" height="1.5" rx="0.5"/></svg>`;default:return""}}function Ye(){return typeof window.matchMedia=="function"?window.matchMedia("(prefers-reduced-motion: reduce)"):null}const he=["M50 18C67.7 18 82 32.3 82 50C82 67.7 67.7 82 50 82C32.3 82 18 67.7 18 50C18 32.3 32.3 18 50 18Z","M50 16C68.8 16 80.5 33.2 80.5 50C80.5 66.8 67.1 81 50 81C32.9 81 16.5 68.5 16.5 50C16.5 31.5 31.2 16 50 16Z","M50 19.5C66.8 19.5 83.5 31.5 83.5 50C83.5 68.5 68.8 84 50 84C31.2 84 19 67.1 19 50C19 32.9 33.2 19.5 50 19.5Z","M50 17C68.2 17 82.5 32.1 82.5 50C82.5 67.9 66.8 80.5 50 80.5C33.2 80.5 17 68.2 17 50C17 31.8 31.8 17 50 17Z"],Ve='<animate attributeName="ry" dur="7s" repeatCount="indefinite" keyTimes="0;0.93;0.955;0.98;1" values="7.5;7.5;0.6;7.5;7.5" calcMode="linear"/>';function hn(e){const n=`<animate attributeName="d" dur="14s" repeatCount="indefinite" calcMode="spline" keyTimes="0;0.25;0.5;0.75;1" keySplines="0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1" values="${he.join(";")};${he[0]}"/>`;return`
<div id="sa-widget-bubble-inner">
<svg id="sa-widget-blob-svg" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<defs>
<radialGradient id="sa-blob-grad" cx="50%" cy="38%" r="60%" fx="42%" fy="30%">
<stop offset="0%" stop-color="${e.color2}"/>
<stop offset="55%" stop-color="${e.color1}"/>
<stop offset="100%" stop-color="${e.color1}" stop-opacity="0.88"/>
</radialGradient>
<filter id="sa-blob-soften" x="-20%" y="-20%" width="140%" height="140%">
<feGaussianBlur in="SourceGraphic" stdDeviation="1.4"/>
</filter>
</defs>
<path id="sa-widget-blob-body" fill="url(#sa-blob-grad)" filter="url(#sa-blob-soften)"
d="${he[0]}">${n}</path>
<g id="sa-widget-blob-face">
<ellipse class="sa-blob-eye" cx="41" cy="47" rx="5.5" ry="7.5" fill="#fff">${Ve}</ellipse>
<ellipse class="sa-blob-eye" cx="59" cy="47" rx="5.5" ry="7.5" fill="#fff">${Ve}</ellipse>
<path d="M43.5 61Q50 66.5 56.5 61" stroke="#fff" stroke-width="2.4"
stroke-linecap="round" fill="none" opacity="0.95"/>
</g>
</svg>
</div>
`}function gn(e){const n=e.querySelector("#sa-widget-blob-svg");if(!n?.pauseAnimations)return;const t=s=>{s?(n.setCurrentTime(0),n.pauseAnimations()):n.unpauseAnimations()},i=Ye();t(i?.matches===!0),i?.addEventListener?.("change",s=>t(s.matches))}function mn(e,n){const t=e.defaultView??window,i=n.querySelector("#sa-widget-blob-face");if(!i)return;const s=3.5,o=m=>Math.max(-s,Math.min(s,m)),c=(m,b)=>i.setAttribute("transform",`translate(${o(m).toFixed(2)}, ${o(b).toFixed(2)})`),a=Ye(),p=()=>a?.matches===!0;if(!("ontouchstart"in t||t.navigator.maxTouchPoints>0)){e.addEventListener("mousemove",m=>{if(p())return;const b=n.getBoundingClientRect(),y=(m.clientX-(b.left+b.width/2))/(t.innerWidth/2),v=(m.clientY-(b.top+b.height/2))/(t.innerHeight/2);c(y*s,v*s)});return}let f=Math.random()*Math.PI*2,r=Math.random()*Math.PI*2,l=!1;const d=()=>{if(p()){l=!1;return}f+=.008,r+=.006,c(Math.sin(f)*s*.7+Math.sin(f*2.3)*s*.3,Math.cos(r)*s*.5+Math.sin(r*1.7)*s*.2),t.requestAnimationFrame(d)},h=()=>{l||p()||(l=!0,t.requestAnimationFrame(d))};h(),a?.addEventListener?.("change",h)}const Ke="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",Q="ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace";function bn(e){return`
.sa-fin-work,.sa-fin-trail{font:12px/18px ${Q};letter-spacing:0;color:${e.textMuted};}
.sa-fin-work{max-width:100%;margin-left:6px;animation:sa-in 0.2s ease-out;}
.sa-fin-working{display:flex;align-items:center;min-width:0;max-width:100%;}
.sa-fin-working span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.sa-fin-working span:last-child{flex-shrink:0;white-space:pre;}
.sa-fin-msg-bot-wrap > .sa-fin-work,.sa-fin-trail{margin-top:8px;}
.sa-mx{display:grid;grid-template-columns:repeat(3,3px);gap:2px;flex-shrink:0;margin-right:8px;}
.sa-mx i{width:3px;height:3px;border-radius:50%;background:currentColor;opacity:0.2;animation:sa-mx 1.2s ease-in-out infinite;}
.sa-mx i:nth-child(2),.sa-mx i:nth-child(4){animation-delay:0.12s;}
.sa-mx i:nth-child(3),.sa-mx i:nth-child(5),.sa-mx i:nth-child(7){animation-delay:0.24s;}
.sa-mx i:nth-child(6),.sa-mx i:nth-child(8){animation-delay:0.36s;}
.sa-mx i:nth-child(9){animation-delay:0.48s;}
@keyframes sa-mx{30%{opacity:1;} 60%{opacity:0.2;}}
@keyframes sa-pulse{50%{opacity:0.4;}}
.sa-fin-trail{display:flex;flex-direction:column;align-items:flex-start;gap:2px;max-width:100%;margin-left:6px;}
.sa-fin-trail summary{list-style:none;cursor:pointer;border-radius:4px;transition:color 0.15s;}
.sa-fin-trail summary::-webkit-details-marker{display:none;}
.sa-fin-trail summary::after{content:'\\25B8';display:inline-block;margin-left:6px;transition:transform 0.15s ease-out;}
.sa-fin-trail [open] > summary::after{transform:rotate(90deg);}
.sa-fin-trail summary:hover,.sa-fin-trail [open] > summary{color:${e.textStrong};}
.sa-fin-trail summary:focus-visible,.sa-fin-trail a:focus-visible{outline:2px solid ${e.focusRing};outline-offset:2px;}
.sa-tree{list-style:none;margin:2px 0 4px 4px;padding-left:10px;border-left:1px solid ${e.border};border-color:color-mix(in srgb,currentColor 22%,transparent);}
.sa-tree li{display:flex;gap:7px;padding:1px 0;overflow-wrap:anywhere;animation:sa-in 0.2s ease-out;}
.sa-tree svg{flex-shrink:0;width:12px;height:12px;margin-top:3px;fill:none;stroke:currentColor;stroke-width:1.3;stroke-linecap:round;stroke-linejoin:round;opacity:0.75;}
.sa-tree .sa-check svg{stroke:${e.prompt};opacity:1;}
.sa-tree .sa-error{color:${e.textStrong};}
.sa-fin-trail a{color:${e.text};text-decoration:underline;text-underline-offset:2px;text-decoration-color:${e.borderStrong};}
.sa-fin-trail a:hover{color:${e.textStrong};text-decoration-color:currentColor;}
@media (prefers-reduced-motion:reduce){
.sa-mx{animation:sa-pulse 2.4s ease-in-out infinite !important;}
.sa-mx i{opacity:0.45;}
}
`}function xn(e){return`
.sa-fin-messages{
flex:1;overflow-y:auto;overscroll-behavior:contain;
display:flex;flex-direction:column;gap:12px;
padding:16px 10px 12px 14px;margin-right:2px;
scrollbar-width:thin;scrollbar-color:${e.scrollThumb} transparent;
}
.sa-fin-messages::-webkit-scrollbar{width:4px;}
.sa-fin-messages::-webkit-scrollbar-thumb{background:${e.scrollThumb};border-radius:4px;}
.sa-fin-msg-bot-wrap{display:flex;flex-direction:column;align-items:flex-start;}
.sa-fin-msg-bot{
max-width:88%;padding:9px 14px;border-radius:18px 18px 18px 6px;
background:${e.raised};color:${e.text};overflow-wrap:anywhere;animation:sa-in 0.2s ease-out;
}
.sa-fin-msg-bot:has(.sa-md-table){max-width:100%;}
.sa-fin-msg-meta{font-size:11px;color:${e.textFaint};margin:4px 0 0 6px;}
.sa-fin-msg-bot p{margin-bottom:8px;}
.sa-fin-msg-bot > :last-child{margin-bottom:0;}
.sa-fin-msg-bot h3,.sa-fin-msg-bot h4{font-size:14px;font-weight:600;line-height:1.35;color:${e.textStrong};margin:16px 0 4px;}
.sa-fin-msg-bot h3{font-size:15px;letter-spacing:-0.012em;}
.sa-fin-msg-bot > :first-child{margin-top:0;}
.sa-fin-msg-bot ul,.sa-fin-msg-bot ol{margin:4px 0 8px;padding-left:20px;}
.sa-fin-msg-bot li{margin:4px 0;padding-left:2px;}
.sa-fin-msg-bot li > ul,.sa-fin-msg-bot li > ol{margin:4px 0 0;}
.sa-fin-msg-bot li::marker{color:${e.textFaint};}
.sa-fin-msg-bot strong{font-weight:600;color:${e.textStrong};}
.sa-fin-msg-bot code{
font:12.5px ${Q};
background:${e.hoverWash};padding:1px 5px;border-radius:5px;white-space:nowrap;
}
.sa-fin-msg-bot a{color:${e.textStrong};text-decoration:underline;text-underline-offset:2px;text-decoration-color:${e.borderStrong};}
.sa-fin-msg-bot a:hover{text-decoration-color:currentColor;}
.sa-md-table{margin:8px 0 12px;overflow-x:auto;border:1px solid ${e.border};border-radius:10px;}
.sa-md-table table{border-collapse:collapse;width:100%;font-size:13px;color:inherit;}
.sa-md-table th,.sa-md-table td{padding:8px 12px;text-align:left;vertical-align:top;border-top:1px solid ${e.borderSubtle};}
.sa-md-table th{font-weight:600;color:${e.textStrong};background:${e.hoverWash};border:0;white-space:nowrap;}
.sa-md-table .sa-num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;}
.sa-md-table td.sa-num{color:${e.textStrong};}
.sa-fin-msg-user-wrap{display:flex;justify-content:flex-end;}
.sa-fin-msg-user{
max-width:85%;padding:9px 14px;border-radius:18px 18px 6px 18px;
background:${e.ink};color:${e.onInk};
white-space:pre-line;overflow-wrap:anywhere;animation:sa-in 0.2s ease-out;
}
.sa-fin-suggestions{display:flex;flex-direction:column;align-items:flex-start;gap:8px;margin-top:-4px;order:1;}
.sa-fin-suggestions:empty{display:none;}
.sa-fin-suggestion,.sa-fin-followup{
font-size:13px;line-height:1.35;text-align:left;color:${e.text};max-width:100%;
border:1px solid ${e.border};border-radius:999px;padding:6px 12px;
transition:background-color 0.15s,border-color 0.15s;
}
.sa-fin-suggestion:hover,.sa-fin-followup:hover{background:${e.hoverWash};border-color:${e.borderStrong};}
.sa-fin-followup::before{content:'\\2192\\00a0';color:${e.textFaint};}
.sa-fin-actions{display:flex;flex-direction:column;align-items:flex-start;gap:8px;margin-top:-6px;}
.sa-fin-rate{display:flex;gap:2px;margin-left:-2px;transition:opacity 0.15s;}
.sa-fin-rate-btn{
width:28px;height:28px;border-radius:8px;color:${e.textFaint};
display:flex;align-items:center;justify-content:center;
transition:color 0.15s,background-color 0.15s;
}
.sa-fin-rate-btn:hover,.sa-fin-rate-btn.on{color:${e.textStrong};background:${e.hoverWash};}
.sa-flip svg{transform:rotate(180deg);}
.sa-fin-actions:not(:last-child) .sa-fin-rate{opacity:0.4;}
.sa-fin-msg-bot-wrap:hover + .sa-fin-actions .sa-fin-rate,
.sa-fin-actions:hover .sa-fin-rate,
.sa-fin-actions .sa-fin-rate:focus-within{opacity:1;}
.sa-fin-note{display:flex;flex-direction:column;gap:8px;width:100%;}
.sa-fin-note input,.sa-fin-card-form input{
width:100%;font-size:13px;color:${e.textStrong};background:${e.field};
border:1px solid ${e.border};border-radius:999px;padding:8px 14px;outline:none;
transition:border-color 0.15s;
}
.sa-fin-note input:focus,.sa-fin-card-form input:focus{border-color:${e.borderStrong};}
.sa-fin-note-row,.sa-fin-offer-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;}
.sa-fin-note-send,.sa-fin-card-form button,.sa-fin-offer-yes{
font-size:12.5px;font-weight:500;color:${e.onInk};background:${e.ink};
border-radius:999px;padding:7px 14px;display:inline-flex;align-items:center;gap:6px;
transition:opacity 0.15s;
}
.sa-fin-offer-yes{color:${e.onSend};background:${e.send};box-shadow:inset 0 0 0 1px ${e.border};}
.sa-fin-note-send:hover,.sa-fin-card-form button:hover,.sa-fin-offer-yes:hover{opacity:0.88;}
.sa-fin-offer-yes:disabled{opacity:0.6;cursor:default;}
.sa-fin-note-person,.sa-fin-offer-no{
font-size:12.5px;color:${e.textMuted};padding:7px 10px;border-radius:999px;
display:inline-flex;align-items:center;gap:6px;transition:color 0.15s,background-color 0.15s;
}
.sa-fin-note-person:hover,.sa-fin-offer-no:hover{color:${e.textStrong};background:${e.hoverWash};}
.sa-fin-card{
width:100%;padding:12px 14px;border-radius:12px;border:1px solid ${e.border};
font-size:13px;animation:sa-in 0.2s ease-out;
}
.sa-fin-offer{border:0;padding:0;}
.sa-fin-card-title{display:flex;align-items:center;gap:6px;font-weight:600;color:${e.textStrong};margin-bottom:4px;}
.sa-fin-card-line{color:${e.textMuted};}
.sa-fin-card-form{display:flex;gap:8px;margin-top:12px;}
.sa-fin-msg-draft{color:${e.textMuted};}
.sa-fin-msg-draft > :last-child::after{
content:'';display:inline-block;width:2px;height:1em;margin-left:2px;
vertical-align:-0.15em;background:currentColor;border-radius:1px;
animation:sa-caret 1s steps(2,end) infinite;
}
`}const Xe="blur(24px) saturate(180%)",wn={light:{frame:"rgba(250,250,251,0.58)",edge:"rgba(255,255,255,0.65)",well:"rgba(255,255,255,0.42)",bubble:"rgba(255,255,255,0.66)"},dark:{frame:"rgba(22,22,26,0.55)",edge:"rgba(255,255,255,0.12)",well:"rgba(8,8,10,0.28)",bubble:"rgba(255,255,255,0.09)"}};function yn(e){const n=wn[e];return`
    .sa-panel-fin, .sa-sb-card { background: ${n.frame}; border-color: ${n.edge}; }
    .sa-fin-well { background: ${n.well}; border-color: ${n.edge}; }
    .sa-fin-msg-bot, .sa-fin-privacy { background: ${n.bubble}; }
    .sa-fin-work, .sa-fin-trail { color: inherit; }
  `}function vn(){return`
    #sa-widget-iframe:not(.search-bar-mode), #sa-widget-glass {
      -webkit-backdrop-filter: ${Xe}; backdrop-filter: ${Xe};
    }
    #sa-widget-glass {
      position: fixed; z-index: 2147483646; margin: 0; padding: 0; border: 0;
      border-radius: 22px; pointer-events: none;
      opacity: 0; visibility: hidden; transform-origin: 50% 100%; transform: translateY(8px) scale(0.98);
      transition: opacity 0.2s ease, transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1), visibility 0s 0.3s;
    }
    #sa-widget-glass.open { opacity: 1; visibility: visible; transform: none; transition-delay: 0.06s, 0s, 0s; }
  `}const $n={surface:"#090a0f",surfaceAlt:"#131316",frame:"#131316",well:"#0b0b0e",raised:"#1f1f23",chip:"#1c1c20",chipHover:"#27272c",field:"#18181b",border:"rgba(255,255,255,0.09)",borderSubtle:"rgba(255,255,255,0.06)",borderStrong:"rgba(255,255,255,0.22)",text:"#e4e4e7",textStrong:"#fafafa",textMuted:"#a1a1aa",textFaint:"#76767f",chipShadow:"0 1px 2px rgba(0,0,0,0.3), 0 6px 16px rgba(0,0,0,0.3)",hoverWash:"rgba(255,255,255,0.07)",focusRing:"rgba(255,255,255,0.55)",scrollThumb:"rgba(255,255,255,0.15)",prompt:"#56c271",ink:"#f4f4f5",onInk:"#0b0c10"},kn={surface:"#ffffff",surfaceAlt:"#ffffff",frame:"#f4f4f5",well:"#ffffff",raised:"#f4f4f5",chip:"#ffffff",chipHover:"#f4f4f5",field:"#ffffff",border:"rgba(0,0,0,0.08)",borderSubtle:"rgba(0,0,0,0.06)",borderStrong:"rgba(0,0,0,0.2)",text:"#27272a",textStrong:"#09090b",textMuted:"#6b6b74",textFaint:"#8e8e98",chipShadow:"0 1px 2px rgba(0,0,0,0.05), 0 4px 12px rgba(0,0,0,0.07)",hoverWash:"rgba(0,0,0,0.05)",focusRing:"rgba(0,0,0,0.45)",scrollThumb:"rgba(0,0,0,0.15)",prompt:"#1a7f37",ink:"#18181b",onInk:"#fafafa"};function Sn(e){const n=e.trim().replace(/^#/,""),t=n.length===3?n.split("").map(s=>s+s).join(""):n;if(!/^[0-9a-f]{6}$/i.test(t))return .2;const i=s=>{const o=parseInt(t.slice(s,s+2),16)/255;return o<=.03928?o/12.92:((o+.055)/1.055)**2.4};return .2126*i(0)+.7152*i(2)+.0722*i(4)}function Je(e){return Sn(e)>.3?"#0f1115":"#ffffff"}function En(e,n){const t=(s,o)=>parseInt(s.slice(1+o*2,3+o*2),16);return`#${[0,1,2].map(s=>Math.round((t(e,s)+t(n,s))/2)).map(s=>s.toString(16).padStart(2,"0")).join("")}`}function ge(e){const n=e.theme==="dark"?$n:kn,t=e.color2??e.color1,i=t.toLowerCase()!==e.color1.toLowerCase();return{...n,theme:e.theme,accent:e.color1,onAccent:Je(i?En(e.color1,t):e.color1),accentBlend:i?`linear-gradient(135deg, ${e.color1}, ${t})`:e.color1,accentSoft:Cn(e.color1,e.theme==="dark"?.22:.16),send:t,onSend:Je(t)}}function Cn(e,n){const t=/^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(e.trim());if(!t)return`rgba(127,127,127,${n})`;let i=t[1];i.length===3&&(i=i.split("").map(a=>a+a).join(""));const[s,o,c]=[0,2,4].map(a=>parseInt(i.slice(a,a+2),16));return`rgba(${s},${o},${c},${n})`}function Ze(e,n,t){return`
    ${e} {
      width: 32px; height: 32px; border-radius: 50%; flex-shrink: 0;
      display: flex; align-items: center; justify-content: center;
      color: ${t.onSend}; background: ${t.send}; box-shadow: inset 0 0 0 1px ${t.border};
      transition: background-color 0.15s, color 0.15s, opacity 0.15s;
    }
    ${e}:hover { opacity: 0.88; }
    ${n}:not(.sa-stop) { background: ${t.raised}; color: ${t.textFaint}; box-shadow: none; opacity: 1; cursor: default; }
  `}function An(e,n,t){return`
.sa-panel-searchbar{
height:100%;color:${e.text};
overflow:hidden;display:flex;flex-direction:column;
justify-content:flex-end;position:relative;
}
.sa-sb-card{
transform-origin:50% 100%;
transition:opacity 0.2s ease,transform 0.3s cubic-bezier(0.2,0.8,0.2,1),visibility 0s;
}
.collapsed .sa-sb-card,.primed .sa-sb-card{
opacity:0;visibility:hidden;pointer-events:none;
position:absolute;left:0;right:0;top:0;bottom:${t.barHeight+12}px;
transform:translateY(8px) scale(0.98);
transition-delay:0s,0s,0.3s;
}
.collapsed .sa-sb-suggestions,.expanded .sa-sb-suggestions{display:none !important;}
.expanded .sa-sb-card{opacity:1;visibility:visible;transform:none;transition-delay:0.06s,0s,0s;}
.expanded{padding:18px 18px 18px;}
.collapsed,.primed{padding:24px;}
.sa-sb-greet{display:none;align-self:flex-end;flex-shrink:0;margin:0 4px 12px;cursor:pointer;}
.greeting .sa-sb-greet{display:block;}
.sa-sb-suggestions{
display:flex;flex-direction:column;align-items:flex-end;
gap:8px;padding:0 4px 12px;flex-shrink:0;
}
.sa-sb-suggestion,.sa-sb-greet{
max-width:100%;padding:7px 14px;border-radius:999px;
background:${e.chip};color:${e.textStrong};
border:1px solid ${e.border};box-shadow:${e.chipShadow};
font-size:13px;font-weight:500;text-align:left;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
transition:background-color 0.15s;
animation:sa-chip 0.24s cubic-bezier(0.2,0.8,0.2,1) backwards;
}
.sa-sb-suggestion:hover{background:${e.chipHover};}
.sa-sb-suggestion:nth-last-child(2){animation-delay:0.05s;}
.sa-sb-suggestion:nth-last-child(3){animation-delay:0.1s;}
@keyframes sa-chip{from{opacity:0;transform:translateY(8px);}}
.sa-sb-foot{flex-shrink:0;text-align:center;font-size:11px;line-height:1.4;padding:7px 16px 8px;color:${n.textMuted};}
.sa-sb-pill{
width:100%;min-height:${t.barHeight}px;flex-shrink:0;
padding:${(t.barHeight-35)/2}px ${(t.barHeight-35)/2}px ${(t.barHeight-35)/2}px 20px;
display:flex;align-items:center;gap:8px;cursor:pointer;
background:${e.surface};border:1px solid ${e.accent};border-top:1.5px solid ${e.accent};border-radius:${Math.round(t.barHeight/2)+1}px;
box-shadow:0 1px 2px rgba(0,0,0,0.06),0 6px 20px -4px rgba(0,0,0,0.16);
}
.primed .sa-sb-input,.expanded .sa-sb-input{cursor:text;font-size:15px;line-height:20px;}
.sa-sb-tool{
width:32px;height:32px;border-radius:50%;color:${e.textMuted};
display:flex;align-items:center;justify-content:center;
transition:background-color 0.15s,color 0.15s;
}
.sa-sb-tool:hover{background:${e.hoverWash};color:${e.textStrong};}
.sa-sb-mic.listening{color:#e5484d;animation:sa-pulse 1.2s ease-in-out infinite;}
@keyframes sa-pulse{50%{opacity:0.45;}}
.sa-sb-input{
flex:1;min-width:0;background:none;border:0;outline:none;resize:none;
font-size:14px;line-height:1.35;font-weight:500;color:${e.textStrong};
padding:8px 0 4px;max-height:112px;cursor:pointer;
overflow:auto;scrollbar-width:none;
mask-image:linear-gradient(transparent 7px,#000 10px calc(100% - 4px),transparent);
}
.sa-sb-input::-webkit-scrollbar{display:none;}
.sa-sb-input::placeholder{color:${e.textFaint};}
.sa-sb-pill :focus-visible,.sa-sb-suggestion:focus-visible{outline-color:${e.focusRing};}
${Ze(".sa-sb-submit",".sa-panel-searchbar.expanded .sa-sb-input:placeholder-shown + .sa-sb-actions .sa-sb-submit",e)}
.sa-sb-actions{display:flex;align-items:center;gap:4px;flex-shrink:0;}
.sa-sb-multi .sa-sb-actions{align-self:flex-end;}
.sa-sb-pill .sa-fin-prompt{margin-top:3px;color:${e.prompt};}
.sa-sb-multi .sa-fin-prompt{align-self:flex-start;margin-top:10px;}
.sa-sb-card{
flex:1;min-height:0;margin-bottom:8px;padding:0 6px;
display:flex;flex-direction:column;position:relative;overflow:hidden;
background:${n.frame};color:${n.text};
border:1px solid ${n.border};border-radius:22px;
box-shadow:0 0 0 1px rgba(0,0,0,0.04);
}
.sa-sb-jump{
position:absolute;left:50%;bottom:44px;transform:translate(-50%,8px);
width:32px;height:32px;border-radius:50%;border:1px solid ${n.border};
background:${n.surfaceAlt};color:${n.textStrong};
display:flex;align-items:center;justify-content:center;
box-shadow:${n.chipShadow};opacity:0;pointer-events:none;
transition:opacity 0.18s,transform 0.18s,background-color 0.15s;
}
.sa-sb-jump.visible{opacity:1;pointer-events:auto;transform:translateX(-50%);}
.sa-sb-jump:hover{background:${n.raised};}
`}function Ln(e){const n=ge(e),t=ge({...e,theme:e.barTheme??e.theme});return`
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0;}
.sa-sr{position:fixed;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;}
body{
font:14px/1.5 ${Ke};letter-spacing:-0.006em;
background:transparent;overflow:hidden;
-webkit-font-smoothing:antialiased;
}
button,input,textarea{font:inherit;color:inherit;letter-spacing:inherit;}
button{background:none;border:0;cursor:pointer;}
button:focus-visible{outline:2px solid ${n.focusRing};outline-offset:1px;}
.sa-panel-fin{
height:100%;display:flex;flex-direction:column;position:relative;overflow:hidden;
background:${n.frame};color:${n.text};
border:1px solid ${n.border};border-radius:22px;
padding:0 6px 6px;
}
.sa-rz{position:absolute;z-index:3;top:0;left:0;width:6px;height:100%;cursor:ew-resize;touch-action:none;}
.sa-rz.r,.sa-rz.tr{left:auto;right:0;}
.sa-rz.t{width:100%;height:6px;cursor:ns-resize;}
.sa-rz.tl,.sa-rz.tr{width:14px;height:14px;cursor:nwse-resize;}
.sa-rz.tr{cursor:nesw-resize;}
.resizing{user-select:none;}
.resizing *{cursor:inherit;}
${An(t,n,e)}
${Tn(n)}
${e.panelSurface==="glass"?yn(e.theme):""}
@keyframes sa-in{from{opacity:0;transform:translateY(4px);}}
@keyframes sa-caret{50%{opacity:0;}}
@media (prefers-reduced-motion:reduce){
*{animation:none !important;transition:none !important;}
}
`}function Tn(e){return`
.sa-fin-header{display:flex;align-items:center;gap:12px;flex-shrink:0;padding:6px 2px 6px 10px;}
.sa-fin-header-left{display:flex;min-width:0;flex:1;font:13px/1.2 ${Q};letter-spacing:0;}
.sa-fin-title{display:flex;align-items:center;gap:8px;min-width:0;padding:9px 0;color:${e.textStrong};}
.sa-fin-name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.sa-fin-dot{
width:7px;height:7px;border-radius:50%;flex-shrink:0;background:#22c55e;
animation:sa-blink 1.6s ease-in-out infinite;
}
@keyframes sa-blink{50%{opacity:0.25;}}
.sa-fin-header-right{display:flex;gap:2px;}
.sa-fin-icon-btn{
width:32px;height:32px;border-radius:8px;color:${e.textMuted};
display:flex;align-items:center;justify-content:center;
transition:color 0.15s,background-color 0.15s,opacity 0.15s;
}
.sa-fin-icon-btn:hover{color:${e.textStrong};background:${e.hoverWash};}
.sa-fin-icon-btn:disabled{opacity:0.35;pointer-events:none;}
.sa-fin-well{
flex:1;min-height:0;display:flex;flex-direction:column;position:relative;overflow:hidden;
background:${e.well};border:1px solid ${e.borderSubtle};border-radius:16px;
}
${xn(e)}
${bn(e)}
.sa-fin-input-container{padding:4px 8px 8px;flex-shrink:0;}
.sa-fin-input-pill{
display:flex;align-items:center;gap:10px;min-height:44px;padding:0 3px 0 14px;
border:1px solid ${e.borderStrong};border-radius:999px;transition:border-color 0.15s;
}
.sa-fin-input-pill:focus-within{border-color:${e.accent};}
.sa-fin-prompt{color:${e.prompt};font:600 15px/1 ${Q};opacity:0.75;transition:opacity 0.15s;}
.sa-fin-input-pill:focus-within .sa-fin-prompt,.sa-sb-pill:focus-within .sa-fin-prompt{opacity:1;}
.sa-fin-input-pill input{
flex:1;min-width:0;background:none;border:0;outline:none;
font:13.5px/1.4 ${Q};letter-spacing:0;color:${e.textStrong};padding:8px 0;
}
.sa-fin-input-pill input::placeholder{color:${e.textFaint};}
${Ze(".sa-fin-send-btn",".sa-fin-send-btn.inactive",e)}
.sa-fin-send-btn{width:36px;height:36px;}
.sa-stop svg{display:none;}
.sa-stop::before{content:'';width:10px;height:10px;border-radius:2px;background:currentColor;}
.sa-fin-footer-notice{flex-shrink:0;text-align:center;font-size:11px;line-height:1.4;color:${e.textMuted};padding:7px 8px 1px;}
.sa-fin-privacy{
display:flex;align-items:flex-start;gap:6px;margin:0 6px 6px 0;padding:7px 6px 7px 12px;
border-radius:12px;background:${e.raised};color:${e.textMuted};
font-size:12px;line-height:1.45;animation:sa-in 0.2s ease-out;
}
.sa-fin-well > .sa-fin-privacy{margin:0 12px 10px;}
.sa-fin-privacy p{flex:1;padding-top:1px;}
.sa-fin-privacy a{
color:${e.textStrong};text-decoration:underline;text-underline-offset:2px;
text-decoration-color:${e.borderStrong};white-space:nowrap;
}
.sa-fin-privacy a:hover{text-decoration-color:currentColor;}
.sa-fin-privacy-x{
width:22px;height:22px;border-radius:6px;flex-shrink:0;color:${e.textFaint};
display:flex;align-items:center;justify-content:center;transition:color 0.15s,background-color 0.15s;
}
.sa-fin-privacy-x:hover{color:${e.textStrong};background:${e.hoverWash};}
.sa-fin-privacy-x svg{width:13px;height:13px;}
.sa-fin-person-link{
margin-left:2px;text-decoration:underline;text-underline-offset:2px;
text-decoration-color:color-mix(in srgb,currentColor 40%,transparent);transition:color 0.15s;
}
.sa-fin-person-link:hover{color:${e.textStrong};text-decoration-color:currentColor;}
.sa-powered{display:inline-block;margin-left:6px;font-weight:500;}
.sa-powered::after{content:'\\00a0\\00b7';font-weight:400;}
`}function Mn(e,n,t){const i=e.size;return`
#sa-widget-goo{
position:fixed;${t}
z-index:2147483646;pointer-events:none;
filter:url(#sa-widget-goo-f) drop-shadow(0 8px 20px rgba(0,0,0,0.16));
}
#sa-widget-goo.done{opacity:0;transition:opacity 0.25s;}
#sa-widget-goo svg{position:absolute;width:0;height:0;}
#sa-widget-goo div{
position:absolute;${e.position==="bottom-left"?"left":"right"}:-9px;bottom:-9px;margin:0;
width:${i+10}px;height:${i+10}px;border-radius:50%;background:${n.frame};
}
`}const Qe="circle(50% at 50% 50%)",_n={aurora:"linear-gradient(135deg,#a78bfa 0%,#60a5fa 30%,#34d399 60%,#a78bfa 100%)",sunset:"linear-gradient(135deg,#f97316 0%,#ec4899 50%,#8b5cf6 100%)",ocean:"linear-gradient(135deg,#0ea5e9 0%,#6366f1 50%,#8b5cf6 100%)",neon:"linear-gradient(135deg,#22d3ee 0%,#a855f7 50%,#f43f5e 100%)",candy:"linear-gradient(135deg,#f472b6 0%,#c084fc 50%,#818cf8 100%)",emerald:"linear-gradient(135deg,#10b981 0%,#059669 50%,#047857 100%)",midnight:"linear-gradient(135deg,#1e1b4b 0%,#312e81 50%,#4338ca 100%)",fire:"linear-gradient(135deg,#ef4444 0%,#f97316 50%,#eab308 100%)",frost:"linear-gradient(135deg,#e0f2fe 0%,#bae6fd 30%,#93c5fd 60%,#bfdbfe 100%)"};function Nn(e){switch(e.style){case"solid":return`background:${e.color1};`;case"glass":return`background:${e.color1}44;backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border:1px solid ${e.color1}55;`;case"liquid-glass":return`
background:linear-gradient(135deg,rgba(255,255,255,0.15) 0%,rgba(255,255,255,0.05) 100%);
backdrop-filter:blur(24px) saturate(1.8);
-webkit-backdrop-filter:blur(24px) saturate(1.8);
border:1.5px solid rgba(255,255,255,0.25);
box-shadow:inset 0 1px 2px rgba(255,255,255,0.3),inset 0 -1px 2px rgba(0,0,0,0.05),0 8px 32px rgba(0,0,0,0.08);
`;case"blob":return"background:transparent;";default:return`background:${_n[e.style]||`linear-gradient(135deg,${e.color1},${e.color2})`};`}}function ee(e,n,t=0){return e==="bottom-left"?`bottom:${n+t}px;left:${n}px;right:auto;`:`bottom:${n+t}px;right:${n}px;left:auto;`}function et(e){return e.replace(/;/g," !important;")}function Hn(e){const n=e.style==="blob",t=e.style==="liquid-glass",i=ge(e),s=e.position==="bottom-left";return`
#sa-widget-bubble{
position:fixed;${ee(e.position,e.offset)}
width:${e.size}px;
height:${e.size}px;
z-index:2147483647;cursor:pointer;
transition:transform 0.2s cubic-bezier(0.2,0.8,0.2,1);
-webkit-tap-highlight-color:transparent;
${e.shadow&&!n?"filter:drop-shadow(0 1px 2px rgba(0,0,0,0.12)) drop-shadow(0 8px 20px rgba(0,0,0,0.14));":""}
${n?"animation:sa-blob-float 3s ease-in-out infinite;":""}
}
#sa-widget-bubble:hover{transform:scale(1.05);}
#sa-widget-bubble:active{transform:scale(0.96);}
#sa-widget-bubble:focus-visible{outline:2px solid ${e.color1};outline-offset:4px;}
${n?`
#sa-widget-bubble-inner{
width:100%;height:100%;
display:flex;align-items:center;justify-content:center;
position:relative;overflow:visible;background:transparent;
}
#sa-widget-blob-svg{
width:100%;height:100%;
filter:drop-shadow(0 8px 22px ${e.color1}4d) drop-shadow(0 2px 8px ${e.color1}33);
}
#sa-widget-blob-face{pointer-events:none;transition:transform 0.12s ease-out;}
@keyframes sa-blob-float{
0%,100%{transform:translateY(0);}
50%{transform:translateY(-5px);}
}
`:`
#sa-widget-bubble-inner{
width:100%;height:100%;
${t?"border-radius:50%;":`clip-path:${Qe};`}
${Nn(e)}
display:flex;align-items:center;justify-content:center;
position:relative;overflow:hidden;
}
`}
${t?`
@keyframes sa-glass-shimmer{
0%{transform:translateX(-100%) rotate(45deg);}
100%{transform:translateX(200%) rotate(45deg);}
}
#sa-widget-bubble-inner::before{
content:'';position:absolute;
width:40%;height:200%;
background:linear-gradient(90deg,transparent,rgba(255,255,255,0.15),transparent);
animation:sa-glass-shimmer 4s ease-in-out infinite;
pointer-events:none;z-index:1;
}
#sa-widget-bubble-inner::after{
content:'';position:absolute;inset:2px;border-radius:50%;
background:linear-gradient(135deg,rgba(255,255,255,0.12) 0%,transparent 50%);
pointer-events:none;z-index:1;
}
`:""}
${e.style==="noise"?`
#sa-widget-bubble-inner::after{
content:'';position:absolute;inset:0;
background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
opacity:0.12;mix-blend-mode:overlay;pointer-events:none;
}`:""}
#sa-widget-bubble-icon{
position:relative;z-index:2;
display:flex;align-items:center;justify-content:center;
}
#sa-widget-bubble-icon svg{
width:${Math.round(e.size*.42)}px;
height:${Math.round(e.size*.42)}px;
}
#sa-widget-greet{
position:fixed;${ee(e.position,e.offset,e.size+12)}
z-index:2147483646;box-sizing:border-box;margin:0;
max-width:min(320px,calc(100vw - ${e.offset*2+8}px));padding:7px 14px;border-radius:999px;
background:${i.chip};color:${i.textStrong};border:1px solid ${i.border};box-shadow:${i.chipShadow};
font:500 13px/1.5 ${Ke};letter-spacing:-0.006em;text-align:left;cursor:pointer;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
transform-origin:${s?"left":"right"} bottom;
animation:sa-greet-in 0.32s cubic-bezier(0.2,0.8,0.2,1);
transition:opacity 0.25s ease,transform 0.25s ease;
}
#sa-widget-greet.out{opacity:0;transform:translateY(6px) scale(0.98);}
@keyframes sa-greet-in{from{opacity:0;transform:translateY(8px) scale(0.96);}}
${Mn(e,i,ee(e.position,e.offset+4))}
${e.rings?`
@keyframes sa-ring-pulse{
0%{transform:scale(1);opacity:0.4;}
100%{transform:scale(1.8);opacity:0;}
}
#sa-widget-ring-1,#sa-widget-ring-2{
position:fixed;${ee(e.position,e.offset)}
width:${e.size}px;height:${e.size}px;
z-index:2147483646;clip-path:${Qe};
background:${e.color1}22;pointer-events:none;
}
#sa-widget-ring-1{animation:sa-ring-pulse 2s cubic-bezier(0,0,0.2,1) infinite;}
#sa-widget-ring-2{animation:sa-ring-pulse 2.5s cubic-bezier(0,0,0.2,1) infinite;animation-delay:0.3s;}
`:""}
${et(`
#sa-widget-iframe{
position:fixed;${ee(e.position,e.offset+4)}
margin:0;min-width:0;min-height:0;
width:min(${V.width}px,calc(100vw - ${e.offset*2+8}px));
height:${V.height}px;max-height:calc(100vh - ${e.offset*2+8}px);
border:none;z-index:2147483647;border-radius:22px;
box-shadow:0 1px 2px rgba(0,0,0,0.06),0 8px 24px -6px rgba(0,0,0,0.14),0 24px 56px -12px rgba(0,0,0,0.18);
opacity:0;transform:translateY(8px) scale(0.98);
transform-origin:${e.position==="bottom-left"?"left":"right"} bottom;
pointer-events:none;
visibility:hidden;
transition:opacity 0.2s ease,transform 0.22s cubic-bezier(0.2,0.8,0.2,1),visibility 0s 0.22s;
}
#sa-widget-iframe.open{
opacity:1;transform:none;pointer-events:auto;
visibility:visible;transition-delay:0s;
}
#sa-widget-iframe.sa-goo{transform:none;transition:visibility 0s 0.5s,box-shadow 0.3s ease;}
#sa-widget-iframe.sa-goo.open{transition:visibility 0s,box-shadow 0.3s ease;}
#sa-widget-iframe.search-bar-mode{
position:fixed;
bottom:${e.offset+4-24}px;left:50%;right:auto;
width:${e.barWidth+48}px;max-width:calc(90vw + 48px);height:${e.barHeight+8+48}px;
border:none;background:transparent;box-shadow:none;border-radius:0;
z-index:2147483647;
opacity:1;transform:translateX(-50%);pointer-events:auto;visibility:visible;
transition:height 0.42s cubic-bezier(0.22,1,0.36,1),
width 0.5s cubic-bezier(0.22,1,0.36,1),
border-radius 0.4s ease,
box-shadow 0.4s ease;
}
#sa-widget-iframe.search-bar-mode.primed{
height:${e.barHeight+198+48}px;
}
#sa-widget-iframe.search-bar-mode.open{
left:50%;right:auto;
width:${Math.max(e.barWidth+128,520)}px;max-width:90vw;
height:${e.panelHeight}px;max-height:85vh;
border-radius:0;transform:translateX(-50%);
background:transparent;box-shadow:none;
}
@media (max-width:900px){
#sa-widget-iframe.search-bar-mode{width:calc(92vw + 48px);}
#sa-widget-iframe.search-bar-mode.primed{width:calc(92vw + 48px);height:${e.barHeight+216+48}px;}
#sa-widget-iframe.search-bar-mode.open{width:92vw;height:min(${e.panelHeight}px,85vh);}
}
`)}
${e.panelSurface==="glass"?et(vn()):""}
@media (prefers-reduced-motion:reduce){
#sa-widget-bubble,#sa-widget-blob-svg,#sa-widget-ring-1,#sa-widget-ring-2,
#sa-widget-bubble-inner::before,#sa-widget-greet{animation:none !important;}
#sa-widget-greet{transition:none !important;}
#sa-widget-iframe:not(.search-bar-mode){transform:none !important;}
#sa-widget-iframe.search-bar-mode,#sa-widget-glass{transition:none !important;}
}
`}const tt="If this page sends a Content-Security-Policy, it must allow the widget script in script-src, the API in connect-src, 'unsafe-inline' in style-src, and, if it limits Trusted Types, the policy support-widget.",nt=40,In=8,it=12;function Pn(e){const n=ce(e).length,t=n?n*nt+(n-1)*In+it:0;return e.barHeight+8+t}function Dn(e){return e.barHeight+8+nt+it}function Rn(e,n){const t=e.createElement("div");return t.id="sa-widget-bubble",t.setAttribute("role","button"),t.setAttribute("tabindex","0"),t.setAttribute("aria-label",`Open ${n.agentName}`),O(t,n.style==="blob"?hn(n):`<div id="sa-widget-bubble-inner">
<div id="sa-widget-bubble-icon">${fn(n.icon,n.iconColor)}</div>
</div>`),e.body.appendChild(t),n.style==="blob"&&(gn(t),mn(e,t)),t}function qn({doc:e,design:n,agentId:t,api:i}){const s=e.defaultView??window,o=n.layout==="search-bar";let c=!1,a=!1,p=null,u=null;const f=e.createElement("style");f.id="sa-widget-styles",f.textContent=Hn(n),e.head.appendChild(f);const r=[];if(n.rings&&!o)for(const g of["sa-widget-ring-1","sa-widget-ring-2"]){const C=e.createElement("div");C.id=g,e.body.appendChild(C),r.push(C)}const l=o?null:Rn(e,n),d=e.createElement("iframe");d.id="sa-widget-iframe";const h=(g,C)=>d.style.setProperty(g,C,"important");o&&(d.classList.add("search-bar-mode"),h("width",`${n.barWidth+48}px`),h("max-width","calc(90vw + 48px)")),d.title=n.agentName;const m=o?"sa_widget_card_size":"sa_widget_panel_size",b=o?re:V,y=n.offset*2+8;let v;function x(g,C,_){const T=o?Math.min(re.maxWidth,s.innerWidth*.9):Math.min(s.innerWidth-y,Math.max(V.width,s.innerWidth*V.maxWidthShare)),M=o?Math.min(re.maxHeight,s.innerHeight*.85):s.innerHeight-y,W=Math.round(Math.min(T,Math.max(b.minWidth,g))),w=Math.round(Math.min(M,Math.max(b.minHeight,C)));if(h("width",`${W}px`),h("height",`${w}px`),_){h("transition","none"),clearTimeout(v),v=setTimeout(()=>h("transition",""),250);try{s.localStorage.setItem(m,`${W}x${w}`)}catch{}}}function k(){let g=null;try{g=s.localStorage.getItem(m)}catch{}const C=/^(\d+)x(\d+)$/.exec(g||"");C&&x(Number(C[1]),Number(C[2]),!1)}o||k(),d.setAttribute("loading","lazy"),e.body.appendChild(d);function E(){if(!(a||!d.contentDocument))try{A(d.contentDocument)}catch(g){console.error(`[support-widget] stopped — ${tt} (${g instanceof Error?g.message:g})`),$()}}function A(g){const C=s.getComputedStyle(e.documentElement).colorScheme||"normal";g.documentElement.style.colorScheme=C,d.style.colorScheme=C;const _=g.createElement("style");_.textContent=Ln(n),g.head.appendChild(_),p=sn(g,i,{...n,agentId:t},()=>{o?(c=!1,d.classList.remove("open")):D(!1)},()=>{c=!0,d.classList.add("open")},(M,W)=>{const w=M==="primed"||W,I=(g.querySelector(".sa-sb-pill")?.offsetHeight??0)-n.barHeight;d.classList.toggle("primed",w),d.classList.toggle("open",M==="expanded"),u?.show(M==="expanded"),h("width",M==="expanded"?"":`${n.barWidth+48}px`),h("height",w?`${(M==="primed"?Pn(n)+Math.max(0,I):Dn(n))+48}px`:""),M==="expanded"&&k()},(M,W)=>x(M,W,!0)),g.body.appendChild(p.element),o&&n.panelSurface==="glass"&&(u=pn(e,d,p.element.querySelector(".sa-sb-card")));const T=p.element;o||s.requestAnimationFrame(()=>T.classList.add("open")),a=!0,g.addEventListener("keydown",j)}function N(){if(d.contentDocument?.readyState==="complete"){E();return}d.addEventListener("load",E,{once:!0}),s.setTimeout(E,50)}let H=null;function D(g){const C=e.activeElement===d,_=an(s);if(c=g,d.classList.toggle("sa-goo",_),d.classList.toggle("open",g),H?.(),H=_?un(e,d,l,n,g,()=>c):null,g){P(),l&&!_&&(l.style.display="none");for(const T of r)T.style.display="none";N(),p?.resume(),s.requestAnimationFrame(()=>d.contentDocument?.querySelector('[aria-label="Ask a question"]')?.focus());return}p?.suspend(),s.setTimeout(()=>{if(!c){l&&(l.style.display="");for(const T of r)T.style.display="";C&&l?.focus()}},220)}function j(g){g.key==="Escape"&&(o?p?.close():c&&D(!1))}function z(){c&&(e.hidden?p?.suspend():p?.resume())}const R=()=>p?.close();let S=null,L;function P(){clearTimeout(L),S?.remove(),S=null}if(l&&n.greeting){const g=e.createElement("div");g.id="sa-widget-greet",g.setAttribute("aria-hidden","true"),g.textContent=n.greeting,g.addEventListener("click",()=>D(!0)),e.body.appendChild(g),S=g,L=setTimeout(()=>{g.classList.add("out"),L=setTimeout(P,260)},3e3)}function $(){p?.suspend(),e.removeEventListener("keydown",j),e.removeEventListener("pointerdown",R),e.removeEventListener("visibilitychange",z),P(),H?.();for(const g of[f,l,d,u,...r])g?.remove()}return o?N():l&&(l.addEventListener("click",()=>D(!c)),l.addEventListener("keydown",g=>{(g.key==="Enter"||g.key===" ")&&(g.preventDefault(),D(!c))})),e.addEventListener("keydown",j),e.addEventListener("visibilitychange",z),o&&e.addEventListener("pointerdown",R),$}const zn=3e4;async function me(e,n,{fromTheStart:t=!1}={}){const{liveBase:i,cursor:s,withSession:o}=e,c=s.conversationId;if(!c)return[];const a=s.cursor&&!t?`?after=${encodeURIComponent(s.cursor)}`:"",p=`${i}/${c}/messages${a}`;try{const u=await o(n,r=>fetch(p,{headers:{Authorization:`Bearer ${r}`}}));if(u.status===404&&s.forget(c),!u.ok)return null;const f=await u.json();return s.advance(f?.cursor),Array.isArray(f?.messages)?f.messages:[]}catch{return null}}function Wn(e,n,t,i=()=>!0){const{liveBase:s,cursor:o,withSession:c}=e;let a=!1,p=null,u=0;const f=l=>{o.advance(l.cursor),t(l)};async function r(l){const d=l.getReader(),h=new TextDecoder;let m="",b="",y=!1;for(;!a;){const{done:v,value:x}=await d.read();if(v)break;m+=h.decode(x,{stream:!0});const k=m.split(`
`);m=k.pop()||"";for(const E of k)if(!E.startsWith(":")){if(E.startsWith("event: ")){b=E.slice(7).trim();continue}if(E.startsWith("data: "))try{const A=JSON.parse(E.slice(6));b==="message"&&(y=!0,f(A)),(b==="busy"||b==="error")&&(u+=1)}catch{}}}return y}return(async()=>{for(;!a&&i();){if(!o.conversationId){await _e(1e3);continue}try{p=new AbortController;const d=o.cursor?`?after=${encodeURIComponent(o.cursor)}`:"",h=`${s}/${o.conversationId}/messages/stream${d}`,m=p.signal,b=await c(n,x=>fetch(h,{headers:{Authorization:`Bearer ${x}`,Accept:"text/event-stream"},signal:m}));if(!b.ok||!b.body)throw new Error(`channel ${b.status}`);const y=Date.now();(await r(b.body)||Date.now()-y>=zn)&&(u=0)}catch{u+=1}if(a||!i())break;const l=u>=2;if(l)for(const d of await me(e,n)??[])t(d);await _e(Bn(u,l))}})(),()=>{a=!0,p?.abort()}}function Bn(e,n){return n?qt:e===0?Wt:Math.min(1e3*2**(e-1),zt)}function On(e){const n=Number(e);return new Error(n>0?`Too many messages just now — try again in ${n<90?`${n}s`:`${Math.ceil(n/60)} min`}.`:"Too many messages just now — try again shortly.")}function jn(e){return new Error(e?`Busier than usual right now — try again in ${e}s.`:"Busier than usual right now — please try again in a moment.")}function Gn(e){const n=Ne(),t=Bt(),i=`${e}/api/v1/public/chat`,s=jt(`${e}/api/v1/public/session`),o={liveBase:`${e}/api/v1/public/conversations`,cursor:t,withSession:s};function c(a,p,u,f){return s(a,r=>fetch(i,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${r}`,Accept:u},body:JSON.stringify({message:p,conversation_id:t.conversationId}),signal:f}))}return{sessionId:n,getConversationId(){return t.conversationId},async sendAgentMessage(a,p,u,f){try{let r=await c(p,a,"text/event-stream",f);if(r.status===503&&(u.onStatus?.("Busier than usual — one moment…"),await He(r.headers.get("Retry-After")),r=await c(p,a,"text/event-stream",f)),r.status===429)throw On(r.headers.get("Retry-After"));if(r.status===503)throw jn(r.headers.get("Retry-After"));if(r.status===413||r.status===422)throw new Error("That message is too long — keep it under 2,000 characters.");if(!r.ok)throw new Error(`API error: ${r.status}`);if(!r.body||!(r.headers.get("content-type")||"").includes("text/event-stream")){const y=await r.json();t.remember(y.conversation_id),u.onChunk(y.message),u.onDone(y);return}const l=r.body.getReader(),d=new TextDecoder;let h="",m,b="";for(;;){const{done:y,value:v}=await l.read();if(y)break;h+=d.decode(v,{stream:!0});const x=h.split(`
`);h=x.pop()||"";for(const k of x){if(k.startsWith("event: ")){b=k.slice(7).trim();continue}if(!k.startsWith("data: "))continue;const E=k.slice(6).trim();if(!E)continue;let A;try{A=JSON.parse(E)}catch{continue}if(b==="status"&&typeof A.text=="string"&&u.onStatus?.(A.text),b==="step"&&u.onStep?.(A),b==="draft"&&typeof A.text=="string"&&u.onDraft?.(A.text),b==="token"&&typeof A.text=="string"&&u.onChunk(A.text),b==="metadata"&&(m=A,t.remember(m.conversation_id)),b==="error")throw new Error(typeof A.message=="string"?A.message:"Stream failed")}}u.onDone(m)}catch(r){u.onError(r instanceof Error?r:new Error(String(r)))}},async rate(a,p,u,f=""){const r=t.conversationId;if(!r)return!1;try{return(await s(a,d=>fetch(`${o.liveBase}/${r}/feedback`,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${d}`},body:JSON.stringify({run_ref:p,rating:u,comment:f})}))).ok}catch{return!1}},async requestPerson(a,p="",u=""){const f=t.conversationId;if(!f)return null;try{const r=await s(a,d=>fetch(`${o.liveBase}/${f}/handoff`,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${d}`},body:JSON.stringify({email:p,note:u})}));if(!r.ok)return null;const l=await r.json();return{ticket_id:l.ticket_id??null,message:String(l.message||""),human_available:!!l.human_available}}catch{return null}},catchUp:a=>me(o,a),history:a=>me(o,a,{fromTheStart:!0}),hasConversation:()=>!!t.conversationId,forget:()=>t.forget(),openReplyChannel:(a,p,u)=>Wn(o,a,p,u)}}const st=typeof document<"u"?document.currentScript||document.querySelector("script[data-agent-id]")||document.querySelector('script[src*="widget.js"]'):null,ot="[support-widget]";function se(e){console.error(`${ot} not started — ${e}`)}function Fn(){const e=st?.src;if(!e)return null;try{return new URL(e,window.location.href).origin}catch{return null}}function Un(e){return`override${e.charAt(0).toUpperCase()}${e.slice(1)}`}function Yn(){const e=window.AgentConfig||{},n=st?.dataset||{},t=(e.agentId||n.agentId||"").trim(),i=(e.apiBase||n.apiBase||Fn()||"").replace(/\/+$/,""),s={},o=[];for(const c of xe){const a=n[Un(c)],p=e.overrides?.[c];p!==void 0?s[c]=String(p):a!==void 0&&(s[c]=a),n[c]!==void 0&&o.push(c)}return o.length&&console.warn(`${ot} ignoring design attributes on the snippet (${o.join(", ")}). The design now comes from Dashboard → Playground and syncs on its own. Copy the shorter snippet to silence this, or rename an attribute to data-override-* to keep pinning it on this page.`),{agentId:t,apiBase:i,overrides:s}}function Vn(){const e=window.AgentConfig;return!e?.preview||!e.design?null:e.design}const Kn=1200;async function Xn(e,n){const t=`${e}/api/v1/agents/public/${encodeURIComponent(n)}/config`;let i=`${e} did not respond`;for(let s=0;s<2;s++){try{const o=await fetch(t,{credentials:"omit"});if(o.ok)return{ok:!0,config:await o.json()};if(o.status===404)return{ok:!1,reason:`${e} does not know agent "${n}"`};if(o.status===403)return{ok:!1,reason:`this page (${window.location.origin}) is not a registered domain for agent "${n}". Register it in the dashboard under Deploy → Registered domains, then reload.`};if(o.status<500)return{ok:!1,reason:`${e} refused the config request (HTTP ${o.status})`};i=`${e} returned HTTP ${o.status}`}catch{i=`could not reach ${e} (network error, or its CORS policy does not allow ${window.location.origin})`}s===0&&await new Promise(o=>setTimeout(o,Kn))}return{ok:!1,reason:i}}async function Jn(){const e=Yn();if(!e.agentId)return se("the snippet has no data-agent-id. Copy it again from Dashboard → Deploy.");if(!e.apiBase)return se("the snippet has no data-api-base and this script was not loaded from a URL, so there is no API to talk to.");const n=Vn();let t;if(n)t=n;else{const i=await Xn(e.apiBase,e.agentId);if(!i.ok)return se(i.reason);t=i.config}try{be=qn({doc:document,design:yt(t,e.overrides),agentId:e.agentId,api:Gn(e.apiBase)})}catch(i){document.querySelectorAll('[id^="sa-widget"]').forEach(s=>s.remove()),se(`${tt} (${i instanceof Error?i.message:i})`)}}let be=null;function Zn(){be?.(),be=null}function rt(){if(typeof document>"u"||window.__saWidgetMounted||document.getElementById("sa-widget-iframe"))return;window.__saWidgetMounted=!0;const e=()=>{Jn().finally(()=>{window.__saWidgetMounted=!1})};document.body?e():window.addEventListener("DOMContentLoaded",e)}return document.readyState==="loading"?document.addEventListener("DOMContentLoaded",rt):rt(),oe.destroy=Zn,Object.defineProperty(oe,Symbol.toStringTag,{value:"Module"}),oe})({});
//# sourceMappingURL=widget.js.map
