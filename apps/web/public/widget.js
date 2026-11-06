var SupportWidget=(function(ae){"use strict";const dt=["light","dark"],V={width:400,height:680,minWidth:320,minHeight:440,maxWidthShare:.75},le={minWidth:420,maxWidth:1100,minHeight:360,maxHeight:960},ce={layout:"bubble",style:"gradient",theme:"light",barTheme:"light",panelSurface:"solid",shape:"circle",color1:"#6366f1",color2:"#8b5cf6",icon:"chat",iconColor:"#ffffff",size:64,shadow:!0,rings:!1,greeting:"Hi there 👋 How can I help you today?",placeholder:"Ask a question",position:"bottom-right",offset:20,suggestions:["What can I ask you about?","How do returns work?","How long does delivery take?"],showSuggestions:!0,showSources:!0,showActivity:!0,barWidth:520,barHeight:54,panelHeight:520,privacyUrl:""},ut="AI Support",B={greeting:400,placeholder:120,agentName:60,token:32,size:{min:36,max:160},offset:{min:0,max:120},suggestion:120,suggestions:3,barWidth:{min:320,max:900},barHeight:{min:44,max:72},panelHeight:{min:360,max:1200},privacyUrl:300},ve=Object.keys(ce),pt=/^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/i,$e=/^https?:\/\/[^\s"'<>]+$/i;function K(e,t,n){if(typeof e!="string")return n;const i=e.trim();return i?i.slice(0,t):n}const ft="Ask a question or click to open AI assistant...";function ht(e,t){const n=K(e,B.placeholder,t);return n===ft?t:n}function ke(e,t){return dt.includes(e)?e:t}function de(e,t){return typeof e=="string"&&pt.test(e.trim())?e.trim().toLowerCase():t}function gt(e,t){return typeof e=="string"?e.trim().slice(0,B.greeting):t}function mt(e){const t=typeof e=="string"?e.trim():"";return t.length<=B.privacyUrl&&$e.test(t)?t:""}function X(e,t){return typeof e=="boolean"?e:e==="true"?!0:e==="false"?!1:t}function J(e,t,n){const i=typeof e=="number"?e:Number(e);return Number.isFinite(i)?Math.min(t.max,Math.max(t.min,Math.round(i))):n}function bt(e){return e.replace(/[A-Z]/g,t=>`_${t.toLowerCase()}`)}function xt(e){const t=e??{},n=r=>{const c=t[r];return c??t[bt(r)]},i=ce,o=ke(n("theme"),i.theme);return{layout:n("layout")==="search-bar"?"search-bar":"bubble",style:K(n("style"),B.token,i.style),theme:o,barTheme:ke(n("barTheme"),o),panelSurface:n("panelSurface")==="glass"?"glass":"solid",shape:K(n("shape"),B.token,i.shape),color1:de(n("color1"),i.color1),color2:de(n("color2"),i.color2),icon:K(n("icon"),B.token,i.icon),iconColor:de(n("iconColor"),i.iconColor),size:J(n("size"),B.size,i.size),shadow:X(n("shadow"),i.shadow),rings:X(n("rings"),i.rings),greeting:gt(n("greeting"),i.greeting),placeholder:ht(n("placeholder"),i.placeholder),position:n("position")==="bottom-left"?"bottom-left":"bottom-right",offset:J(n("offset"),B.offset,i.offset),suggestions:wt(n("suggestions")),showSuggestions:X(n("showSuggestions"),i.showSuggestions),showSources:X(n("showSources"),i.showSources),showActivity:X(n("showActivity"),i.showActivity),barWidth:J(n("barWidth"),B.barWidth,i.barWidth),barHeight:J(n("barHeight"),B.barHeight,i.barHeight),panelHeight:J(n("panelHeight"),B.panelHeight,i.panelHeight),privacyUrl:mt(n("privacyUrl"))}}function wt(e){const t=Array.isArray(e)?e.filter(n=>typeof n=="string"&&n.trim()!=="").map(n=>n.trim().slice(0,B.suggestion)).slice(0,B.suggestions):[];return t.length?t:[...ce.suggestions]}function yt(e,t={}){const n={...e};for(const i of ve){const o=t[i];o!==void 0&&o!==""&&(n[i]=o)}return{...xt(n),agentName:K(e.name,B.agentName,ut),poweredBy:e.powered_by===!0}}function Se(e,t){const n=e.ownerDocument;e.textContent="";const i=t.replace(/\r/g,"").split(`
`);let o=[],r=[],c=[];const a=()=>{if(!o.length)return;const f=n.createElement("p");ee(f,o.join(" "),n),e.appendChild(f),o=[]},p=()=>{c=[]},u=()=>{const f=r.filter(h=>!h.every(m=>/^:?-+:?$/.test(m.trim())));if(r=[],!f.length)return;const s=$t(f.slice(1)),l=n.createElement("div");l.className="sa-md-table";const d=n.createElement("table");f.forEach((h,m)=>{const b=n.createElement("tr");h.forEach((y,v)=>{const x=n.createElement(m===0?"th":"td");s[v]&&(x.className="sa-num"),ee(x,y.trim(),n),b.appendChild(x)}),d.appendChild(b)}),l.appendChild(d),e.appendChild(l)};for(const f of i){const s=f.replace(/\s+$/,""),l=s.trim();if(l.startsWith("|")&&(l.endsWith("|")||r.length)&&l.length>1){a(),p(),r.push(l.slice(1,l.endsWith("|")?-1:void 0).split("|"));continue}u();const d=/^([ \t]*)([-*•]|\d{1,3}[.)])\s+(.*)$/.exec(s);if(d){a();const m=Math.min(3,Math.floor(d[1].replace(/\t/g,"  ").length/2)),b=/\d/.test(d[2]);c.length=Math.min(c.length,m+1);let y=c[m];(!y||m===0&&y.tagName.toLowerCase()!==(b?"ol":"ul"))&&(y=n.createElement(b?"ol":"ul"),((m>0?c[m-1]?.lastElementChild:null)??e).appendChild(y),c[m]=y);const v=n.createElement("li");ee(v,d[3].trim(),n),y.appendChild(v);continue}p();const h=/^(#{1,4})\s+(.*)$/.exec(l);if(h){a();const m=n.createElement(h[1].length<=2?"h3":"h4");ee(m,h[2].trim(),n),e.appendChild(m);continue}if(!l){a();continue}o.push(l)}a(),u()}const vt=/^[^\w]*[+-]?[\d,]+(\.\d+)?\s*(%|[a-z]{1,12}(\s[a-z]{1,12})?)?$/i;function $t(e){const t=e.reduce((n,i)=>Math.max(n,i.length),0);return Array.from({length:t},(n,i)=>{let o=0;for(const r of e){const c=(r[i]??"").trim();if(!(!c||c==="—"||c==="-")){if(!vt.test(c))return!1;o+=1}}return o>0})}const kt=/(\*\*([^*]+)\*\*)|(`([^`]+)`)|(\[([^\]]+)\]\((https?:\/\/[^\s)]+)\))|(\*([^*\n]+)\*)/g;function ee(e,t,n){let i=0;for(const o of t.matchAll(kt)){const r=o.index??0;if(r>i&&e.appendChild(n.createTextNode(t.slice(i,r))),o[2]!==void 0){const c=n.createElement("strong");c.textContent=o[2],e.appendChild(c)}else if(o[4]!==void 0){const c=n.createElement("code");c.textContent=o[4],e.appendChild(c)}else if(o[6]!==void 0&&o[7]!==void 0){const c=n.createElement("a");c.textContent=o[6],c.href=o[7],c.target="_blank",c.rel="noopener noreferrer",e.appendChild(c)}else if(o[9]!==void 0){const c=n.createElement("em");c.textContent=o[9],e.appendChild(c)}i=r+o[0].length}i<t.length&&e.appendChild(n.createTextNode(t.slice(i)))}const q={chevronDown:'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>',close:'<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',compose:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>',arrowUp:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>',mic:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>',thumb:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M7 21H4a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1h3m0 10 4 1a3 3 0 0 0 3-1l4-7a2 2 0 0 0-2-3h-4l1-4a2 2 0 0 0-2-2L7 9v12Z"/></svg>',person:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>'},Ee="Stopped.",Ce="That message didn't reach the assistant, so it hasn't been answered. Check your connection and try again.",St=`<button type="button" class="sa-fin-icon-btn sa-fin-new" title="New conversation" aria-label="New conversation">${q.compose}</button>`;function Ae(e,t){return`
<div class="sa-fin-header-left">
<span class="sa-fin-title"><span class="sa-fin-dot" aria-hidden="true"></span><span class="sa-fin-name">${F(e)}</span></span>
</div>
<div class="sa-fin-header-right">${St}${t}</div>
`}const Te='<span class="sa-fin-prompt" aria-hidden="true">&gt;</span>',Et="This chat is stored to answer you and improve our replies.";function Le(e){const t=e.privacyUrl?` <a href="${F(e.privacyUrl)}" target="_blank" rel="noopener noreferrer">Read the privacy policy&nbsp;→</a>`:"";return`
<div class="sa-fin-privacy" role="note">
<p>${Et}${t}</p>
<button type="button" class="sa-fin-privacy-x" title="Dismiss" aria-label="Dismiss">${q.close}</button>
</div>
`}const te="Continue the conversation";function ue(e){return e.showSuggestions?e.suggestions:[]}const Ct="I'm sorry, I couldn't generate a response. Please try again.";function F(e){return e.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;")}function At(e){return e.length===0?"":`
<div class="sa-sb-suggestions" role="list">
${e.map(t=>`<button type="button" class="sa-sb-suggestion" role="listitem">${F(t)}</button>`).join("")}
</div>
`}function Tt(e){return`
<div class="sa-sb-card" role="dialog" aria-label="${F(e.agentName)}">
<div class="sa-fin-header">${Ae(e.agentName,`<button type="button" class="sa-fin-icon-btn sa-close-btn sa-sb-collapse" title="Hide the conversation" aria-label="Hide the conversation">${q.chevronDown}</button>`)}</div>
<div class="sa-fin-well">
<div class="sa-fin-messages"></div>
${Le(e)}
<p class="sa-sb-foot">${Me(e)}</p>
</div>
<button type="button" class="sa-sb-jump" title="Jump to the latest message" aria-label="Jump to the latest message">${q.chevronDown}</button>
</div>


${e.greeting?`<div class="sa-sb-greet">${F(e.greeting)}</div>`:""}
${At(ue(e))}
<form class="sa-sb-pill">
${Te}
<textarea rows="1" maxlength="2000" placeholder="${F(e.placeholder)}" class="sa-sb-input" aria-label="Ask a question"></textarea>
<div class="sa-sb-actions">
<button type="button" class="sa-sb-tool sa-sb-mic" title="Speak your question" aria-label="Speak your question">${q.mic}</button>
<button type="submit" class="sa-sb-submit" aria-label="Send">${q.arrowUp}</button>
</div>
</form>
`}function Lt(e){return Ae(e,`<button type="button" class="sa-fin-icon-btn sa-close-btn" title="Close" aria-label="Close">${q.close}</button>`)}function Mt(e){return!e.showSuggestions||!e.suggestions.length?"":`
<div class="sa-fin-suggestions" role="list">
${e.suggestions.slice(0,3).map(t=>`<button type="button" class="sa-fin-suggestion" role="listitem">${F(t)}</button>`).join("")}
</div>
`}const Z="That request didn't reach the team, so nobody has been notified. Please try again, or contact the store directly.";function _t(){return`
<input type="text" maxlength="300" placeholder="What was wrong? (optional)" aria-label="What was wrong?" />
<div class="sa-fin-note-row">
<button type="submit" class="sa-fin-note-send">Send</button>
<button type="button" class="sa-fin-note-person">${q.person} Talk to a person</button>
</div>
`}function Nt(e){const t=e?"Yes, pass it on":"Yes, leave my email";return`
<div class="sa-fin-offer-row">
<button type="button" class="sa-fin-offer-yes">${q.person} ${F(t)}</button>
<button type="button" class="sa-fin-offer-no">No thanks</button>
</div>
`}function Ht(){return`
<p class="sa-fin-card-title">${q.person} Where should we send it?</p>
<p class="sa-fin-card-line">Nobody is online right now. Leave an address and the team will reply there.</p>
<form class="sa-fin-card-form">
<input type="email" required placeholder="you@example.com" aria-label="Your email" />
<button type="submit">Send</button>
</form>
`}function It(e,t){if(t==="pending")return`<p class="sa-fin-card-title">${q.person} Getting a person…</p>`;const n=t==="here",i=e||(n?"Keep this chat open, or come back later: the reply will be waiting here.":"Leave your email and the team will reply to you there.");return`<p class="sa-fin-card-title">${q.person} A person will reply ${n?"here":"by email"}</p>
<p class="sa-fin-card-line">${F(i)}</p>`+(t==="email"?'<form class="sa-fin-card-form"><input type="email" required placeholder="you@example.com" aria-label="Your email" /><button type="submit">Send</button></form>':"")}function Pt(e){const t="Answers are generated by AI and can be wrong.";return e.poweredBy?`${t} <span class="sa-powered">Powered by Questo</span>`:t}function Dt(e){return`
${Le(e)}
<div class="sa-fin-input-pill">
${Te}
<input type="text" maxlength="2000" placeholder="${F(e.placeholder)}" aria-label="Ask a question" />
<button type="button" class="sa-fin-send-btn inactive" disabled aria-label="Send">${q.arrowUp}</button>
</div>
`}function Me(e){return`${Pt(e)} <button type="button" class="sa-fin-person-link">Talk to a person</button>`}const _e=new WeakMap;function O(e,t){const n=e.ownerDocument.defaultView??globalThis;let i=_e.get(n);if(i===void 0){try{i=n.trustedTypes?.createPolicy("support-widget",{createHTML:o=>o})??null}catch{i=null}_e.set(n,i)}e.innerHTML=i?i.createHTML(t):t}function Rt(e,t,n,i,o,r){function c(s,l,d){const h=e.createElement("button");return h.type="button",h.className=s,O(h,l),h.title=d,h.setAttribute("aria-label",d),h}function a(s){const l=e.createElement("div");return l.className="sa-fin-card",l.textContent=s?"Thank you — that goes straight to the team.":"Thank you — noted.",l}function p(s,l){const d=e.createElement("div");d.className="sa-fin-card sa-fin-offer",O(d,Nt(s)),d.querySelector(".sa-fin-offer-no")?.addEventListener("click",()=>{d.replaceWith(e.createTextNode(""))});const m=d.querySelector(".sa-fin-offer-yes");return m?.addEventListener("click",()=>{if(!m)return;if(m.disabled=!0,s){d.replaceWith(f("",void 0,"pending")),r(l);return}const b=e.createElement("div");b.className="sa-fin-card sa-fin-person",O(b,Ht()),d.replaceWith(b);const y=b.querySelector("input");y?.focus(),b.querySelector("form")?.addEventListener("submit",v=>{v.preventDefault();const x=(y?.value||"").trim();if(!x)return;const k=b.querySelector('button[type="submit"]');k&&(k.disabled=!0),t.requestPerson(n,x).then(E=>{b.replaceWith(E?f(E.ticket_id||"",`Thanks — the team will reply to ${x}.`,"sent"):u())})})}),d}function u(){const s=e.createElement("div");s.className="sa-fin-card sa-fin-person";const l=e.createElement("p");return l.className="sa-fin-card-line",l.textContent=Z,s.appendChild(l),o(Z),s}function f(s,l,d){const h=e.createElement("div");h.className="sa-fin-card sa-fin-person",O(h,It(l,d)),s&&d!=="pending"&&i.set(s,h),l&&o(l);const m=h.querySelector("form");return m?.addEventListener("submit",b=>{b.preventDefault();const y=m.querySelector("input").value.trim();if(!y)return;const v=m.querySelector("button");v&&(v.disabled=!0),t.requestPerson(n,y,"").then(x=>{m.replaceWith(e.createTextNode(""));const k=e.createElement("p");k.className="sa-fin-card-line",k.textContent=x?`The team will reply to ${y}.`:Z,h.appendChild(k),o(k.textContent)})}),h}return[c,a,p,f]}const Ne="sa_widget_session_id",pe="sa_widget_conversation_id",ne="sa_widget_cursor",fe="sa_widget_history";function ie(e){try{return localStorage.getItem(e)}catch{return null}}function U(e,t){try{localStorage.setItem(e,t)}catch{}}const He=e=>new Promise(t=>setTimeout(t,e)),qt=5e3,zt=3e4,Wt=250;let he=null;function Ie(){if(he)return he;const e=ie(Ne)||crypto.randomUUID?.()||`${Date.now()}-${Math.random().toString(36).slice(2)}`;return U(Ne,e),he=e}function Bt(){let e=ie(pe)||null,t=ie(ne);return{get conversationId(){return e},get cursor(){return t},remember(n){!n||n===e||(e=n,U(pe,n),t=null,U(ne,""))},advance(n){n&&(t=n,U(ne,n))},forget(n){n&&n!==e||(e=t=null,U(pe,""),U(ne,""),U(fe,""))}}}function Pe(e){const t=Number(e),n=Number.isFinite(t)&&t>0?Math.min(t,15):3;return new Promise(i=>setTimeout(i,n*1e3))}async function Ot(e,t){const n={...t.startsWith("wk_")?{key:t}:{agent_id:t},visitor:Ie()},i=()=>fetch(e,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(n)});let o=await i();if((o.status===503||o.status===429)&&(await Pe(o.headers.get("Retry-After")),o=await i()),!o.ok)throw o.status===503||o.status===429?new Error("Support is busier than usual right now. Please try again in a moment."):o.status===403?new Error("This site is not registered for the support agent. Add the domain in the dashboard under Settings › Deploy."):o.status===404?new Error("This support agent key is not recognised. If you rotated it recently, copy the new snippet from the dashboard under Settings › Deploy."):new Error(`Could not start a support session (${o.status})`);const r=await o.json();if(!r?.token)throw new Error("Session response carried no token");return r.token}function jt(e){let t=null;const n=i=>t=Ot(e,i).catch(o=>{throw t=null,o});return async function(o,r){const c=t??n(o);let a=await r(await c);return a.status===401&&(a=await r(await(t===c?n(o):t??n(o)))),a}}function De(e,t){try{const n=JSON.parse(ie(fe)||"{}");return n.a===e&&n.c===t&&n.m.every(i=>typeof i.content=="string")?n.m:[]}catch{return[]}}function Re(e,t,n){U(fe,JSON.stringify({a:e,c:t,m:n.slice(-20)}))}function Gt(e,t,n){Re(e,t,[...De(e,t),n])}function Ft(e,t,n){const i=e.createElement("div");i.style.display="contents";function o(r,c){i.parentElement||r.appendChild(i);let a=i.firstChild;for(const p of c){if(n.has(p.id)){a=null;continue}n.add(p.id);let u;if(p.role==="user"){u=e.createElement("div"),u.className="sa-fin-msg-user-wrap";const f=e.createElement("div");f.className="sa-fin-msg-user",f.textContent=p.content,u.appendChild(f)}else u=t("sa-fin-msg-bot",p.content,p.from_human?"Support agent • a person":void 0);i.insertBefore(u,a)}c.length&&(r.scrollTop=r.scrollHeight)}return[o,()=>i.remove()]}function Ut(e){const{id:t,label:n,kind:i,count:o}=e;return typeof n!="string"||!n||!["done","check","error"].includes(i)?null:{id:typeof t=="string"&&t?t.slice(0,24):n,label:n.slice(0,160),kind:i,count:typeof o=="number"&&o>1?o:1}}function qe(e){return e.length>1&&e.reduce((t,n)=>t+(n.kind==="check"?0:n.count),0)>1}const ge='<path d="M6 1.2 1.6 3.6v4.8L6 10.8l4.4-2.4V3.6zM1.6 3.6 6 6l4.4-2.4M6 6v4.8"/>',ze='<circle cx="6" cy="4" r="2.2"/><path d="M2 11a4 4 0 0 1 8 0"/>',We={dot:'<circle cx="6" cy="6" r=".8"/>',docs:'<circle cx="5" cy="5" r="3.5"/><path d="m7.6 7.6 3 3"/>',order:ge,products:ge,record:ge,account:ze,details:ze,history:'<path d="M2 2.5h8v6H5.5L3 10.5v-2H2z"/>',kb:'<path d="M3 1.5h4l2 2v7H3zM7 1.5v2h2"/>',check:'<path d="m2.5 6.5 2.2 2.2 4.8-5"/>',error:'<circle cx="6" cy="6" r="4.5"/><path d="M6 3.8v2.6m0 1.8v.1"/>'};function Be(e,t,n,i,o){const r=e.createElement("li");r.className=i,O(r,`<svg viewBox="0 0 12 12" aria-hidden="true">${We[n]||We.dot}</svg>`);let c;if(o){const a=e.createElement("a");a.href=o,a.target="_blank",a.rel="noopener noreferrer",c=a}else c=e.createElement("span");return c.textContent=t,r.appendChild(c),r}function Oe(e,t){return Be(e,t.label,t.kind==="done"?t.id:t.kind,`sa-${t.kind}`,"")}function je(e,t){const n=e.createElement("ul");n.className="sa-tree";for(const i of t)n.appendChild(i);return n}function Ge(e,t,n,i){const o=e.createElement("details");o.open=n;const r=e.createElement("summary");return r.textContent=t,o.append(r,je(e,i)),o}function Yt(e,t,n,i,o){const r=n.response_type;if(r!=="answer"&&r!=="escalate")return null;const c=e.createElement("div");c.className="sa-fin-trail",o.showActivity&&qe(t)&&c.appendChild(Ge(e,`Checked ${t.length} things · ${(i/1e3).toFixed(1)}s`,!1,t.map(p=>Oe(e,p))));const a=(o.showSources?n.citations||[]:[]).filter(p=>p&&typeof p.title=="string"&&p.title);return a.length&&c.appendChild(Ge(e,`Sources (${a.length})`,r==="escalate",a.map(p=>Be(e,p.title,p.kind==="record"?"record":"kb","",typeof p.url=="string"&&$e.test(p.url)?p.url:"")))),c.firstElementChild?c:null}function Vt(e,t){const n=e.createElement("div");n.className="sa-fin-work";const i=e.createElement("div");i.className="sa-fin-working";const o=e.createElement("span");o.className="sa-mx",o.setAttribute("aria-hidden","true"),O(o,"<i></i>".repeat(9));const r=e.createElement("span"),c=e.createElement("span");i.append(o,r,c),n.appendChild(i);const a=je(e,[]);a.setAttribute("aria-hidden","true");const p=new Map,u=Date.now(),f=()=>{const l=Math.floor((Date.now()-u)/1e3);c.textContent=l?`${r.textContent?" · ":""}${l}s`:""},s=setInterval(f,1e3);return s.unref?.(),{el:n,line:i,say(l){const d=l.replace(/…$/,"");!d||d===r.textContent||(r.textContent=d,f(),t(d))},step(l){const d=Oe(e,l),h=p.get(l.id);h?h[1].replaceWith(d):a.appendChild(d),p.set(l.id,[l,d]),!a.parentElement&&qe([...p.values()].map(([m])=>m))&&n.appendChild(a)},stop(){return clearInterval(s),Date.now()-u}}}function Kt(e){const t=e?.message||"";return/not registered|Register it|rotated|Too many messages|Busier|too long/i.test(t)}function Xt(e,t,n,i,o,r,c={showSources:!0,showActivity:!0}){let a=null;function p(f,s,l){const d=e.createElement("div");d.className="sa-fin-msg-bot-wrap";const h=e.createElement("div");if(h.className=f,Se(h,s),d.appendChild(h),l){const m=e.createElement("div");m.className="sa-fin-msg-meta",m.textContent=l,d.appendChild(m)}return d}async function u(f,s,l){const d=a=new AbortController;i(!0),s.scrollTop=s.scrollHeight;const h=Vt(e,r);s.appendChild(h.el),s.scrollTop=s.scrollHeight;const m=[];let b="",y=null,v="",x="",k=!1,E=null,A=2;const N=450,H=(S,T)=>{if(y)Se(y,S);else{const P=p("sa-fin-msg-bot",S,l);y=P.firstElementChild,s.appendChild(P),P.appendChild(h.el)}y.classList.toggle("sa-fin-msg-draft",T),s.scrollTop=s.scrollHeight},D=()=>{if(E=null,v.length>=x.length&&x.startsWith(v)){v=x,H(v,k);return}x.startsWith(v)||(v=x),v=x.slice(0,v.length+A),H(v,k||v.length<x.length),E=e.defaultView?.requestAnimationFrame(D)??null},j=(S,T)=>{x=S,k=T;const P=x.startsWith(v)?x.length-v.length:x.length;A=Math.max(2,Math.ceil(P/(N/16))),E===null&&D()},z=()=>{E!==null&&e.defaultView?.cancelAnimationFrame(E),E=null,x&&v!==x&&(v=x,H(v,k))},R=(S,T)=>{const P=h.stop();S&&z(),k&&y&&(E!==null&&e.defaultView?.cancelAnimationFrame(E),E=null,(y.parentElement??y).remove(),b="");const $=!S&&b&&T?Yt(e,m,T,P,c):null;$?h.el.replaceWith($):h.el.remove(),S&&s.appendChild(p("sa-fin-msg-bot",S,l)),!S&&b&&T&&s.appendChild(o(T)),s.scrollTop=s.scrollHeight,r(S||b),i(!1)};try{await t.sendAgentMessage(f,n,{onStatus:S=>{h.say(S),s.scrollTop=s.scrollHeight},onStep:S=>{const T=Ut(S);T&&S.live===!0?(h.step(T),s.scrollTop=s.scrollHeight):T&&m.push(T)},onDraft:S=>j(S,!0),onChunk:S=>{b=k?S:b+S,j(b,!1)},onDone:S=>R(b?void 0:Ct,S),onError:S=>R(d.signal.aborted?Ee:Kt(S)?S.message:Ce)},d.signal)}catch{R(d.signal.aborted?Ee:Ce)}}return[p,u,()=>a?.abort()]}function Jt(e,t,n,i,o){let r=!1;const c=$=>{r=$,i?.($)},a=new Map;let p=!1,u=null,f=null;const s=new Set,l=e.createElement("div");l.className="sa-sr",l.setAttribute("aria-live","polite"),e.body.appendChild(l);const d=$=>{l.textContent=$.replace(/[*_`#]/g,"")},[h,m,b]=Xt(e,t,n,c,j,d,o),[y,v,x,k]=Rt(e,t,n,a,d,z),[E,A]=Ft(e,h,s);function N($){Gt(n,t.getConversationId(),$),!(!f||s.has($.id)||!$.from_human)&&(s.add($.id),f.appendChild(h("sa-fin-msg-bot",$.content,"Support agent • a person • just now")),f.scrollTop=f.scrollHeight,d(`A person replied: ${$.content}`))}let H=!1;async function D($){const g=t.getConversationId();E($,De(n,g));const C=await t.history(n);if(t.getConversationId()!==g)return A();!C||H||(H=!0,E($,C),Re(n,g,C))}function j($){const g=e.createElement("div");g.className="sa-fin-actions";const C=$.escalation||null;if(C?.offer)return g.appendChild(x(!!C.human_available,g)),g;if($.response_type==="escalate"||$.escalation){const w=String(C?.ticket_id||"");return(!w||!a.has(w))&&g.appendChild(k(w,void 0,C?.human_available?"here":"email")),g}const _=$.run_ref||"";if(_){const w=e.createElement("div");w.className="sa-fin-rate";const I=y("sa-fin-rate-btn",q.thumb,"This answer helped"),Y=y("sa-fin-rate-btn sa-flip",q.thumb,"This answer did not help");w.append(I,Y),g.appendChild(w),I.setAttribute("aria-pressed","false"),Y.setAttribute("aria-pressed","false");const se=G=>{I.classList.toggle("on",G==="up"),Y.classList.toggle("on",G==="down"),I.setAttribute("aria-pressed",String(G==="up")),Y.setAttribute("aria-pressed",String(G==="down")),I.disabled=Y.disabled=!1};I.addEventListener("click",()=>{se("up"),g.querySelector(".sa-fin-note")?.remove(),t.rate(n,_,"up")}),Y.addEventListener("click",()=>{if(se("down"),t.rate(n,_,"down"),g.querySelector(".sa-fin-note"))return;const G=e.createElement("form");G.className="sa-fin-note",O(G,_t()),g.appendChild(G);const lt=G.querySelector("input");lt.focus(),G.addEventListener("submit",Qn=>{Qn.preventDefault();const ct=lt.value.trim();t.rate(n,_,"down",ct),G.replaceWith(v(ct))}),G.querySelector(".sa-fin-note-person")?.addEventListener("click",()=>{G.replaceWith(k("",void 0,"pending")),z(g)})})}const L=($.follow_up_question||"").trim(),M=($.message||"").trim(),W=L&&M&&L.replace(/\s+/g," ").toLowerCase()===M.replace(/\s+/g," ").toLowerCase();if(L&&!W){const w=e.createElement("button");w.type="button",w.className="sa-fin-followup",w.textContent=L,w.title="Ask this",w.addEventListener("click",()=>{w.remove(),f&&S(L,f,void 0)}),g.appendChild(w)}return g}async function z($){const g=f;if(!g)return;if(!t.hasConversation()){const M="Ask your question first — a person picks up from the conversation.";g.appendChild(h("sa-fin-msg-bot",M)),d(M);return}const C=$?.querySelector(".sa-fin-person"),_=[...a.values()].reverse().find(M=>g.contains(M));if(p||_){C?.remove(),_&&R(_);return}p=!0;const L=k("",void 0,"pending");C?C.replaceWith(L):g.appendChild(L),g.scrollTop=g.scrollHeight;try{const M=await t.requestPerson(n);if(!f)return;if(!M||!M.ticket_id){L.classList.remove("sa-fin-person"),L.textContent=Z,d(Z);return}const W=a.get(M.ticket_id);if(W&&g.contains(W)){L.remove(),R(W);return}L.replaceWith(k(M.ticket_id,M.message,M.human_available?"here":"email")),g.scrollTop=g.scrollHeight}finally{p=!1}}function R($){$.scrollIntoView?.({block:"nearest"}),$.querySelector("input")?.focus()}async function S($,g,C){if(!$||r)return;H=!0;const _=e.createElement("div");_.className="sa-fin-msg-user-wrap";const L=e.createElement("div");L.className="sa-fin-msg-user",L.textContent=$,_.appendChild(L),g.appendChild(_),await m($,g,C)}function T(){if(u)return;let $=!1;u=()=>{$=!0},(async()=>{if(!H&&f&&t.hasConversation())D(f);else for(const g of await t.catchUp(n)??[])N(g);$||(u=t.openReplyChannel(n,N,()=>!!e.defaultView))})()}function P(){u?.(),u=null}return{bubble:h,busy:()=>r,stop:b,requestPerson:()=>z(null),attach($){f=$},send:S,startLive:T,stopLive:P,hasConversation:()=>t.hasConversation(),reset(){if(r)return!1;const $=!!u;return P(),t.forget(),s.clear(),a.clear(),H=!0,f&&(f.textContent=""),$&&T(),!0}}}const Fe="sa_widget_privacy_seen";function Ue(e){const t=e.querySelector(".sa-fin-privacy");if(!t)return;const n=e.ownerDocument.defaultView?.localStorage;try{if(n?.getItem(Fe)){t.remove();return}}catch{}t.querySelector(".sa-fin-privacy-x")?.addEventListener("click",()=>{t.remove();try{n?.setItem(Fe,"1")}catch{}})}function Ye(e,t,n,i,o=1){const r=e.defaultView;if(!r)return;const c=[["t",0,1]];(o>1||!n)&&c.push(["l",-1,0],["tl",-1,1]),(o>1||n)&&c.push(["r",1,0],["tr",1,1]);for(const[a,p,u]of c){const f=e.createElement("div");f.className=`sa-rz ${a}`,f.setAttribute("aria-hidden","true"),t.appendChild(f),f.addEventListener("pointerdown",s=>{s.preventDefault(),f.setPointerCapture(s.pointerId);const l={x:s.screenX,y:s.screenY,w:r.innerWidth,h:r.innerHeight};t.classList.add("resizing"),t.style.cursor=r.getComputedStyle(f).cursor,f.onpointermove=d=>i(l.w+(d.screenX-l.x)*p*o,l.h+(l.y-d.screenY)*u),f.onpointerup=f.onlostpointercapture=()=>{f.onpointermove=f.onpointerup=f.onlostpointercapture=null,t.classList.remove("resizing"),t.style.cursor=""}})}}function Zt(e,t,n,i,o,r){const a=e.createElement("div");a.className="sa-fin-header",O(a,Lt(n.agentName));const p=()=>{i.stopLive(),o()};a.querySelector(".sa-close-btn")?.addEventListener("click",p),t.appendChild(a);const u=e.createElement("div");u.className="sa-fin-messages";const f=e.createElement("div"),s=()=>{n.greeting&&u.appendChild(i.bubble("sa-fin-msg-bot",n.greeting,void 0)),O(f,Mt(n)),u.appendChild(f)};s(),i.attach(u),i.startLive();const l=e.createElement("div");l.className="sa-fin-input-container",O(l,Dt(n)),Ue(l);const d=e.createElement("div");d.className="sa-fin-footer-notice",O(d,Me(n));const h=e.createElement("div");h.className="sa-fin-well",h.append(u,d,l),t.append(h);const m=l.querySelector("input"),b=l.querySelector(".sa-fin-send-btn");i.hasConversation()&&(m.placeholder=te),r&&Ye(e,t,n.position==="bottom-left",r),d.querySelector(".sa-fin-person-link")?.addEventListener("click",()=>{f.remove(),i.requestPerson()});const y=x=>{!x||i.busy()||(m.placeholder=te,f.remove(),i.send(x,u,void 0))};f.addEventListener("click",x=>{const k=x.target.closest(".sa-fin-suggestion");k&&y(k.textContent??"")}),a.querySelector(".sa-fin-new")?.addEventListener("click",()=>{i.reset()&&(m.placeholder=n.placeholder,s(),m.focus())}),m.addEventListener("input",()=>{const x=m.value.trim().length>0;b.classList.toggle("active",x),b.classList.toggle("inactive",!x),b.disabled=!x&&!i.busy()});const v=()=>{const x=m.value.trim();!x||i.busy()||(m.value="",b.className="sa-fin-send-btn inactive",b.disabled=!0,y(x))};return m.addEventListener("keydown",x=>{x.key==="Enter"&&!x.shiftKey&&(x.preventDefault(),v())}),b.addEventListener("click",()=>i.busy()?i.stop():v()),{element:t,close:p,resume:i.startLive,suspend:i.stopLive}}const Qt=8e3,en=new Set(["not-allowed","service-not-allowed","audio-capture","network","language-not-supported"]),Ve=(e,t)=>[e.trim(),t.trim()].filter(Boolean).join(" ");function tn(e,t,n,i,o){let r=!1,c=null,a="",p;const u=(l=!1)=>{if(!r)return;r=!1,clearTimeout(p),i(!1);const d=c;l?(c=null,d?.abort()):d?.stop()},f=()=>{clearTimeout(p),p=setTimeout(()=>u(),Qt)},s=()=>{const l=new e;c=l,l.lang=n,l.continuous=!0,l.interimResults=!0;let d="";l.onresult=h=>{c===l&&(d=Array.from(h.results).map(m=>m[0]?.transcript??"").join(" ").replace(/\s+/g," "),t.value=Ve(a,d).slice(0,2e3),o(),f())},l.onerror=h=>{en.has(h.error)&&u()},l.onend=()=>{if(c===l){if(a=Ve(a,d),r){s();return}c=null,t.focus()}};try{l.start()}catch{u(!0)}};return{toggle(){if(r){u();return}r=!0,a=t.value,i(!0),f(),s()},stop:u}}function nn(e,t,n,i,o,r,c){let a="collapsed";O(e,Tt(t)),Ue(e);const p=e.querySelector(".sa-sb-pill"),u=e.querySelector(".sa-sb-input"),f=e.querySelector(".sa-close-btn"),s=e.querySelector(".sa-fin-messages"),l=e.querySelector(".sa-sb-jump"),d=Array.from(e.querySelectorAll(".sa-sb-suggestion")),h=e.querySelector(".sa-sb-mic"),m=window,b=m.SpeechRecognition||m.webkitSpeechRecognition,y=h&&b?tn(b,u,document.documentElement.lang||"en-US",w=>h.classList.toggle("listening",w),()=>{z(),u.scrollTop=u.scrollHeight}):null,v=()=>{t.greeting&&s.appendChild(n.bubble("sa-fin-msg-bot",t.greeting))};v(),n.attach(s),c&&Ye(e.ownerDocument,e.querySelector(".sa-sb-card"),!1,c,2);let x=n.hasConversation();x&&u&&(u.placeholder=te);const k=w=>{x=!0,n.send(w,s,void 0)},E=()=>{const w=s.scrollHeight-s.scrollTop-s.clientHeight;l.classList.toggle("visible",w>48)};s.addEventListener("scroll",E),l.addEventListener("click",w=>{w.stopPropagation(),s.scrollTo({top:s.scrollHeight,behavior:"smooth"})});let A=!1,N=!0;const H=w=>{A=w,e.classList.toggle("greeting",w),r?.(a,w)};let D=0;const j=()=>{const w=D;return u.style.height="",a!=="collapsed"&&u.value&&(u.style.height=`${u.scrollHeight}px`),D=u.offsetHeight,p.classList.toggle("sa-sb-multi",D>40),D!==w},z=()=>{j()&&r?.(a,A)},R=w=>{a=w,A=!1,e.classList.remove("collapsed","greeting","primed","expanded"),e.classList.add(w),j(),r?.(w,!1)},S=()=>{N=!1,A&&H(!1)};N&&t.greeting&&H(!0),N&&setTimeout(()=>{N&&(N=!1,R(ue(t).length?"primed":"collapsed"))},3e3);const T=()=>{if(N=!1,a!=="expanded"){if(x){_(),u.focus();return}R("primed"),u.focus()}},P=3e4;let $=null;const g=()=>{$&&(clearTimeout($),$=null),n.startLive()},C=()=>{$&&clearTimeout($),$=setTimeout(()=>{$=null,n.stopLive()},P)},_=w=>{N=!1,a!=="expanded"&&(R("expanded"),g(),o?.()),w&&(y?.stop(!0),k(w))},L=()=>{N=!1,y?.stop(!0),R("collapsed"),x?C():n.stopLive(),u.blur(),x&&(u.placeholder=te),i()},M=()=>{const w=u.value.trim();return u.value="",z(),w};e.addEventListener("pointerdown",w=>{const I=w.target;if(!I.closest(".sa-sb-greet")){if(a!=="collapsed"&&!I.closest(".sa-sb-card, .sa-sb-suggestion, .sa-sb-pill")){L();return}if(a==="collapsed"&&!I.closest(".sa-sb-card, .sa-sb-suggestion")){if(A&&!I.closest(".sa-sb-pill")){S();return}T()}}}),e.querySelectorAll(".sa-fin-person-link").forEach(w=>w.addEventListener("click",I=>{I.preventDefault(),I.stopPropagation(),_(),n.requestPerson()})),p.addEventListener("click",T),e.querySelector(".sa-sb-greet")?.addEventListener("click",T),u.addEventListener("focus",T),u.addEventListener("input",z),h&&y?(h.addEventListener("click",w=>{w.stopPropagation(),T(),y.toggle()}),u.addEventListener("input",()=>y.stop(!0))):h?.remove();const W=()=>{if(n.busy())return;y?.stop(!0);const w=M();w?_(w):T()};p.addEventListener("submit",w=>{w.preventDefault(),W()}),p.querySelector(".sa-sb-submit")?.addEventListener("click",w=>{n.busy()&&(w.preventDefault(),n.stop())}),u.addEventListener("keydown",w=>{w.key==="Enter"&&!w.shiftKey&&(w.preventDefault(),W())});for(const w of d)w.addEventListener("click",I=>{I.preventDefault(),I.stopPropagation(),_((w.textContent||"").trim())});return f.addEventListener("click",w=>{w.stopPropagation(),L()}),e.querySelector(".sa-fin-new")?.addEventListener("click",()=>{n.reset()&&(x=!1,u.placeholder=t.placeholder,v(),E(),u.focus())}),{element:e,close:()=>{a!=="collapsed"?L():S()},resume:n.startLive,suspend:n.stopLive}}function on(e,t,n,i,o,r,c){const a=n.layout==="search-bar",p=e.createElement("div");p.className=a?"sa-panel-searchbar collapsed":"sa-panel-fin";const u=Jt(e,t,n.agentId,f=>{p.querySelectorAll(".sa-fin-new").forEach(s=>{s.disabled=f}),p.querySelectorAll(".sa-fin-send-btn, .sa-sb-submit").forEach(s=>{s.classList.toggle("sa-stop",f),s.setAttribute("aria-label",f?"Stop":"Send"),s.disabled=!f&&s.classList.contains("inactive")})},n);return a?nn(p,n,u,i,o,r,c):Zt(e,p,n,u,i,c)}const rn=/^((?!chrome|android).)*safari/i,sn='<svg><filter id="sa-widget-goo-f"><feGaussianBlur stdDeviation="5"/><feColorMatrix values="1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 18 -15" result="g"/><feComposite in="SourceGraphic" in2="g" operator="atop"/></filter></svg>';function an(e){return!rn.test(e.navigator.userAgent)&&!e.matchMedia("(prefers-reduced-motion: reduce)").matches}const ln=e=>1-Math.exp(-8.38*e)*(Math.cos(6.283*e)+1.333*Math.sin(6.283*e)),cn=e=>e<.5?2*e*e:1-2*(1-e)**2;function dn(e,t,n,i,o){const r=[-9,-9,n+10,n+10,n/2+5],c=[-14,n+11,n+20,n+20,n/2+10],a=[-5,-5,i+10,o+10,27],[p,u,f]=t?[r,c,a]:[a,c,r],s=t?.25:.6,l=e<s,d=l?e/s:(e-s)/(1-s),h=e>=1?1:l||!t?cn(d):ln(d),m=l?p:u,b=l?u:f,y=m.map((N,H)=>N+(b[H]-N)*h),[v,x,k,E,A]=y;return{shape:y,clip:[o-(x+E-5),v+5,x+5,i-(v+k-5),A-5].map(N=>Math.max(0,N)),show:t?Math.min(1,Math.max(0,(e-.27)/.13)):Math.max(0,1-e/.2),twin:Math.min(1,(t?1-e:e)/.6)}}function un(e,t,n,i,o,r){const c=e.defaultView??window,a=e.createElement("div");a.id="sa-widget-goo";const p=t.offsetWidth,u=t.offsetHeight;a.style.width=`${p}px`,a.style.height=`${u}px`,O(a,`${sn}<div></div><div></div>`);const[f,s]=Array.from(a.querySelectorAll("div")),l=i.position==="bottom-left",d=(v,x)=>t.style.setProperty(v,x,"important"),h=()=>{for(const v of["clip-path","opacity","box-shadow"])t.style.removeProperty(v);n&&(n.style.opacity="")};let m=!1,b=0;const y=v=>{if(m)return;const x=b?Math.min(1,Math.max(0,(v-b)/(o?700:500))):0,k=dn(x,o,i.size,p,u),[E,A,N,H,D]=k.shape,[j,z,R,S,T]=k.clip;if(s.style.cssText=`${l?"left":"right"}:${E}px;bottom:${A}px;width:${N}px;height:${H}px;border-radius:${D}px`,f.style.transform=`scale(${k.twin})`,d("clip-path",`inset(${j}px ${l?S:z}px ${R}px ${l?z:S}px round ${T}px)`),d("opacity",`${k.show}`),n&&(n.style.opacity=`${1-k.show}`),i.panelSurface==="glass"&&(a.style.opacity=`${1-k.show}`),x<1){c.requestAnimationFrame(P=>{b||(b=c.performance.now()),y(P)});return}h(),a.style.opacity="",a.classList.add("done"),setTimeout(()=>a.remove(),300),r()&&n&&(n.style.display="none")};return n&&!o&&(n.style.display=""),d("box-shadow","none"),e.body.appendChild(a),y(0),()=>{m=!0,h(),a.remove()}}function pn(e,t,n){const i=e.defaultView??window,o=e.createElement("div");o.id="sa-widget-glass",e.body.appendChild(o);const r=()=>{const a=t.getBoundingClientRect(),p=[["left",a.left+n.offsetLeft],["top",a.top+n.offsetTop],["width",n.offsetWidth],["height",n.offsetHeight]];for(const[u,f]of p)o.style.setProperty(u,`${f}px`,"important")},c=new(n.ownerDocument.defaultView??i).ResizeObserver(r);return c.observe(n),i.addEventListener("resize",r),{show(a){r(),o.classList.toggle("open",a)},remove(){c.disconnect(),i.removeEventListener("resize",r),o.remove()}}}function fn(e,t){const n=`fill="none" stroke="${t}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"`;switch(e){case"chat":return`<svg viewBox="0 0 24 24" ${n}><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`;case"smiley":return`<svg viewBox="0 0 24 24" ${n}><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>`;case"arrow-up":return`<svg viewBox="0 0 24 24" ${n}><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;case"grid":return`<svg viewBox="0 0 24 24" ${n}><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>`;case"lines":return`<svg viewBox="0 0 24 24" fill="${t}"><rect x="5" y="4" width="14" height="1.5" rx="0.5"/><rect x="5" y="8" width="14" height="1.5" rx="0.5"/><rect x="5" y="12" width="14" height="1.5" rx="0.5"/><rect x="5" y="16" width="14" height="1.5" rx="0.5"/><rect x="5" y="20" width="14" height="1.5" rx="0.5"/></svg>`;default:return""}}function Ke(){return typeof window.matchMedia=="function"?window.matchMedia("(prefers-reduced-motion: reduce)"):null}const me=["M50 18C67.7 18 82 32.3 82 50C82 67.7 67.7 82 50 82C32.3 82 18 67.7 18 50C18 32.3 32.3 18 50 18Z","M50 16C68.8 16 80.5 33.2 80.5 50C80.5 66.8 67.1 81 50 81C32.9 81 16.5 68.5 16.5 50C16.5 31.5 31.2 16 50 16Z","M50 19.5C66.8 19.5 83.5 31.5 83.5 50C83.5 68.5 68.8 84 50 84C31.2 84 19 67.1 19 50C19 32.9 33.2 19.5 50 19.5Z","M50 17C68.2 17 82.5 32.1 82.5 50C82.5 67.9 66.8 80.5 50 80.5C33.2 80.5 17 68.2 17 50C17 31.8 31.8 17 50 17Z"],Xe='<animate attributeName="ry" dur="7s" repeatCount="indefinite" keyTimes="0;0.93;0.955;0.98;1" values="7.5;7.5;0.6;7.5;7.5" calcMode="linear"/>';function hn(e){const t=`<animate attributeName="d" dur="14s" repeatCount="indefinite" calcMode="spline" keyTimes="0;0.25;0.5;0.75;1" keySplines="0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1" values="${me.join(";")};${me[0]}"/>`;return`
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
d="${me[0]}">${t}</path>
<g id="sa-widget-blob-face">
<ellipse class="sa-blob-eye" cx="41" cy="47" rx="5.5" ry="7.5" fill="#fff">${Xe}</ellipse>
<ellipse class="sa-blob-eye" cx="59" cy="47" rx="5.5" ry="7.5" fill="#fff">${Xe}</ellipse>
<path d="M43.5 61Q50 66.5 56.5 61" stroke="#fff" stroke-width="2.4"
stroke-linecap="round" fill="none" opacity="0.95"/>
</g>
</svg>
</div>
`}function gn(e){const t=e.querySelector("#sa-widget-blob-svg");if(!t?.pauseAnimations)return;const n=o=>{o?(t.setCurrentTime(0),t.pauseAnimations()):t.unpauseAnimations()},i=Ke();n(i?.matches===!0),i?.addEventListener?.("change",o=>n(o.matches))}function mn(e,t){const n=e.defaultView??window,i=t.querySelector("#sa-widget-blob-face");if(!i)return;const o=3.5,r=m=>Math.max(-o,Math.min(o,m)),c=(m,b)=>i.setAttribute("transform",`translate(${r(m).toFixed(2)}, ${r(b).toFixed(2)})`),a=Ke(),p=()=>a?.matches===!0;if(!("ontouchstart"in n||n.navigator.maxTouchPoints>0)){e.addEventListener("mousemove",m=>{if(p())return;const b=t.getBoundingClientRect(),y=(m.clientX-(b.left+b.width/2))/(n.innerWidth/2),v=(m.clientY-(b.top+b.height/2))/(n.innerHeight/2);c(y*o,v*o)});return}let f=Math.random()*Math.PI*2,s=Math.random()*Math.PI*2,l=!1;const d=()=>{if(p()){l=!1;return}f+=.008,s+=.006,c(Math.sin(f)*o*.7+Math.sin(f*2.3)*o*.3,Math.cos(s)*o*.5+Math.sin(s*1.7)*o*.2),n.requestAnimationFrame(d)},h=()=>{l||p()||(l=!0,n.requestAnimationFrame(d))};h(),a?.addEventListener?.("change",h)}const be="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",oe="ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace";function bn(e){return`
.sa-fin-work,.sa-fin-trail{font:12px/18px ${oe};letter-spacing:0;color:${e.textMuted};}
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
max-width:100%;padding:4px 0;border-radius:0;
background:none;color:${e.text};overflow-wrap:anywhere;animation:sa-in 0.2s ease-out;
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
font:12.5px ${oe};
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
max-width:85%;padding:10px 16px;border-radius:20px;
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
`}const Je="blur(24px) saturate(180%)",wn={light:{frame:"rgba(250,250,251,0.58)",edge:"rgba(255,255,255,0.65)",well:"rgba(255,255,255,0.42)",bubble:"rgba(255,255,255,0.66)"},dark:{frame:"rgba(22,22,26,0.55)",edge:"rgba(255,255,255,0.12)",well:"rgba(8,8,10,0.28)",bubble:"rgba(255,255,255,0.09)"}};function yn(e){const t=wn[e];return`
    .sa-panel-fin, .sa-sb-card { background: ${t.frame}; border-color: ${t.edge}; }
    .sa-fin-well { background: ${t.well}; border-color: ${t.edge}; }
    .sa-fin-privacy { background: ${t.bubble}; }
    .sa-fin-work, .sa-fin-trail { color: inherit; }
  `}function vn(){return`
    #sa-widget-iframe:not(.search-bar-mode), #sa-widget-glass {
      -webkit-backdrop-filter: ${Je}; backdrop-filter: ${Je};
    }
    #sa-widget-glass {
      position: fixed; z-index: 2147483646; margin: 0; padding: 0; border: 0;
      border-radius: 22px; pointer-events: none;
      opacity: 0; visibility: hidden; transform-origin: 50% 100%; transform: translateY(8px) scale(0.98);
      transition: opacity 0.2s ease, transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1), visibility 0s 0.3s;
    }
    #sa-widget-glass.open { opacity: 1; visibility: visible; transform: none; transition-delay: 0.06s, 0s, 0s; }
  `}const $n={surface:"#090a0f",surfaceAlt:"#131316",frame:"#131316",well:"#0b0b0e",raised:"#1f1f23",chip:"#1c1c20",chipHover:"#27272c",field:"#18181b",border:"rgba(255,255,255,0.09)",borderSubtle:"rgba(255,255,255,0.06)",borderStrong:"rgba(255,255,255,0.22)",text:"#e4e4e7",textStrong:"#fafafa",textMuted:"#a1a1aa",textFaint:"#76767f",chipShadow:"0 1px 2px rgba(0,0,0,0.3), 0 6px 16px rgba(0,0,0,0.3)",hoverWash:"rgba(255,255,255,0.07)",focusRing:"rgba(255,255,255,0.55)",scrollThumb:"rgba(255,255,255,0.15)",prompt:"#56c271",ink:"#f4f4f5",onInk:"#0b0c10"},kn={surface:"#ffffff",surfaceAlt:"#ffffff",frame:"#f4f4f5",well:"#ffffff",raised:"#f4f4f5",chip:"#ffffff",chipHover:"#f4f4f5",field:"#ffffff",border:"rgba(0,0,0,0.08)",borderSubtle:"rgba(0,0,0,0.06)",borderStrong:"rgba(0,0,0,0.2)",text:"#27272a",textStrong:"#09090b",textMuted:"#6b6b74",textFaint:"#8e8e98",chipShadow:"0 1px 2px rgba(0,0,0,0.05), 0 4px 12px rgba(0,0,0,0.07)",hoverWash:"rgba(0,0,0,0.05)",focusRing:"rgba(0,0,0,0.45)",scrollThumb:"rgba(0,0,0,0.15)",prompt:"#1a7f37",ink:"#18181b",onInk:"#fafafa"};function Sn(e){const t=e.trim().replace(/^#/,""),n=t.length===3?t.split("").map(o=>o+o).join(""):t;if(!/^[0-9a-f]{6}$/i.test(n))return .2;const i=o=>{const r=parseInt(n.slice(o,o+2),16)/255;return r<=.03928?r/12.92:((r+.055)/1.055)**2.4};return .2126*i(0)+.7152*i(2)+.0722*i(4)}function Ze(e){return Sn(e)>.3?"#0f1115":"#ffffff"}function En(e,t){const n=(o,r)=>parseInt(o.slice(1+r*2,3+r*2),16);return`#${[0,1,2].map(o=>Math.round((n(e,o)+n(t,o))/2)).map(o=>o.toString(16).padStart(2,"0")).join("")}`}function xe(e){const t=e.theme==="dark"?$n:kn,n=e.color2??e.color1,i=n.toLowerCase()!==e.color1.toLowerCase();return{...t,theme:e.theme,accent:e.color1,onAccent:Ze(i?En(e.color1,n):e.color1),accentBlend:i?`linear-gradient(135deg, ${e.color1}, ${n})`:e.color1,accentSoft:Cn(e.color1,e.theme==="dark"?.22:.16),send:n,onSend:Ze(n)}}function Cn(e,t){const n=/^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(e.trim());if(!n)return`rgba(127,127,127,${t})`;let i=n[1];i.length===3&&(i=i.split("").map(a=>a+a).join(""));const[o,r,c]=[0,2,4].map(a=>parseInt(i.slice(a,a+2),16));return`rgba(${o},${r},${c},${t})`}function Qe(e,t,n){return`
    ${e} {
      width: 32px; height: 32px; border-radius: 50%; flex-shrink: 0;
      display: flex; align-items: center; justify-content: center;
      color: ${n.onSend}; background: ${n.send}; box-shadow: inset 0 0 0 1px ${n.border};
      transition: background-color 0.15s, color 0.15s, opacity 0.15s;
    }
    ${e}:hover { opacity: 0.88; }
    ${t}:not(.sa-stop) { background: ${n.send}; color: ${n.onSend}; opacity: 0.6; box-shadow: inset 0 0 0 1px ${n.border}; cursor: default; }
  `}function An(e,t,n){return`
.sa-panel-searchbar{
height:100%;color:${e.text};
overflow:hidden;display:flex;flex-direction:column;
justify-content:flex-end;position:relative;
}
.sa-sb-card{
transform-origin:50% 100%;
transition:opacity 0.15s ease-out,visibility 0s 0.15s;
}
.collapsed .sa-sb-card,.primed .sa-sb-card{
opacity:0;visibility:hidden;pointer-events:none;
position:absolute;left:0;right:0;top:0;bottom:${n.barHeight+12}px;
transform:none;
transition:opacity 0.15s ease-out,visibility 0s 0.15s;
}
.collapsed .sa-sb-suggestions,.expanded .sa-sb-suggestions{display:none !important;}
.expanded .sa-sb-card{
opacity:1;visibility:visible;transform:none;
transition:opacity 0.25s cubic-bezier(0.2,0,0,1),transform 0.35s cubic-bezier(0.2,0,0,1);
transition-delay:0.06s;
}
.expanded{padding:2px 2px 18px;}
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
.sa-sb-foot{flex-shrink:0;text-align:center;font-size:11px;line-height:1.4;padding:6px 12px 6px;color:${t.textMuted};}
.sa-sb-pill{
width:100%;min-height:${n.barHeight}px;flex-shrink:0;
padding:${(n.barHeight-35)/2}px ${(n.barHeight-35)/2}px ${(n.barHeight-35)/2}px 20px;
display:flex;align-items:center;gap:8px;cursor:pointer;
background:${e.surface};border:1px solid ${e.accent};border-top:1.5px solid ${e.accent};border-radius:${Math.round(n.barHeight/2)+1}px;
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
${Qe(".sa-sb-submit",".sa-panel-searchbar.expanded .sa-sb-input:placeholder-shown + .sa-sb-actions .sa-sb-submit",e)}
.sa-sb-actions{display:flex;align-items:center;gap:4px;flex-shrink:0;}
.sa-sb-multi .sa-sb-actions{align-self:flex-end;}
.sa-sb-pill .sa-fin-prompt{margin-top:3px;color:${e.prompt};}
.sa-sb-multi .sa-fin-prompt{align-self:flex-start;margin-top:10px;}
.sa-sb-card{
flex:1;min-height:0;margin-bottom:12px;padding:0 6px 7px;
display:flex;flex-direction:column;position:relative;overflow:hidden;
background:${t.frame};color:${t.text};
border:1px solid ${t.border};border-radius:22px;
box-shadow:0 0 0 1px rgba(0,0,0,0.04);
}
.sa-sb-jump{
position:absolute;left:50%;bottom:24px;transform:translate(-50%,8px);
width:32px;height:32px;border-radius:50%;border:1px solid ${t.border};
background:${t.surfaceAlt};color:${t.textStrong};
display:flex;align-items:center;justify-content:center;
box-shadow:${t.chipShadow};opacity:0;pointer-events:none;
transition:opacity 0.18s,transform 0.18s,background-color 0.15s;
}
.sa-sb-jump.visible{opacity:1;pointer-events:auto;transform:translateX(-50%);}
.sa-sb-jump:hover{background:${t.raised};}
`}function Tn(e){const t=xe(e),n=xe({...e,theme:e.barTheme??e.theme});return`
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0;}
.sa-sr{position:fixed;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;}
body{
font:14px/1.5 ${be};letter-spacing:-0.006em;
background:transparent;overflow:hidden;
-webkit-font-smoothing:antialiased;
}
button,input,textarea{font:inherit;color:inherit;letter-spacing:inherit;}
button{background:none;border:0;cursor:pointer;}
button:focus-visible{outline:2px solid ${t.focusRing};outline-offset:1px;}
.sa-panel-fin{
height:100%;display:flex;flex-direction:column;position:relative;overflow:hidden;
background:${t.frame};color:${t.text};
border:1px solid ${t.border};border-radius:22px;
box-shadow:0 0 0 1px rgba(0,0,0,0.04);
padding:0 6px 6px;
}
.sa-rz{position:absolute;z-index:3;top:0;left:0;width:6px;height:100%;cursor:ew-resize;touch-action:none;}
.sa-rz.r,.sa-rz.tr{left:auto;right:0;}
.sa-rz.t{width:100%;height:6px;cursor:ns-resize;}
.sa-rz.tl,.sa-rz.tr{width:14px;height:14px;cursor:nwse-resize;}
.sa-rz.tr{cursor:nesw-resize;}
.resizing{user-select:none;}
.resizing *{cursor:inherit;}
${An(n,t,e)}
${Ln(t)}
${e.panelSurface==="glass"?yn(e.theme):""}
@keyframes sa-in{from{opacity:0;transform:translateY(4px);}}
@keyframes sa-caret{50%{opacity:0;}}
@media (prefers-reduced-motion:reduce){
*{animation:none !important;transition:none !important;}
}
`}function Ln(e){return`
.sa-fin-header{display:flex;align-items:center;gap:12px;flex-shrink:0;padding:6px 2px 6px 10px;}
.sa-fin-header-left{display:flex;min-width:0;flex:1;font:13px/1.2 ${oe};letter-spacing:0;}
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
background:${e.surface};
border:1px solid ${e.accent};border-top:1.5px solid ${e.accent};
border-radius:999px;
box-shadow:0 1px 2px rgba(0,0,0,0.04);
transition:border-color 0.15s,box-shadow 0.15s;
}
.sa-fin-input-pill:focus-within{
border-color:${e.accent};
box-shadow:0 0 0 1.5px ${e.accent},0 2px 8px rgba(0,0,0,0.08);
}
.sa-fin-prompt{color:${e.prompt};font:600 15px/1 ${oe};opacity:0.85;transition:opacity 0.15s;}
.sa-fin-input-pill:focus-within .sa-fin-prompt,.sa-sb-pill:focus-within .sa-fin-prompt{opacity:1;}
.sa-fin-input-pill input{
flex:1;min-width:0;background:none;border:0;outline:none;
font:500 14px/1.4 ${be};letter-spacing:-0.006em;color:${e.textStrong};padding:8px 0;
}
.sa-fin-input-pill input::placeholder{color:${e.textMuted};font-weight:400;}
${Qe(".sa-fin-send-btn",".sa-fin-send-btn.inactive",e)}
.sa-fin-send-btn{width:36px;height:36px;}
.sa-stop svg{display:none;}
.sa-stop::before{content:'';width:10px;height:10px;border-radius:2px;background:currentColor;}
.sa-fin-footer-notice{
flex-shrink:0;text-align:center;font-size:11px;line-height:1.4;
color:${e.textMuted};padding:8px 8px 2px;
border-top:1px solid ${e.border};
}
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
`}function Mn(e,t,n){const i=e.size;return`
#sa-widget-goo{
position:fixed;${n}
z-index:2147483646;pointer-events:none;
filter:url(#sa-widget-goo-f) drop-shadow(0 8px 20px rgba(0,0,0,0.16));
}
#sa-widget-goo.done{opacity:0;transition:opacity 0.25s;}
#sa-widget-goo svg{position:absolute;width:0;height:0;}
#sa-widget-goo div{
position:absolute;${e.position==="bottom-left"?"left":"right"}:-9px;bottom:-9px;margin:0;
width:${i+10}px;height:${i+10}px;border-radius:50%;background:${t.frame};
}
`}const et="circle(50% at 50% 50%)",_n={aurora:"linear-gradient(135deg,#a78bfa 0%,#60a5fa 30%,#34d399 60%,#a78bfa 100%)",sunset:"linear-gradient(135deg,#f97316 0%,#ec4899 50%,#8b5cf6 100%)",ocean:"linear-gradient(135deg,#0ea5e9 0%,#6366f1 50%,#8b5cf6 100%)",neon:"linear-gradient(135deg,#22d3ee 0%,#a855f7 50%,#f43f5e 100%)",candy:"linear-gradient(135deg,#f472b6 0%,#c084fc 50%,#818cf8 100%)",emerald:"linear-gradient(135deg,#10b981 0%,#059669 50%,#047857 100%)",midnight:"linear-gradient(135deg,#1e1b4b 0%,#312e81 50%,#4338ca 100%)",fire:"linear-gradient(135deg,#ef4444 0%,#f97316 50%,#eab308 100%)",frost:"linear-gradient(135deg,#e0f2fe 0%,#bae6fd 30%,#93c5fd 60%,#bfdbfe 100%)"};function Nn(e){switch(e.style){case"solid":return`background:${e.color1};`;case"glass":return`background:${e.color1}44;backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border:1px solid ${e.color1}55;`;case"liquid-glass":return`
background:linear-gradient(135deg,rgba(255,255,255,0.15) 0%,rgba(255,255,255,0.05) 100%);
backdrop-filter:blur(24px) saturate(1.8);
-webkit-backdrop-filter:blur(24px) saturate(1.8);
border:1.5px solid rgba(255,255,255,0.25);
box-shadow:inset 0 1px 2px rgba(255,255,255,0.3),inset 0 -1px 2px rgba(0,0,0,0.05),0 8px 32px rgba(0,0,0,0.08);
`;case"blob":return"background:transparent;";default:return`background:${_n[e.style]||`linear-gradient(135deg,${e.color1},${e.color2})`};`}}function Q(e,t,n=0){return e==="bottom-left"?`bottom:${t+n}px;left:${t}px;right:auto;`:`bottom:${t+n}px;right:${t}px;left:auto;`}function tt(e){return e.replace(/;/g," !important;")}function Hn(e){const t=e.style==="blob",n=e.style==="liquid-glass",i=xe(e),o=e.position==="bottom-left";return`
#sa-widget-bubble{
position:fixed;${Q(e.position,e.offset)}
width:${e.size}px;
height:${e.size}px;
z-index:2147483647;cursor:pointer;
transition:transform 0.2s cubic-bezier(0.2,0.8,0.2,1);
-webkit-tap-highlight-color:transparent;
${e.shadow&&!t?"filter:drop-shadow(0 1px 2px rgba(0,0,0,0.12)) drop-shadow(0 8px 20px rgba(0,0,0,0.14));":""}
${t?"animation:sa-blob-float 3s ease-in-out infinite;":""}
}
#sa-widget-bubble:hover{transform:scale(1.05);}
#sa-widget-bubble:active{transform:scale(0.96);}
#sa-widget-bubble:focus-visible{outline:2px solid ${e.color1};outline-offset:4px;}
${t?`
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
${n?"border-radius:50%;":`clip-path:${et};`}
${Nn(e)}
display:flex;align-items:center;justify-content:center;
position:relative;overflow:hidden;
}
`}
${n?`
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
position:fixed;${Q(e.position,e.offset,e.size+12)}
z-index:2147483646;box-sizing:border-box;margin:0;
max-width:min(320px,calc(100vw - ${e.offset*2+8}px));padding:7px 14px;border-radius:999px;
background:${i.chip};color:${i.textStrong};border:1px solid ${i.border};box-shadow:${i.chipShadow};
font:500 13px/1.5 ${be};letter-spacing:-0.006em;text-align:left;cursor:pointer;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
transform-origin:${o?"left":"right"} bottom;
animation:sa-greet-in 0.32s cubic-bezier(0.2,0.8,0.2,1);
transition:opacity 0.25s ease,transform 0.25s ease;
}
#sa-widget-greet.out{opacity:0;transform:translateY(6px) scale(0.98);}
@keyframes sa-greet-in{from{opacity:0;transform:translateY(8px) scale(0.96);}}
${Mn(e,i,Q(e.position,e.offset+4))}
${e.rings?`
@keyframes sa-ring-pulse{
0%{transform:scale(1);opacity:0.4;}
100%{transform:scale(1.8);opacity:0;}
}
#sa-widget-ring-1,#sa-widget-ring-2{
position:fixed;${Q(e.position,e.offset)}
width:${e.size}px;height:${e.size}px;
z-index:2147483646;clip-path:${et};
background:${e.color1}22;pointer-events:none;
}
#sa-widget-ring-1{animation:sa-ring-pulse 2s cubic-bezier(0,0,0.2,1) infinite;}
#sa-widget-ring-2{animation:sa-ring-pulse 2.5s cubic-bezier(0,0,0.2,1) infinite;animation-delay:0.3s;}
`:""}
${tt(`
#sa-widget-iframe{
position:fixed;${Q(e.position,e.offset+4)}
margin:0;min-width:0;min-height:0;
width:min(${V.width}px,calc(100vw - ${e.offset*2+8}px));
height:${V.height}px;max-height:calc(100vh - ${e.offset*2+8}px);
border:none;z-index:2147483647;border-radius:22px;
box-shadow:0 4px 24px rgba(0,0,0,0.12),0 1px 4px rgba(0,0,0,0.06);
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
height:calc(100vh - 32px);
height:calc(100dvh - 32px);
max-height:98dvh;
border-radius:0;transform:translateX(-50%);
background:transparent;box-shadow:none;
}
@media (max-width:900px){
#sa-widget-iframe.search-bar-mode{width:calc(92vw + 48px);}
#sa-widget-iframe.search-bar-mode.primed{width:calc(92vw + 48px);height:${e.barHeight+216+48}px;}
#sa-widget-iframe.search-bar-mode.open{
bottom:0px;
width:92vw;
height:calc(100vh - 4vw);
height:calc(100dvh - 4vw);
max-height:calc(100dvh - 4vw);
}
}
`)}
@media (max-width:900px){
#sa-widget-iframe:not(.search-bar-mode){
left:4vw !important;
right:auto !important;
bottom:2vw !important;
width:92vw !important;
height:calc(100vh - 4vw) !important;
height:calc(100dvh - 4vw) !important;
max-height:calc(100dvh - 4vw) !important;
border-radius:22px !important;
transform-origin:center bottom !important;
}
}
${e.panelSurface==="glass"?tt(vn()):""}
@media (prefers-reduced-motion:reduce){
#sa-widget-bubble,#sa-widget-blob-svg,#sa-widget-ring-1,#sa-widget-ring-2,
#sa-widget-bubble-inner::before,#sa-widget-greet{animation:none !important;}
#sa-widget-greet{transition:none !important;}
#sa-widget-iframe:not(.search-bar-mode){transform:none !important;}
#sa-widget-iframe.search-bar-mode,#sa-widget-glass{transition:none !important;}
}
`}const nt="If this page sends a Content-Security-Policy, it must allow the widget script in script-src, the API in connect-src, 'unsafe-inline' in style-src, and, if it limits Trusted Types, the policy support-widget.",it=40,In=8,ot=12;function Pn(e){const t=ue(e).length,n=t?t*it+(t-1)*In+ot:0;return e.barHeight+8+n}function Dn(e){return e.barHeight+8+it+ot}function Rn(e,t){const n=e.createElement("div");return n.id="sa-widget-bubble",n.setAttribute("role","button"),n.setAttribute("tabindex","0"),n.setAttribute("aria-label",`Open ${t.agentName}`),O(n,t.style==="blob"?hn(t):`<div id="sa-widget-bubble-inner">
<div id="sa-widget-bubble-icon">${fn(t.icon,t.iconColor)}</div>
</div>`),e.body.appendChild(n),t.style==="blob"&&(gn(n),mn(e,n)),n}function qn({doc:e,design:t,agentId:n,api:i}){const o=e.defaultView??window,r=t.layout==="search-bar";let c=!1,a=!1,p=null,u=null;const f=e.createElement("style");f.id="sa-widget-styles",f.textContent=Hn(t),e.head.appendChild(f);const s=[];if(t.rings&&!r)for(const g of["sa-widget-ring-1","sa-widget-ring-2"]){const C=e.createElement("div");C.id=g,e.body.appendChild(C),s.push(C)}const l=r?null:Rn(e,t),d=e.createElement("iframe");d.id="sa-widget-iframe";const h=(g,C)=>d.style.setProperty(g,C,"important");r&&(d.classList.add("search-bar-mode"),h("width",`${t.barWidth+48}px`),h("max-width","calc(90vw + 48px)")),d.title=t.agentName;const m=r?"sa_widget_card_size":"sa_widget_panel_size",b=r?le:V,y=t.offset*2+8;let v;function x(g,C,_){const L=r?Math.min(le.maxWidth,o.innerWidth*.9):Math.min(o.innerWidth-y,Math.max(V.width,o.innerWidth*V.maxWidthShare)),M=r?Math.min(le.maxHeight,o.innerHeight*.85):o.innerHeight-y,W=Math.round(Math.min(L,Math.max(b.minWidth,g))),w=Math.round(Math.min(M,Math.max(b.minHeight,C)));if(h("width",`${W}px`),h("height",`${w}px`),_){h("transition","none"),clearTimeout(v),v=setTimeout(()=>h("transition",""),250);try{o.localStorage.setItem(m,`${W}x${w}`)}catch{}}}function k(){if(o.innerWidth<=900)return;let g=null;try{g=o.localStorage.getItem(m)}catch{}const C=/^(\d+)x(\d+)$/.exec(g||"");C&&x(Number(C[1]),Number(C[2]),!1)}r||k(),d.setAttribute("loading","lazy"),e.body.appendChild(d);function E(){if(!(a||!d.contentDocument))try{A(d.contentDocument)}catch(g){console.error(`[support-widget] stopped — ${nt} (${g instanceof Error?g.message:g})`),$()}}function A(g){const C=o.getComputedStyle(e.documentElement).colorScheme||"normal";g.documentElement.style.colorScheme=C,d.style.colorScheme=C;const _=g.createElement("style");_.textContent=Tn(t),g.head.appendChild(_),p=on(g,i,{...t,agentId:n},()=>{r?(c=!1,d.classList.remove("open")):D(!1)},()=>{c=!0,d.classList.add("open")},(M,W)=>{const w=M==="primed"||W,I=(g.querySelector(".sa-sb-pill")?.offsetHeight??0)-t.barHeight;if(d.classList.toggle("primed",w),d.classList.toggle("open",M==="expanded"),u?.show(M==="expanded"),M==="collapsed"){const Y=d.offsetWidth,se=d.offsetHeight;d.style.setProperty("transition","none","important"),d.style.setProperty("width",`${Y}px`,"important"),d.style.setProperty("height",`${se}px`,"important"),setTimeout(()=>{h("width",`${t.barWidth+48}px`),h("height",""),setTimeout(()=>d.style.removeProperty("transition"),50)},160)}else h("width",M==="expanded"?"":`${t.barWidth+48}px`),h("height",w?`${(M==="primed"?Pn(t)+Math.max(0,I):Dn(t))+48}px`:"");M==="expanded"&&k()},(M,W)=>x(M,W,!0)),g.body.appendChild(p.element),r&&t.panelSurface==="glass"&&(u=pn(e,d,p.element.querySelector(".sa-sb-card")));const L=p.element;r||o.requestAnimationFrame(()=>L.classList.add("open")),a=!0,g.addEventListener("keydown",j)}function N(){if(d.contentDocument?.readyState==="complete"){E();return}d.addEventListener("load",E,{once:!0}),o.setTimeout(E,50)}let H=null;function D(g){const C=e.activeElement===d,_=an(o);if(c=g,d.classList.toggle("sa-goo",_),d.classList.toggle("open",g),H?.(),H=_?un(e,d,l,t,g,()=>c):null,g){P(),l&&!_&&(l.style.display="none");for(const L of s)L.style.display="none";N(),p?.resume(),o.requestAnimationFrame(()=>d.contentDocument?.querySelector('[aria-label="Ask a question"]')?.focus());return}p?.suspend(),o.setTimeout(()=>{if(!c){l&&(l.style.display="");for(const L of s)L.style.display="";C&&l?.focus()}},220)}function j(g){g.key==="Escape"&&(r?p?.close():c&&D(!1))}function z(){c&&(e.hidden?p?.suspend():p?.resume())}const R=()=>p?.close();let S=null,T;function P(){clearTimeout(T),S?.remove(),S=null}if(l&&t.greeting){const g=e.createElement("div");g.id="sa-widget-greet",g.setAttribute("aria-hidden","true"),g.textContent=t.greeting,g.addEventListener("click",()=>D(!0)),e.body.appendChild(g),S=g,T=setTimeout(()=>{g.classList.add("out"),T=setTimeout(P,260)},3e3)}function $(){p?.suspend(),e.removeEventListener("keydown",j),e.removeEventListener("pointerdown",R),e.removeEventListener("visibilitychange",z),P(),H?.();for(const g of[f,l,d,u,...s])g?.remove()}return r?N():l&&(l.addEventListener("click",()=>D(!c)),l.addEventListener("keydown",g=>{(g.key==="Enter"||g.key===" ")&&(g.preventDefault(),D(!c))})),e.addEventListener("keydown",j),e.addEventListener("visibilitychange",z),r&&e.addEventListener("pointerdown",R),$}const zn=3e4;async function we(e,t,{fromTheStart:n=!1}={}){const{liveBase:i,cursor:o,withSession:r}=e,c=o.conversationId;if(!c)return[];const a=o.cursor&&!n?`?after=${encodeURIComponent(o.cursor)}`:"",p=`${i}/${c}/messages${a}`;try{const u=await r(t,s=>fetch(p,{headers:{Authorization:`Bearer ${s}`}}));if(u.status===404&&o.forget(c),!u.ok)return null;const f=await u.json();return o.advance(f?.cursor),Array.isArray(f?.messages)?f.messages:[]}catch{return null}}function Wn(e,t,n,i=()=>!0){const{liveBase:o,cursor:r,withSession:c}=e;let a=!1,p=null,u=0;const f=l=>{r.advance(l.cursor),n(l)};async function s(l){const d=l.getReader(),h=new TextDecoder;let m="",b="",y=!1;for(;!a;){const{done:v,value:x}=await d.read();if(v)break;m+=h.decode(x,{stream:!0});const k=m.split(`
`);m=k.pop()||"";for(const E of k)if(!E.startsWith(":")){if(E.startsWith("event: ")){b=E.slice(7).trim();continue}if(E.startsWith("data: "))try{const A=JSON.parse(E.slice(6));b==="message"&&(y=!0,f(A)),(b==="busy"||b==="error")&&(u+=1)}catch{}}}return y}return(async()=>{for(;!a&&i();){if(!r.conversationId){await He(1e3);continue}try{p=new AbortController;const d=r.cursor?`?after=${encodeURIComponent(r.cursor)}`:"",h=`${o}/${r.conversationId}/messages/stream${d}`,m=p.signal,b=await c(t,x=>fetch(h,{headers:{Authorization:`Bearer ${x}`,Accept:"text/event-stream"},signal:m}));if(!b.ok||!b.body)throw new Error(`channel ${b.status}`);const y=Date.now();(await s(b.body)||Date.now()-y>=zn)&&(u=0)}catch{u+=1}if(a||!i())break;const l=u>=2;if(l)for(const d of await we(e,t)??[])n(d);await He(Bn(u,l))}})(),()=>{a=!0,p?.abort()}}function Bn(e,t){return t?qt:e===0?Wt:Math.min(1e3*2**(e-1),zt)}function On(e){const t=Number(e);return new Error(t>0?`Too many messages just now — try again in ${t<90?`${t}s`:`${Math.ceil(t/60)} min`}.`:"Too many messages just now — try again shortly.")}function jn(e){return new Error(e?`Busier than usual right now — try again in ${e}s.`:"Busier than usual right now — please try again in a moment.")}function Gn(e){const t=Ie(),n=Bt(),i=`${e}/api/v1/public/chat`,o=jt(`${e}/api/v1/public/session`),r={liveBase:`${e}/api/v1/public/conversations`,cursor:n,withSession:o};function c(a,p,u,f){return o(a,s=>fetch(i,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${s}`,Accept:u},body:JSON.stringify({message:p,conversation_id:n.conversationId}),signal:f}))}return{sessionId:t,getConversationId(){return n.conversationId},async sendAgentMessage(a,p,u,f){try{let s=await c(p,a,"text/event-stream",f);if(s.status===503&&(u.onStatus?.("Busier than usual — one moment…"),await Pe(s.headers.get("Retry-After")),s=await c(p,a,"text/event-stream",f)),s.status===429)throw On(s.headers.get("Retry-After"));if(s.status===503)throw jn(s.headers.get("Retry-After"));if(s.status===413||s.status===422)throw new Error("That message is too long — keep it under 2,000 characters.");if(!s.ok)throw new Error(`API error: ${s.status}`);if(!s.body||!(s.headers.get("content-type")||"").includes("text/event-stream")){const y=await s.json();n.remember(y.conversation_id),u.onChunk(y.message),u.onDone(y);return}const l=s.body.getReader(),d=new TextDecoder;let h="",m,b="";for(;;){const{done:y,value:v}=await l.read();if(y)break;h+=d.decode(v,{stream:!0});const x=h.split(`
`);h=x.pop()||"";for(const k of x){if(k.startsWith("event: ")){b=k.slice(7).trim();continue}if(!k.startsWith("data: "))continue;const E=k.slice(6).trim();if(!E)continue;let A;try{A=JSON.parse(E)}catch{continue}if(b==="status"&&typeof A.text=="string"&&u.onStatus?.(A.text),b==="step"&&u.onStep?.(A),b==="draft"&&typeof A.text=="string"&&u.onDraft?.(A.text),b==="token"&&typeof A.text=="string"&&u.onChunk(A.text),b==="metadata"&&(m=A,n.remember(m.conversation_id)),b==="error")throw new Error(typeof A.message=="string"?A.message:"Stream failed")}}u.onDone(m)}catch(s){u.onError(s instanceof Error?s:new Error(String(s)))}},async rate(a,p,u,f=""){const s=n.conversationId;if(!s)return!1;try{return(await o(a,d=>fetch(`${r.liveBase}/${s}/feedback`,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${d}`},body:JSON.stringify({run_ref:p,rating:u,comment:f})}))).ok}catch{return!1}},async requestPerson(a,p="",u=""){const f=n.conversationId;if(!f)return null;try{const s=await o(a,d=>fetch(`${r.liveBase}/${f}/handoff`,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${d}`},body:JSON.stringify({email:p,note:u})}));if(!s.ok)return null;const l=await s.json();return{ticket_id:l.ticket_id??null,message:String(l.message||""),human_available:!!l.human_available}}catch{return null}},catchUp:a=>we(r,a),history:a=>we(r,a,{fromTheStart:!0}),hasConversation:()=>!!n.conversationId,forget:()=>n.forget(),openReplyChannel:(a,p,u)=>Wn(r,a,p,u)}}const rt=typeof document<"u"?document.currentScript||document.querySelector("script[data-agent-id]")||document.querySelector('script[src*="widget.js"]'):null,st="[support-widget]";function re(e){console.error(`${st} not started — ${e}`)}function Fn(){const e=rt?.src;if(!e)return null;try{return new URL(e,window.location.href).origin}catch{return null}}function Un(e){return`override${e.charAt(0).toUpperCase()}${e.slice(1)}`}function Yn(){const e=window.AgentConfig||{},t=rt?.dataset||{},n=(e.agentId||t.agentId||"").trim(),i=(e.apiBase||t.apiBase||Fn()||"").replace(/\/+$/,""),o={},r=[];for(const c of ve){const a=t[Un(c)],p=e.overrides?.[c];p!==void 0?o[c]=String(p):a!==void 0&&(o[c]=a),t[c]!==void 0&&r.push(c)}return r.length&&console.warn(`${st} ignoring design attributes on the snippet (${r.join(", ")}). The design now comes from Dashboard → Playground and syncs on its own. Copy the shorter snippet to silence this, or rename an attribute to data-override-* to keep pinning it on this page.`),{agentId:n,apiBase:i,overrides:o}}function Vn(){const e=window.AgentConfig;return!e?.preview||!e.design?null:e.design}const Kn=1200;async function Xn(e,t){const n=`${e}/api/v1/agents/public/${encodeURIComponent(t)}/config`;let i=`${e} did not respond`;for(let o=0;o<2;o++){try{const r=await fetch(n,{credentials:"omit"});if(r.ok)return{ok:!0,config:await r.json()};if(r.status===404)return{ok:!1,reason:`${e} does not know agent "${t}"`};if(r.status===403)return{ok:!1,reason:`this page (${window.location.origin}) is not a registered domain for agent "${t}". Register it in the dashboard under Deploy → Registered domains, then reload.`};if(r.status<500)return{ok:!1,reason:`${e} refused the config request (HTTP ${r.status})`};i=`${e} returned HTTP ${r.status}`}catch{i=`could not reach ${e} (network error, or its CORS policy does not allow ${window.location.origin})`}o===0&&await new Promise(r=>setTimeout(r,Kn))}return{ok:!1,reason:i}}async function Jn(){const e=Yn();if(!e.agentId)return re("the snippet has no data-agent-id. Copy it again from Dashboard → Deploy.");if(!e.apiBase)return re("the snippet has no data-api-base and this script was not loaded from a URL, so there is no API to talk to.");const t=Vn();let n;if(t)n=t;else{const i=await Xn(e.apiBase,e.agentId);if(!i.ok)return re(i.reason);n=i.config}try{ye=qn({doc:document,design:yt(n,e.overrides),agentId:e.agentId,api:Gn(e.apiBase)})}catch(i){document.querySelectorAll('[id^="sa-widget"]').forEach(o=>o.remove()),re(`${nt} (${i instanceof Error?i.message:i})`)}}let ye=null;function Zn(){ye?.(),ye=null}function at(){if(typeof document>"u"||window.__saWidgetMounted||document.getElementById("sa-widget-iframe"))return;window.__saWidgetMounted=!0;const e=()=>{Jn().finally(()=>{window.__saWidgetMounted=!1})};document.body?e():window.addEventListener("DOMContentLoaded",e)}return document.readyState==="loading"?document.addEventListener("DOMContentLoaded",at):at(),ae.destroy=Zn,Object.defineProperty(ae,Symbol.toStringTag,{value:"Module"}),ae})({});
//# sourceMappingURL=widget.js.map
