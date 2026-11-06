var SupportWidget=(function(le){"use strict";const pt=["light","dark"],V={width:400,height:680,minWidth:320,minHeight:440,maxWidthShare:.75},ce={minWidth:420,maxWidth:1100,minHeight:360,maxHeight:960},de={layout:"bubble",style:"gradient",theme:"light",barTheme:"light",panelSurface:"solid",shape:"circle",color1:"#6366f1",color2:"#8b5cf6",icon:"chat",iconColor:"#ffffff",size:64,shadow:!0,rings:!1,greeting:"Hi there 👋 How can I help you today?",placeholder:"Ask a question",position:"bottom-right",offset:20,suggestions:["What can I ask you about?","How do returns work?","How long does delivery take?"],showSuggestions:!0,showSources:!0,showActivity:!0,barWidth:520,barHeight:54,panelHeight:520,privacyUrl:""},ft="AI Support",z={greeting:400,placeholder:120,agentName:60,token:32,size:{min:36,max:160},offset:{min:0,max:120},suggestion:120,suggestions:3,barWidth:{min:320,max:900},barHeight:{min:44,max:72},panelHeight:{min:360,max:1200},privacyUrl:300},$e=Object.keys(de),ht=/^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/i,ke=/^https?:\/\/[^\s"'<>]+$/i;function K(e,t,n){if(typeof e!="string")return n;const i=e.trim();return i?i.slice(0,t):n}const gt="Ask a question or click to open AI assistant...";function mt(e,t){const n=K(e,z.placeholder,t);return n===gt?t:n}function Se(e,t){return pt.includes(e)?e:t}function ue(e,t){return typeof e=="string"&&ht.test(e.trim())?e.trim().toLowerCase():t}function bt(e,t){return typeof e=="string"?e.trim().slice(0,z.greeting):t}function xt(e){const t=typeof e=="string"?e.trim():"";return t.length<=z.privacyUrl&&ke.test(t)?t:""}function X(e,t){return typeof e=="boolean"?e:e==="true"?!0:e==="false"?!1:t}function J(e,t,n){const i=typeof e=="number"?e:Number(e);return Number.isFinite(i)?Math.min(t.max,Math.max(t.min,Math.round(i))):n}function wt(e){return e.replace(/[A-Z]/g,t=>`_${t.toLowerCase()}`)}function yt(e){const t=e??{},n=s=>{const l=t[s];return l??t[wt(s)]},i=de,o=Se(n("theme"),i.theme);return{layout:n("layout")==="search-bar"?"search-bar":"bubble",style:K(n("style"),z.token,i.style),theme:o,barTheme:Se(n("barTheme"),o),panelSurface:n("panelSurface")==="glass"?"glass":"solid",shape:K(n("shape"),z.token,i.shape),color1:ue(n("color1"),i.color1),color2:ue(n("color2"),i.color2),icon:K(n("icon"),z.token,i.icon),iconColor:ue(n("iconColor"),i.iconColor),size:J(n("size"),z.size,i.size),shadow:X(n("shadow"),i.shadow),rings:X(n("rings"),i.rings),greeting:bt(n("greeting"),i.greeting),placeholder:mt(n("placeholder"),i.placeholder),position:n("position")==="bottom-left"?"bottom-left":"bottom-right",offset:J(n("offset"),z.offset,i.offset),suggestions:vt(n("suggestions")),showSuggestions:X(n("showSuggestions"),i.showSuggestions),showSources:X(n("showSources"),i.showSources),showActivity:X(n("showActivity"),i.showActivity),barWidth:J(n("barWidth"),z.barWidth,i.barWidth),barHeight:J(n("barHeight"),z.barHeight,i.barHeight),panelHeight:J(n("panelHeight"),z.panelHeight,i.panelHeight),privacyUrl:xt(n("privacyUrl"))}}function vt(e){const t=Array.isArray(e)?e.filter(n=>typeof n=="string"&&n.trim()!=="").map(n=>n.trim().slice(0,z.suggestion)).slice(0,z.suggestions):[];return t.length?t:[...de.suggestions]}function $t(e,t={}){const n={...e};for(const i of $e){const o=t[i];o!==void 0&&o!==""&&(n[i]=o)}return{...yt(n),agentName:K(e.name,z.agentName,ft),poweredBy:e.powered_by===!0}}function Ee(e,t){const n=e.ownerDocument;e.textContent="";const i=t.replace(/\r/g,"").split(`
`);let o=[],s=[],l=[];const r=()=>{if(!o.length)return;const f=n.createElement("p");te(f,o.join(" "),n),e.appendChild(f),o=[]},u=()=>{l=[]},p=()=>{const f=s.filter(g=>!g.every(h=>/^:?-+:?$/.test(h.trim())));if(s=[],!f.length)return;const a=St(f.slice(1)),c=n.createElement("div");c.className="sa-md-table";const d=n.createElement("table");f.forEach((g,h)=>{const m=n.createElement("tr");g.forEach(($,v)=>{const y=n.createElement(h===0?"th":"td");a[v]&&(y.className="sa-num"),te(y,$.trim(),n),m.appendChild(y)}),d.appendChild(m)}),c.appendChild(d),e.appendChild(c)};for(const f of i){const a=f.replace(/\s+$/,""),c=a.trim();if(c.startsWith("|")&&(c.endsWith("|")||s.length)&&c.length>1){r(),u(),s.push(c.slice(1,c.endsWith("|")?-1:void 0).split("|"));continue}p();const d=/^([ \t]*)([-*•]|\d{1,3}[.)])\s+(.*)$/.exec(a);if(d){r();const h=Math.min(3,Math.floor(d[1].replace(/\t/g,"  ").length/2)),m=/\d/.test(d[2]);l.length=Math.min(l.length,h+1);let $=l[h];(!$||h===0&&$.tagName.toLowerCase()!==(m?"ol":"ul"))&&($=n.createElement(m?"ol":"ul"),((h>0?l[h-1]?.lastElementChild:null)??e).appendChild($),l[h]=$);const v=n.createElement("li");te(v,d[3].trim(),n),$.appendChild(v);continue}u();const g=/^(#{1,4})\s+(.*)$/.exec(c);if(g){r();const h=n.createElement(g[1].length<=2?"h3":"h4");te(h,g[2].trim(),n),e.appendChild(h);continue}if(!c){r();continue}o.push(c)}r(),p()}const kt=/^[^\w]*[+-]?[\d,]+(\.\d+)?\s*(%|[a-z]{1,12}(\s[a-z]{1,12})?)?$/i;function St(e){const t=e.reduce((n,i)=>Math.max(n,i.length),0);return Array.from({length:t},(n,i)=>{let o=0;for(const s of e){const l=(s[i]??"").trim();if(!(!l||l==="—"||l==="-")){if(!kt.test(l))return!1;o+=1}}return o>0})}const Et=/(\*\*([^*]+)\*\*)|(`([^`]+)`)|(\[([^\]]+)\]\((https?:\/\/[^\s)]+)\))|(\*([^*\n]+)\*)/g;function te(e,t,n){let i=0;for(const o of t.matchAll(Et)){const s=o.index??0;if(s>i&&e.appendChild(n.createTextNode(t.slice(i,s))),o[2]!==void 0){const l=n.createElement("strong");l.textContent=o[2],e.appendChild(l)}else if(o[4]!==void 0){const l=n.createElement("code");l.textContent=o[4],e.appendChild(l)}else if(o[6]!==void 0&&o[7]!==void 0){const l=n.createElement("a");l.textContent=o[6],l.href=o[7],l.target="_blank",l.rel="noopener noreferrer",e.appendChild(l)}else if(o[9]!==void 0){const l=n.createElement("em");l.textContent=o[9],e.appendChild(l)}i=s+o[0].length}i<t.length&&e.appendChild(n.createTextNode(t.slice(i)))}const D={chevronDown:'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>',close:'<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',compose:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>',arrowUp:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>',mic:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>',thumb:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M7 21H4a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1h3m0 10 4 1a3 3 0 0 0 3-1l4-7a2 2 0 0 0-2-3h-4l1-4a2 2 0 0 0-2-2L7 9v12Z"/></svg>',person:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>'},Ce="Stopped.",Ae="That message didn't reach the assistant, so it hasn't been answered. Check your connection and try again.",Ct=`<button type="button" class="sa-fin-icon-btn sa-fin-new" title="New conversation" aria-label="New conversation">${D.compose}</button>`;function Te(e,t){return`
<div class="sa-fin-header-left">
<span class="sa-fin-title"><span class="sa-fin-dot" aria-hidden="true"></span><span class="sa-fin-name">${G(e)}</span></span>
</div>
<div class="sa-fin-header-right">${Ct}${t}</div>
`}const Le='<span class="sa-fin-prompt" aria-hidden="true">&gt;</span>',At="This chat is stored to answer you and improve our replies.";function Me(e){const t=e.privacyUrl?` <a href="${G(e.privacyUrl)}" target="_blank" rel="noopener noreferrer">Read the privacy policy&nbsp;→</a>`:"";return`
<div class="sa-fin-privacy" role="note">
<p>${At}${t}</p>
<button type="button" class="sa-fin-privacy-x" title="Dismiss" aria-label="Dismiss">${D.close}</button>
</div>
`}const ne="Continue the conversation";function pe(e){return e.showSuggestions?e.suggestions:[]}const Tt="I'm sorry, I couldn't generate a response. Please try again.";function G(e){return e.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;")}function Lt(e){return e.length===0?"":`
<div class="sa-sb-suggestions" role="list">
${e.map(t=>`<button type="button" class="sa-sb-suggestion" role="listitem">${G(t)}</button>`).join("")}
</div>
`}const _e=`<button type="button" class="sa-sb-tool sa-sb-mic" title="Speak your question" aria-label="Speak your question">${D.mic}</button>`;function Mt(e){return`
<div class="sa-sb-card" role="dialog" aria-label="${G(e.agentName)}">
<div class="sa-fin-header">${Te(e.agentName,`<button type="button" class="sa-fin-icon-btn sa-close-btn sa-sb-collapse" title="Hide the conversation" aria-label="Hide the conversation">${D.chevronDown}</button>`)}</div>
<div class="sa-fin-well">
<div class="sa-fin-messages"></div>
${Me(e)}
<p class="sa-sb-foot">${Ne(e)}</p>
</div>
<button type="button" class="sa-sb-jump" title="Jump to the latest message" aria-label="Jump to the latest message">${D.chevronDown}</button>
</div>


${e.greeting?`<div class="sa-sb-greet">${G(e.greeting)}</div>`:""}
${Lt(pe(e))}
<form class="sa-sb-pill">
${Le}
<textarea rows="1" maxlength="2000" placeholder="${G(e.placeholder)}" class="sa-sb-input" aria-label="Ask a question"></textarea>
<div class="sa-sb-actions">
${_e}
<button type="submit" class="sa-sb-submit" aria-label="Send">${D.arrowUp}</button>
</div>
</form>
`}function _t(e){return Te(e,`<button type="button" class="sa-fin-icon-btn sa-close-btn" title="Close" aria-label="Close">${D.close}</button>`)}function Nt(e){return!e.showSuggestions||!e.suggestions.length?"":`
<div class="sa-fin-suggestions" role="list">
${e.suggestions.slice(0,3).map(t=>`<button type="button" class="sa-fin-suggestion" role="listitem">${G(t)}</button>`).join("")}
</div>
`}const Z="That request didn't reach the team, so nobody has been notified. Please try again, or contact the store directly.";function Ht(){return`
<input type="text" maxlength="300" placeholder="What was wrong? (optional)" aria-label="What was wrong?" />
<div class="sa-fin-note-row">
<button type="submit" class="sa-fin-note-send">Send</button>
<button type="button" class="sa-fin-note-person">${D.person} Talk to a person</button>
</div>
`}function It(e){const t=e?"Yes, pass it on":"Yes, leave my email";return`
<div class="sa-fin-offer-row">
<button type="button" class="sa-fin-offer-yes">${D.person} ${G(t)}</button>
<button type="button" class="sa-fin-offer-no">No thanks</button>
</div>
`}function Pt(){return`
<p class="sa-fin-card-title">${D.person} Where should we send it?</p>
<p class="sa-fin-card-line">Nobody is online right now. Leave an address and the team will reply there.</p>
<form class="sa-fin-card-form">
<input type="email" required placeholder="you@example.com" aria-label="Your email" />
<button type="submit">Send</button>
</form>
`}function Dt(e,t){if(t==="pending")return`<p class="sa-fin-card-title">${D.person} Getting a person…</p>`;const n=t==="here",i=e||(n?"Keep this chat open, or come back later: the reply will be waiting here.":"Leave your email and the team will reply to you there.");return`<p class="sa-fin-card-title">${D.person} A person will reply ${n?"here":"by email"}</p>
<p class="sa-fin-card-line">${G(i)}</p>`+(t==="email"?'<form class="sa-fin-card-form"><input type="email" required placeholder="you@example.com" aria-label="Your email" /><button type="submit">Send</button></form>':"")}function Rt(e){const t="Answers are generated by AI and can be wrong.";return e.poweredBy?`${t} <span class="sa-powered">Powered by Questo</span>`:t}function qt(e){return`
${Me(e)}
<div class="sa-fin-input-pill">
${Le}
<input type="text" maxlength="2000" placeholder="${G(e.placeholder)}" aria-label="Ask a question" />
<div class="sa-sb-actions">
${_e}
<button type="button" class="sa-fin-send-btn inactive" disabled aria-label="Send">${D.arrowUp}</button>
</div>
</div>
`}function Ne(e){return`${Rt(e)} <button type="button" class="sa-fin-person-link">Talk to a person</button>`}const He=new WeakMap;function W(e,t){const n=e.ownerDocument.defaultView??globalThis;let i=He.get(n);if(i===void 0){try{i=n.trustedTypes?.createPolicy("support-widget",{createHTML:o=>o})??null}catch{i=null}He.set(n,i)}e.innerHTML=i?i.createHTML(t):t}function zt(e,t,n,i,o,s){function l(a,c,d){const g=e.createElement("button");return g.type="button",g.className=a,W(g,c),g.title=d,g.setAttribute("aria-label",d),g}function r(a){const c=e.createElement("div");return c.className="sa-fin-card",c.textContent=a?"Thank you — that goes straight to the team.":"Thank you — noted.",c}function u(a,c){const d=e.createElement("div");d.className="sa-fin-card sa-fin-offer",W(d,It(a)),d.querySelector(".sa-fin-offer-no")?.addEventListener("click",()=>{d.replaceWith(e.createTextNode(""))});const h=d.querySelector(".sa-fin-offer-yes");return h?.addEventListener("click",()=>{if(!h)return;if(h.disabled=!0,a){d.replaceWith(f("",void 0,"pending")),s(c);return}const m=e.createElement("div");m.className="sa-fin-card sa-fin-person",W(m,Pt()),d.replaceWith(m);const $=m.querySelector("input");$?.focus(),m.querySelector("form")?.addEventListener("submit",v=>{v.preventDefault();const y=($?.value||"").trim();if(!y)return;const x=m.querySelector('button[type="submit"]');x&&(x.disabled=!0),t.requestPerson(n,y).then(S=>{m.replaceWith(S?f(S.ticket_id||"",`Thanks — the team will reply to ${y}.`,"sent"):p())})})}),d}function p(){const a=e.createElement("div");a.className="sa-fin-card sa-fin-person";const c=e.createElement("p");return c.className="sa-fin-card-line",c.textContent=Z,a.appendChild(c),o(Z),a}function f(a,c,d){const g=e.createElement("div");g.className="sa-fin-card sa-fin-person",W(g,Dt(c,d)),a&&d!=="pending"&&i.set(a,g),c&&o(c);const h=g.querySelector("form");return h?.addEventListener("submit",m=>{m.preventDefault();const $=h.querySelector("input").value.trim();if(!$)return;const v=h.querySelector("button");v&&(v.disabled=!0),t.requestPerson(n,$,"").then(y=>{h.replaceWith(e.createTextNode(""));const x=e.createElement("p");x.className="sa-fin-card-line",x.textContent=y?`The team will reply to ${$}.`:Z,g.appendChild(x),o(x.textContent)})}),g}return[l,r,u,f]}const Ie="sa_widget_session_id",fe="sa_widget_conversation_id",ie="sa_widget_cursor",he="sa_widget_history";function oe(e){try{return localStorage.getItem(e)}catch{return null}}function F(e,t){try{localStorage.setItem(e,t)}catch{}}const Pe=e=>new Promise(t=>setTimeout(t,e)),Wt=5e3,Bt=3e4,Ot=250;let ge=null;function De(){if(ge)return ge;const e=oe(Ie)||crypto.randomUUID?.()||`${Date.now()}-${Math.random().toString(36).slice(2)}`;return F(Ie,e),ge=e}function jt(){let e=oe(fe)||null,t=oe(ie);return{get conversationId(){return e},get cursor(){return t},remember(n){!n||n===e||(e=n,F(fe,n),t=null,F(ie,""))},advance(n){n&&(t=n,F(ie,n))},forget(n){n&&n!==e||(e=t=null,F(fe,""),F(ie,""),F(he,""))}}}function Re(e){const t=Number(e),n=Number.isFinite(t)&&t>0?Math.min(t,15):3;return new Promise(i=>setTimeout(i,n*1e3))}async function Gt(e,t){const n={...t.startsWith("wk_")?{key:t}:{agent_id:t},visitor:De()},i=()=>fetch(e,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(n)});let o=await i();if((o.status===503||o.status===429)&&(await Re(o.headers.get("Retry-After")),o=await i()),!o.ok)throw o.status===503||o.status===429?new Error("Support is busier than usual right now. Please try again in a moment."):o.status===403?new Error("This site is not registered for the support agent. Add the domain in the dashboard under Settings › Deploy."):o.status===404?new Error("This support agent key is not recognised. If you rotated it recently, copy the new snippet from the dashboard under Settings › Deploy."):new Error(`Could not start a support session (${o.status})`);const s=await o.json();if(!s?.token)throw new Error("Session response carried no token");return s.token}function Ft(e){let t=null;const n=i=>t=Gt(e,i).catch(o=>{throw t=null,o});return async function(o,s){const l=t??n(o);let r=await s(await l);return r.status===401&&(r=await s(await(t===l?n(o):t??n(o)))),r}}function qe(e,t){try{const n=JSON.parse(oe(he)||"{}");return n.a===e&&n.c===t&&n.m.every(i=>typeof i.content=="string")?n.m:[]}catch{return[]}}function ze(e,t,n){F(he,JSON.stringify({a:e,c:t,m:n.slice(-20)}))}function Ut(e,t,n){ze(e,t,[...qe(e,t),n])}function Yt(e,t,n){const i=e.createElement("div");i.style.display="contents";function o(s,l){i.parentElement||s.appendChild(i);let r=i.firstChild;for(const u of l){if(n.has(u.id)){r=null;continue}n.add(u.id);let p;if(u.role==="user"){p=e.createElement("div"),p.className="sa-fin-msg-user-wrap";const f=e.createElement("div");f.className="sa-fin-msg-user",f.textContent=u.content,p.appendChild(f)}else p=t("sa-fin-msg-bot",u.content,u.from_human?"Support agent • a person":void 0);i.insertBefore(p,r)}l.length&&(s.scrollTop=s.scrollHeight)}return[o,()=>i.remove()]}function Vt(e){const{id:t,label:n,kind:i,count:o}=e;return typeof n!="string"||!n||!["done","check","error"].includes(i)?null:{id:typeof t=="string"&&t?t.slice(0,24):n,label:n.slice(0,160),kind:i,count:typeof o=="number"&&o>1?o:1}}function We(e){return e.length>1&&e.reduce((t,n)=>t+(n.kind==="check"?0:n.count),0)>1}const me='<path d="M6 1.2 1.6 3.6v4.8L6 10.8l4.4-2.4V3.6zM1.6 3.6 6 6l4.4-2.4M6 6v4.8"/>',Be='<circle cx="6" cy="4" r="2.2"/><path d="M2 11a4 4 0 0 1 8 0"/>',Oe={dot:'<circle cx="6" cy="6" r=".8"/>',docs:'<circle cx="5" cy="5" r="3.5"/><path d="m7.6 7.6 3 3"/>',order:me,products:me,record:me,account:Be,details:Be,history:'<path d="M2 2.5h8v6H5.5L3 10.5v-2H2z"/>',kb:'<path d="M3 1.5h4l2 2v7H3zM7 1.5v2h2"/>',check:'<path d="m2.5 6.5 2.2 2.2 4.8-5"/>',error:'<circle cx="6" cy="6" r="4.5"/><path d="M6 3.8v2.6m0 1.8v.1"/>'};function je(e,t,n,i,o){const s=e.createElement("li");s.className=i,W(s,`<svg viewBox="0 0 12 12" aria-hidden="true">${Oe[n]||Oe.dot}</svg>`);let l;if(o){const r=e.createElement("a");r.href=o,r.target="_blank",r.rel="noopener noreferrer",l=r}else l=e.createElement("span");return l.textContent=t,s.appendChild(l),s}function Ge(e,t){return je(e,t.label,t.kind==="done"?t.id:t.kind,`sa-${t.kind}`,"")}function Fe(e,t){const n=e.createElement("ul");n.className="sa-tree";for(const i of t)n.appendChild(i);return n}function Ue(e,t,n,i){const o=e.createElement("details");o.open=n;const s=e.createElement("summary");return s.textContent=t,o.append(s,Fe(e,i)),o}function Kt(e,t,n,i,o){const s=n.response_type;if(s!=="answer"&&s!=="escalate")return null;const l=e.createElement("div");l.className="sa-fin-trail",o.showActivity&&We(t)&&l.appendChild(Ue(e,`Checked ${t.length} things · ${(i/1e3).toFixed(1)}s`,!1,t.map(u=>Ge(e,u))));const r=(o.showSources?n.citations||[]:[]).filter(u=>u&&typeof u.title=="string"&&u.title);return r.length&&l.appendChild(Ue(e,`Sources (${r.length})`,s==="escalate",r.map(u=>je(e,u.title,u.kind==="record"?"record":"kb","",typeof u.url=="string"&&ke.test(u.url)?u.url:"")))),l.firstElementChild?l:null}function Xt(e,t){const n=e.createElement("div");n.className="sa-fin-work";const i=e.createElement("div");i.className="sa-fin-working";const o=e.createElement("span");o.className="sa-mx",o.setAttribute("aria-hidden","true"),W(o,"<i></i>".repeat(9));const s=e.createElement("span"),l=e.createElement("span");i.append(o,s,l),n.appendChild(i);const r=Fe(e,[]);r.setAttribute("aria-hidden","true");const u=new Map,p=Date.now(),f=()=>{const c=Math.floor((Date.now()-p)/1e3);l.textContent=c?`${s.textContent?" · ":""}${c}s`:""},a=setInterval(f,1e3);return a.unref?.(),{el:n,line:i,say(c){const d=c.replace(/…$/,"");!d||d===s.textContent||(s.textContent=d,f(),t(d))},step(c){const d=Ge(e,c),g=u.get(c.id);g?g[1].replaceWith(d):r.appendChild(d),u.set(c.id,[c,d]),!r.parentElement&&We([...u.values()].map(([h])=>h))&&n.appendChild(r)},stop(){return clearInterval(a),Date.now()-p}}}function Jt(e){const t=e?.message||"";return/not registered|Register it|rotated|Too many messages|Busier|too long/i.test(t)}function Zt(e,t,n,i,o,s,l={showSources:!0,showActivity:!0}){let r=null;function u(f,a,c){const d=e.createElement("div");d.className="sa-fin-msg-bot-wrap";const g=e.createElement("div");if(g.className=f,Ee(g,a),d.appendChild(g),c){const h=e.createElement("div");h.className="sa-fin-msg-meta",h.textContent=c,d.appendChild(h)}return d}async function p(f,a,c){const d=r=new AbortController;i(!0),a.scrollTop=a.scrollHeight;const g=Xt(e,s);a.appendChild(g.el),a.scrollTop=a.scrollHeight;const h=[];let m="",$=null,v="",y="",x=!1,S=null,T=2;const H=450,_=(E,L)=>{if($)Ee($,E);else{const I=u("sa-fin-msg-bot",E,c);$=I.firstElementChild,a.appendChild(I),I.appendChild(g.el)}$.classList.toggle("sa-fin-msg-draft",L),a.scrollTop=a.scrollHeight},R=()=>{if(S=null,v.length>=y.length&&y.startsWith(v)){v=y,_(v,x);return}y.startsWith(v)||(v=y),v=y.slice(0,v.length+T),_(v,x||v.length<y.length),S=e.defaultView?.requestAnimationFrame(R)??null},P=(E,L)=>{y=E,x=L;const I=y.startsWith(v)?y.length-v.length:y.length;T=Math.max(2,Math.ceil(I/(H/16))),S===null&&R()},q=()=>{S!==null&&e.defaultView?.cancelAnimationFrame(S),S=null,y&&v!==y&&(v=y,_(v,x))},B=(E,L)=>{const I=g.stop();E&&q(),x&&$&&(S!==null&&e.defaultView?.cancelAnimationFrame(S),S=null,($.parentElement??$).remove(),m="");const k=!E&&m&&L?Kt(e,h,L,I,l):null;k?g.el.replaceWith(k):g.el.remove(),E&&a.appendChild(u("sa-fin-msg-bot",E,c)),!E&&m&&L&&a.appendChild(o(L)),a.scrollTop=a.scrollHeight,s(E||m),i(!1)};try{await t.sendAgentMessage(f,n,{onStatus:E=>{g.say(E),a.scrollTop=a.scrollHeight},onStep:E=>{const L=Vt(E);L&&E.live===!0?(g.step(L),a.scrollTop=a.scrollHeight):L&&h.push(L)},onDraft:E=>P(E,!0),onChunk:E=>{m=x?E:m+E,P(m,!1)},onDone:E=>B(m?void 0:Tt,E),onError:E=>B(d.signal.aborted?Ce:Jt(E)?E.message:Ae)},d.signal)}catch{B(d.signal.aborted?Ce:Ae)}}return[u,p,()=>r?.abort()]}function Qt(e,t,n,i,o){let s=!1;const l=k=>{s=k,i?.(k)},r=new Map;let u=!1,p=null,f=null;const a=new Set,c=e.createElement("div");c.className="sa-sr",c.setAttribute("aria-live","polite"),e.body.appendChild(c);const d=k=>{c.textContent=k.replace(/[*_`#]/g,"")},[g,h,m]=Zt(e,t,n,l,P,d,o),[$,v,y,x]=zt(e,t,n,r,d,q),[S,T]=Yt(e,g,a);function H(k){Ut(n,t.getConversationId(),k),!(!f||a.has(k.id)||!k.from_human)&&(a.add(k.id),f.appendChild(g("sa-fin-msg-bot",k.content,"Support agent • a person • just now")),f.scrollTop=f.scrollHeight,d(`A person replied: ${k.content}`))}let _=!1;async function R(k){const b=t.getConversationId();S(k,qe(n,b));const A=await t.history(n);if(t.getConversationId()!==b)return T();!A||_||(_=!0,S(k,A),ze(n,b,A))}function P(k){const b=e.createElement("div");b.className="sa-fin-actions";const A=k.escalation||null;if(A?.offer)return b.appendChild(y(!!A.human_available,b)),b;if(k.response_type==="escalate"||k.escalation){const N=String(A?.ticket_id||"");return(!N||!r.has(N))&&b.appendChild(x(N,void 0,A?.human_available?"here":"email")),b}const M=k.run_ref||"";if(M){const N=e.createElement("div");N.className="sa-fin-rate";const U=$("sa-fin-rate-btn",D.thumb,"This answer helped"),Y=$("sa-fin-rate-btn sa-flip",D.thumb,"This answer did not help");N.append(U,Y),b.appendChild(N),U.setAttribute("aria-pressed","false"),Y.setAttribute("aria-pressed","false");const ae=O=>{U.classList.toggle("on",O==="up"),Y.classList.toggle("on",O==="down"),U.setAttribute("aria-pressed",String(O==="up")),Y.setAttribute("aria-pressed",String(O==="down")),U.disabled=Y.disabled=!1};U.addEventListener("click",()=>{ae("up"),b.querySelector(".sa-fin-note")?.remove(),t.rate(n,M,"up")}),Y.addEventListener("click",()=>{if(ae("down"),t.rate(n,M,"down"),b.querySelector(".sa-fin-note"))return;const O=e.createElement("form");O.className="sa-fin-note",W(O,Ht()),b.appendChild(O);const dt=O.querySelector("input");dt.focus(),O.addEventListener("submit",ei=>{ei.preventDefault();const ut=dt.value.trim();t.rate(n,M,"down",ut),O.replaceWith(v(ut))}),O.querySelector(".sa-fin-note-person")?.addEventListener("click",()=>{O.replaceWith(x("",void 0,"pending")),q(b)})})}const w=(k.follow_up_question||"").trim(),C=(k.message||"").trim(),j=w&&C&&w.replace(/\s+/g," ").toLowerCase()===C.replace(/\s+/g," ").toLowerCase();if(w&&!j){const N=e.createElement("button");N.type="button",N.className="sa-fin-followup",N.textContent=w,N.title="Ask this",N.addEventListener("click",()=>{N.remove(),f&&E(w,f,void 0)}),b.appendChild(N)}return b}async function q(k){const b=f;if(!b)return;if(!t.hasConversation()){const C="Ask your question first — a person picks up from the conversation.";b.appendChild(g("sa-fin-msg-bot",C)),d(C);return}const A=k?.querySelector(".sa-fin-person"),M=[...r.values()].reverse().find(C=>b.contains(C));if(u||M){A?.remove(),M&&B(M);return}u=!0;const w=x("",void 0,"pending");A?A.replaceWith(w):b.appendChild(w),b.scrollTop=b.scrollHeight;try{const C=await t.requestPerson(n);if(!f)return;if(!C||!C.ticket_id){w.classList.remove("sa-fin-person"),w.textContent=Z,d(Z);return}const j=r.get(C.ticket_id);if(j&&b.contains(j)){w.remove(),B(j);return}w.replaceWith(x(C.ticket_id,C.message,C.human_available?"here":"email")),b.scrollTop=b.scrollHeight}finally{u=!1}}function B(k){k.scrollIntoView?.({block:"nearest"}),k.querySelector("input")?.focus()}async function E(k,b,A){if(!k||s)return;_=!0;const M=e.createElement("div");M.className="sa-fin-msg-user-wrap";const w=e.createElement("div");w.className="sa-fin-msg-user",w.textContent=k,M.appendChild(w),b.appendChild(M),await h(k,b,A)}function L(){if(p)return;let k=!1;p=()=>{k=!0},(async()=>{if(!_&&f&&t.hasConversation())R(f);else for(const b of await t.catchUp(n)??[])H(b);k||(p=t.openReplyChannel(n,H,()=>!!e.defaultView))})()}function I(){p?.(),p=null}return{bubble:g,busy:()=>s,stop:m,requestPerson:()=>q(null),attach(k){f=k},send:E,startLive:L,stopLive:I,hasConversation:()=>t.hasConversation(),reset(){if(s)return!1;const k=!!p;return I(),t.forget(),a.clear(),r.clear(),_=!0,f&&(f.textContent=""),k&&L(),!0}}}const en=6e4,Q=(e,t)=>[e.trim(),t.trim()].filter(Boolean).join(" ");function tn(e,t,n,i,o){let s=!1,l=null,r="",u="",p,f=0,a;const c=(h=!1)=>{if(!s&&!l)return;s=!1,clearTimeout(p),clearTimeout(a),i(!1);const m=l;h?(l=null,m?.abort()):m?.stop()},d=()=>{clearTimeout(p),p=setTimeout(()=>c(),en)},g=()=>{if(!s)return;if(d(),l){l.onresult=null;try{l.abort()}catch{}}const h=new e;l=h,h.lang=n,h.continuous=!0,h.interimResults=!0,u="",h.onresult=m=>{if(l!==h)return;let $="",v="";for(let y=0;y<m.results.length;y++){const x=m.results[y],S=(x?.[0]?.transcript||"").trim();S&&(!x||x.isFinal!==!1?$=Q($,S):v=Q(v,S))}u=Q($,v),t.value=Q(r,u).slice(0,2e3),o(),d()},h.onerror=m=>{/not-allowed/.test(m.error)&&c(!0)},h.onend=()=>{if(l===h){if(r=Q(r,u),u="",s){a=setTimeout(g,250);return}l=null,t.focus()}};try{h.start(),f=0}catch{s&&f<8?(f++,a=setTimeout(g,200*f)):c(!0)}};return{toggle(){if(s){c();return}s=!0,f=0,r=t.value,u="",i(!0),g()},stop:c}}function Ye(e,t,n,i){const o=e.querySelector(".sa-sb-mic"),s=window,l=s.SpeechRecognition||s.webkitSpeechRecognition,r=o&&l?tn(l,t,navigator.language||"en-US",u=>o.classList.toggle("listening",u),n):null;return o&&r?(o.addEventListener("click",u=>{u.stopPropagation(),i?.(),r.toggle()}),t.addEventListener("input",u=>{u.isTrusted&&r.stop(!1)})):o?.remove(),r}const Ve="sa_widget_privacy_seen";function Ke(e){const t=e.querySelector(".sa-fin-privacy");if(!t)return;const n=e.ownerDocument.defaultView?.localStorage;try{if(n?.getItem(Ve)){t.remove();return}}catch{}t.querySelector(".sa-fin-privacy-x")?.addEventListener("click",()=>{t.remove();try{n?.setItem(Ve,"1")}catch{}})}function Xe(e,t,n,i,o=1){const s=e.defaultView;if(!s)return;const l=[["t",0,1]];(o>1||!n)&&l.push(["l",-1,0],["tl",-1,1]),(o>1||n)&&l.push(["r",1,0],["tr",1,1]);for(const[r,u,p]of l){const f=e.createElement("div");f.className=`sa-rz ${r}`,f.setAttribute("aria-hidden","true"),t.appendChild(f),f.addEventListener("pointerdown",a=>{a.preventDefault(),f.setPointerCapture(a.pointerId);const c={x:a.screenX,y:a.screenY,w:s.innerWidth,h:s.innerHeight};t.classList.add("resizing"),t.style.cursor=s.getComputedStyle(f).cursor,f.onpointermove=d=>i(c.w+(d.screenX-c.x)*u*o,c.h+(c.y-d.screenY)*p),f.onpointerup=f.onlostpointercapture=()=>{f.onpointermove=f.onpointerup=f.onlostpointercapture=null,t.classList.remove("resizing"),t.style.cursor=""}})}}function nn(e,t,n,i,o,s){const r=e.createElement("div");r.className="sa-fin-header",W(r,_t(n.agentName));const u=()=>{i.stopLive(),o()};r.querySelector(".sa-close-btn")?.addEventListener("click",u),t.appendChild(r);const p=e.createElement("div");p.className="sa-fin-messages";const f=e.createElement("div"),a=()=>{n.greeting&&p.appendChild(i.bubble("sa-fin-msg-bot",n.greeting,void 0)),W(f,Nt(n)),p.appendChild(f)};a(),i.attach(p),i.startLive();const c=e.createElement("div");c.className="sa-fin-input-container",W(c,qt(n)),Ke(c);const d=e.createElement("div");d.className="sa-fin-footer-notice",W(d,Ne(n));const g=e.createElement("div");g.className="sa-fin-well",g.append(p,d,c),t.append(g);const h=c.querySelector("input"),m=c.querySelector(".sa-fin-send-btn");i.hasConversation()&&(h.placeholder=ne);const $=Ye(c,h,()=>{const x=h.value.trim().length>0;m.classList.toggle("active",x),m.classList.toggle("inactive",!x),m.disabled=!x&&!i.busy()});s&&Xe(e,t,n.position==="bottom-left",s),d.querySelector(".sa-fin-person-link")?.addEventListener("click",()=>{f.remove(),i.requestPerson()});const v=x=>{!x||i.busy()||(h.placeholder=ne,f.remove(),i.send(x,p,void 0))};f.addEventListener("click",x=>{const S=x.target.closest(".sa-fin-suggestion");S&&v(S.textContent??"")}),r.querySelector(".sa-fin-new")?.addEventListener("click",()=>{i.reset()&&(h.placeholder=n.placeholder,a(),h.focus())}),h.addEventListener("input",()=>{const x=h.value.trim().length>0;m.classList.toggle("active",x),m.classList.toggle("inactive",!x),m.disabled=!x&&!i.busy()});const y=()=>{const x=h.value.trim();!x||i.busy()||($?.stop(!1),h.value="",m.className="sa-fin-send-btn inactive",m.disabled=!0,v(x))};return h.addEventListener("keydown",x=>{x.key==="Enter"&&!x.shiftKey&&(x.preventDefault(),y())}),m.addEventListener("click",()=>i.busy()?i.stop():y()),{element:t,close:u,resume:i.startLive,suspend:i.stopLive}}function on(e,t,n,i,o,s,l){let r="collapsed";W(e,Mt(t)),Ke(e);const u=e.querySelector(".sa-sb-pill"),p=e.querySelector(".sa-sb-input"),f=e.querySelector(".sa-close-btn"),a=e.querySelector(".sa-fin-messages"),c=e.querySelector(".sa-sb-jump"),d=Array.from(e.querySelectorAll(".sa-sb-suggestion")),g=()=>{t.greeting&&a.appendChild(n.bubble("sa-fin-msg-bot",t.greeting))};g(),n.attach(a),l&&Xe(e.ownerDocument,e.querySelector(".sa-sb-card"),!1,l,2);let h=n.hasConversation();h&&p&&(p.placeholder=ne);const m=w=>{h=!0,n.send(w,a,void 0)},$=()=>{const w=a.scrollHeight-a.scrollTop-a.clientHeight;c.classList.toggle("visible",w>48)};a.addEventListener("scroll",$),c.addEventListener("click",w=>{w.stopPropagation(),a.scrollTo({top:a.scrollHeight,behavior:"smooth"})});let v=!1,y=!0;const x=w=>{v=w,e.classList.toggle("greeting",w),s?.(r,w)};let S=0;const T=()=>{const w=S;return p.style.height="",r!=="collapsed"&&p.value&&(p.style.height=`${p.scrollHeight}px`),S=p.offsetHeight,u.classList.toggle("sa-sb-multi",S>40),S!==w},H=()=>{T()&&s?.(r,v)},_=w=>{r=w,v=!1,e.classList.remove("collapsed","greeting","primed","expanded"),e.classList.add(w),T(),s?.(w,!1)},R=()=>{y=!1,v&&x(!1)};y&&t.greeting&&x(!0),y&&setTimeout(()=>{y&&(y=!1,_(pe(t).length?"primed":"collapsed"))},3e3);const P=()=>{if(y=!1,r!=="expanded"){if(h){k(),p.focus();return}_("primed"),p.focus()}},q=Ye(e,p,()=>{H(),p.scrollTop=p.scrollHeight},P),B=3e4;let E=null;const L=()=>{E&&(clearTimeout(E),E=null),n.startLive()},I=()=>{E&&clearTimeout(E),E=setTimeout(()=>{E=null,n.stopLive()},B)},k=w=>{y=!1,r!=="expanded"&&(_("expanded"),L(),o?.()),w&&(q?.stop(!0),m(w))},b=()=>{y=!1,q?.stop(!0),_("collapsed"),h?I():n.stopLive(),p.blur(),h&&(p.placeholder=ne),i()},A=()=>{const w=p.value.trim();return p.value="",H(),w};e.addEventListener("pointerdown",w=>{const C=w.target;if(!C.closest(".sa-sb-greet")){if(r!=="collapsed"&&!C.closest(".sa-sb-card, .sa-sb-suggestion, .sa-sb-pill")){b();return}if(r==="collapsed"&&!C.closest(".sa-sb-card, .sa-sb-suggestion")){if(v&&!C.closest(".sa-sb-pill")){R();return}P()}}}),e.querySelectorAll(".sa-fin-person-link").forEach(w=>w.addEventListener("click",C=>{C.preventDefault(),C.stopPropagation(),k(),n.requestPerson()})),u.addEventListener("click",P),e.querySelector(".sa-sb-greet")?.addEventListener("click",P),p.addEventListener("focus",P),p.addEventListener("input",H);const M=()=>{if(n.busy())return;q?.stop(!0);const w=A();w?k(w):P()};u.addEventListener("submit",w=>{w.preventDefault(),M()}),u.querySelector(".sa-sb-submit")?.addEventListener("click",w=>{n.busy()&&(w.preventDefault(),n.stop())}),p.addEventListener("keydown",w=>{w.key==="Enter"&&!w.shiftKey&&(w.preventDefault(),M())});for(const w of d)w.addEventListener("click",C=>{C.preventDefault(),C.stopPropagation(),k((w.textContent||"").trim())});return f.addEventListener("click",w=>{w.stopPropagation(),b()}),e.querySelector(".sa-fin-new")?.addEventListener("click",()=>{n.reset()&&(h=!1,p.placeholder=t.placeholder,g(),$(),p.focus())}),{element:e,close:()=>{r!=="collapsed"?b():R()},resume:n.startLive,suspend:n.stopLive}}function sn(e,t,n,i,o,s,l){const r=n.layout==="search-bar",u=e.createElement("div");u.className=r?"sa-panel-searchbar collapsed":"sa-panel-fin";const p=Qt(e,t,n.agentId,f=>{u.querySelectorAll(".sa-fin-new").forEach(a=>{a.disabled=f}),u.querySelectorAll(".sa-fin-send-btn, .sa-sb-submit").forEach(a=>{a.classList.toggle("sa-stop",f),a.setAttribute("aria-label",f?"Stop":"Send"),a.disabled=!f&&a.classList.contains("inactive")})},n);return r?on(u,n,p,i,o,s,l):nn(e,u,n,p,i,l)}const rn=/^((?!chrome|android).)*safari/i,an='<svg><filter id="sa-widget-goo-f"><feGaussianBlur stdDeviation="5"/><feColorMatrix values="1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 18 -15" result="g"/><feComposite in="SourceGraphic" in2="g" operator="atop"/></filter></svg>';function ln(e){return!rn.test(e.navigator.userAgent)&&!e.matchMedia("(prefers-reduced-motion: reduce)").matches}const cn=e=>1-Math.exp(-8.38*e)*(Math.cos(6.283*e)+1.333*Math.sin(6.283*e)),dn=e=>e<.5?2*e*e:1-2*(1-e)**2;function un(e,t,n,i,o){const s=[-9,-9,n+10,n+10,n/2+5],l=[-14,n+11,n+20,n+20,n/2+10],r=[-5,-5,i+10,o+10,27],[u,p,f]=t?[s,l,r]:[r,l,s],a=t?.25:.6,c=e<a,d=c?e/a:(e-a)/(1-a),g=e>=1?1:c||!t?dn(d):cn(d),h=c?u:p,m=c?p:f,$=h.map((H,_)=>H+(m[_]-H)*g),[v,y,x,S,T]=$;return{shape:$,clip:[o-(y+S-5),v+5,y+5,i-(v+x-5),T-5].map(H=>Math.max(0,H)),show:t?Math.min(1,Math.max(0,(e-.27)/.13)):Math.max(0,1-e/.2),twin:Math.min(1,(t?1-e:e)/.6)}}function pn(e,t,n,i,o,s){const l=e.defaultView??window,r=e.createElement("div");r.id="sa-widget-goo";const u=t.offsetWidth,p=t.offsetHeight;r.style.width=`${u}px`,r.style.height=`${p}px`,W(r,`${an}<div></div><div></div>`);const[f,a]=Array.from(r.querySelectorAll("div")),c=i.position==="bottom-left",d=(v,y)=>t.style.setProperty(v,y,"important"),g=()=>{for(const v of["clip-path","opacity","box-shadow"])t.style.removeProperty(v);n&&(n.style.opacity="")};let h=!1,m=0;const $=v=>{if(h)return;const y=m?Math.min(1,Math.max(0,(v-m)/(o?700:500))):0,x=un(y,o,i.size,u,p),[S,T,H,_,R]=x.shape,[P,q,B,E,L]=x.clip;if(a.style.cssText=`${c?"left":"right"}:${S}px;bottom:${T}px;width:${H}px;height:${_}px;border-radius:${R}px`,f.style.transform=`scale(${x.twin})`,d("clip-path",`inset(${P}px ${c?E:q}px ${B}px ${c?q:E}px round ${L}px)`),d("opacity",`${x.show}`),n&&(n.style.opacity=`${1-x.show}`),i.panelSurface==="glass"&&(r.style.opacity=`${1-x.show}`),y<1){l.requestAnimationFrame(I=>{m||(m=l.performance.now()),$(I)});return}g(),r.style.opacity="",r.classList.add("done"),setTimeout(()=>r.remove(),300),s()&&n&&(n.style.display="none")};return n&&!o&&(n.style.display=""),d("box-shadow","none"),e.body.appendChild(r),$(0),()=>{h=!0,g(),r.remove()}}function fn(e,t,n){const i=e.defaultView??window,o=e.createElement("div");o.id="sa-widget-glass",e.body.appendChild(o);const s=()=>{const r=t.getBoundingClientRect(),u=[["left",r.left+n.offsetLeft],["top",r.top+n.offsetTop],["width",n.offsetWidth],["height",n.offsetHeight]];for(const[p,f]of u)o.style.setProperty(p,`${f}px`,"important")},l=new(n.ownerDocument.defaultView??i).ResizeObserver(s);return l.observe(n),i.addEventListener("resize",s),{show(r){s(),o.classList.toggle("open",r)},remove(){l.disconnect(),i.removeEventListener("resize",s),o.remove()}}}function hn(e,t){const n=`fill="none" stroke="${t}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"`;switch(e){case"chat":return`<svg viewBox="0 0 24 24" ${n}><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`;case"smiley":return`<svg viewBox="0 0 24 24" ${n}><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>`;case"arrow-up":return`<svg viewBox="0 0 24 24" ${n}><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;case"grid":return`<svg viewBox="0 0 24 24" ${n}><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>`;case"lines":return`<svg viewBox="0 0 24 24" fill="${t}"><rect x="5" y="4" width="14" height="1.5" rx="0.5"/><rect x="5" y="8" width="14" height="1.5" rx="0.5"/><rect x="5" y="12" width="14" height="1.5" rx="0.5"/><rect x="5" y="16" width="14" height="1.5" rx="0.5"/><rect x="5" y="20" width="14" height="1.5" rx="0.5"/></svg>`;default:return""}}function Je(){return typeof window.matchMedia=="function"?window.matchMedia("(prefers-reduced-motion: reduce)"):null}const be=["M50 18C67.7 18 82 32.3 82 50C82 67.7 67.7 82 50 82C32.3 82 18 67.7 18 50C18 32.3 32.3 18 50 18Z","M50 16C68.8 16 80.5 33.2 80.5 50C80.5 66.8 67.1 81 50 81C32.9 81 16.5 68.5 16.5 50C16.5 31.5 31.2 16 50 16Z","M50 19.5C66.8 19.5 83.5 31.5 83.5 50C83.5 68.5 68.8 84 50 84C31.2 84 19 67.1 19 50C19 32.9 33.2 19.5 50 19.5Z","M50 17C68.2 17 82.5 32.1 82.5 50C82.5 67.9 66.8 80.5 50 80.5C33.2 80.5 17 68.2 17 50C17 31.8 31.8 17 50 17Z"],Ze='<animate attributeName="ry" dur="7s" repeatCount="indefinite" keyTimes="0;0.93;0.955;0.98;1" values="7.5;7.5;0.6;7.5;7.5" calcMode="linear"/>';function gn(e){const t=`<animate attributeName="d" dur="14s" repeatCount="indefinite" calcMode="spline" keyTimes="0;0.25;0.5;0.75;1" keySplines="0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1" values="${be.join(";")};${be[0]}"/>`;return`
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
d="${be[0]}">${t}</path>
<g id="sa-widget-blob-face">
<ellipse class="sa-blob-eye" cx="41" cy="47" rx="5.5" ry="7.5" fill="#fff">${Ze}</ellipse>
<ellipse class="sa-blob-eye" cx="59" cy="47" rx="5.5" ry="7.5" fill="#fff">${Ze}</ellipse>
<path d="M43.5 61Q50 66.5 56.5 61" stroke="#fff" stroke-width="2.4"
stroke-linecap="round" fill="none" opacity="0.95"/>
</g>
</svg>
</div>
`}function mn(e){const t=e.querySelector("#sa-widget-blob-svg");if(!t?.pauseAnimations)return;const n=o=>{o?(t.setCurrentTime(0),t.pauseAnimations()):t.unpauseAnimations()},i=Je();n(i?.matches===!0),i?.addEventListener?.("change",o=>n(o.matches))}function bn(e,t){const n=e.defaultView??window,i=t.querySelector("#sa-widget-blob-face");if(!i)return;const o=3.5,s=h=>Math.max(-o,Math.min(o,h)),l=(h,m)=>i.setAttribute("transform",`translate(${s(h).toFixed(2)}, ${s(m).toFixed(2)})`),r=Je(),u=()=>r?.matches===!0;if(!("ontouchstart"in n||n.navigator.maxTouchPoints>0)){e.addEventListener("mousemove",h=>{if(u())return;const m=t.getBoundingClientRect(),$=(h.clientX-(m.left+m.width/2))/(n.innerWidth/2),v=(h.clientY-(m.top+m.height/2))/(n.innerHeight/2);l($*o,v*o)});return}let f=Math.random()*Math.PI*2,a=Math.random()*Math.PI*2,c=!1;const d=()=>{if(u()){c=!1;return}f+=.008,a+=.006,l(Math.sin(f)*o*.7+Math.sin(f*2.3)*o*.3,Math.cos(a)*o*.5+Math.sin(a*1.7)*o*.2),n.requestAnimationFrame(d)},g=()=>{c||u()||(c=!0,n.requestAnimationFrame(d))};g(),r?.addEventListener?.("change",g)}const xe="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",se="ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace";function xn(e){return`
.sa-fin-work,.sa-fin-trail{font:12px/18px ${se};letter-spacing:0;color:${e.textMuted};}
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
`}function wn(e){return`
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
font:12.5px ${se};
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
`}const Qe="blur(24px) saturate(180%)",yn={light:{frame:"rgba(250,250,251,0.58)",edge:"rgba(255,255,255,0.65)",well:"rgba(255,255,255,0.42)",bubble:"rgba(255,255,255,0.66)"},dark:{frame:"rgba(22,22,26,0.55)",edge:"rgba(255,255,255,0.12)",well:"rgba(8,8,10,0.28)",bubble:"rgba(255,255,255,0.09)"}};function vn(e){const t=yn[e];return`
    .sa-panel-fin, .sa-sb-card { background: ${t.frame}; border-color: ${t.edge}; }
    .sa-fin-well { background: ${t.well}; border-color: ${t.edge}; }
    .sa-fin-privacy { background: ${t.bubble}; }
    .sa-fin-work, .sa-fin-trail { color: inherit; }
  `}function $n(){return`
    #sa-widget-iframe:not(.search-bar-mode), #sa-widget-glass {
      -webkit-backdrop-filter: ${Qe}; backdrop-filter: ${Qe};
    }
    #sa-widget-glass {
      position: fixed; z-index: 2147483646; margin: 0; padding: 0; border: 0;
      border-radius: 22px; pointer-events: none;
      opacity: 0; visibility: hidden; transform-origin: 50% 100%; transform: translateY(8px) scale(0.98);
      transition: opacity 0.2s ease, transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1), visibility 0s 0.3s;
    }
    #sa-widget-glass.open { opacity: 1; visibility: visible; transform: none; transition-delay: 0.06s, 0s, 0s; }
  `}const kn={surface:"#090a0f",surfaceAlt:"#131316",frame:"#131316",well:"#0b0b0e",raised:"#1f1f23",chip:"#1c1c20",chipHover:"#27272c",field:"#18181b",border:"rgba(255,255,255,0.09)",borderSubtle:"rgba(255,255,255,0.06)",borderStrong:"rgba(255,255,255,0.22)",text:"#e4e4e7",textStrong:"#fafafa",textMuted:"#a1a1aa",textFaint:"#76767f",chipShadow:"0 1px 2px rgba(0,0,0,0.3), 0 6px 16px rgba(0,0,0,0.3)",hoverWash:"rgba(255,255,255,0.07)",focusRing:"rgba(255,255,255,0.55)",scrollThumb:"rgba(255,255,255,0.15)",prompt:"#56c271",ink:"#f4f4f5",onInk:"#0b0c10"},Sn={surface:"#ffffff",surfaceAlt:"#ffffff",frame:"#f4f4f5",well:"#ffffff",raised:"#f4f4f5",chip:"#ffffff",chipHover:"#f4f4f5",field:"#ffffff",border:"rgba(0,0,0,0.08)",borderSubtle:"rgba(0,0,0,0.06)",borderStrong:"rgba(0,0,0,0.2)",text:"#27272a",textStrong:"#09090b",textMuted:"#6b6b74",textFaint:"#8e8e98",chipShadow:"0 1px 2px rgba(0,0,0,0.05), 0 4px 12px rgba(0,0,0,0.07)",hoverWash:"rgba(0,0,0,0.05)",focusRing:"rgba(0,0,0,0.45)",scrollThumb:"rgba(0,0,0,0.15)",prompt:"#1a7f37",ink:"#18181b",onInk:"#fafafa"};function En(e){const t=e.trim().replace(/^#/,""),n=t.length===3?t.split("").map(o=>o+o).join(""):t;if(!/^[0-9a-f]{6}$/i.test(n))return .2;const i=o=>{const s=parseInt(n.slice(o,o+2),16)/255;return s<=.03928?s/12.92:((s+.055)/1.055)**2.4};return .2126*i(0)+.7152*i(2)+.0722*i(4)}function et(e){return En(e)>.3?"#0f1115":"#ffffff"}function Cn(e,t){const n=(o,s)=>parseInt(o.slice(1+s*2,3+s*2),16);return`#${[0,1,2].map(o=>Math.round((n(e,o)+n(t,o))/2)).map(o=>o.toString(16).padStart(2,"0")).join("")}`}function we(e){const t=e.theme==="dark"?kn:Sn,n=e.color2??e.color1,i=n.toLowerCase()!==e.color1.toLowerCase();return{...t,theme:e.theme,accent:e.color1,onAccent:et(i?Cn(e.color1,n):e.color1),accentBlend:i?`linear-gradient(135deg, ${e.color1}, ${n})`:e.color1,accentSoft:An(e.color1,e.theme==="dark"?.22:.16),send:n,onSend:et(n)}}function An(e,t){const n=/^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(e.trim());if(!n)return`rgba(127,127,127,${t})`;let i=n[1];i.length===3&&(i=i.split("").map(r=>r+r).join(""));const[o,s,l]=[0,2,4].map(r=>parseInt(i.slice(r,r+2),16));return`rgba(${o},${s},${l},${t})`}function tt(e,t,n){return`
    ${e} {
      width: 32px; height: 32px; border-radius: 50%; flex-shrink: 0;
      display: flex; align-items: center; justify-content: center;
      color: ${n.onSend}; background: ${n.send}; box-shadow: inset 0 0 0 1px ${n.border};
      transition: background-color 0.15s, color 0.15s, opacity 0.15s;
    }
    ${e}:hover { opacity: 0.88; }
    ${t}:not(.sa-stop) { background: ${n.send}; color: ${n.onSend}; opacity: 0.6; box-shadow: inset 0 0 0 1px ${n.border}; cursor: default; }
  `}function Tn(e,t,n){return`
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
width:34px;height:34px;border-radius:50%;color:${e.textStrong};opacity:0.75;
display:flex;align-items:center;justify-content:center;
transition:background-color 0.15s,color 0.15s,opacity 0.15s;
}
.sa-sb-tool:hover{background:${e.hoverWash};opacity:1;}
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
${tt(".sa-sb-submit",".sa-panel-searchbar.expanded .sa-sb-input:placeholder-shown + .sa-sb-actions .sa-sb-submit",e)}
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
`}function Ln(e){const t=we(e),n=we({...e,theme:e.barTheme??e.theme});return`
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0;}
.sa-sr{position:fixed;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;}
body{
font:14px/1.5 ${xe};letter-spacing:-0.006em;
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
${Tn(n,t,e)}
${Mn(t)}
${e.panelSurface==="glass"?vn(e.theme):""}
@keyframes sa-in{from{opacity:0;transform:translateY(4px);}}
@keyframes sa-caret{50%{opacity:0;}}
@media (prefers-reduced-motion:reduce){
*{animation:none !important;transition:none !important;}
}
`}function Mn(e){return`
.sa-fin-header{display:flex;align-items:center;gap:12px;flex-shrink:0;padding:6px 2px 6px 10px;}
.sa-fin-header-left{display:flex;min-width:0;flex:1;font:13px/1.2 ${se};letter-spacing:0;}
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
${wn(e)}
${xn(e)}
.sa-fin-input-container{padding:4px 8px 8px;flex-shrink:0;}
.sa-fin-input-pill{
display:flex;align-items:center;gap:10px;min-height:44px;padding:0 3px 0 14px;
border:1px solid ${e.borderStrong};
border-radius:999px;
box-shadow:none;
transition:border-color 0.15s,box-shadow 0.15s;
}
.sa-fin-input-pill:focus-within{
border-color:${e.accent};
box-shadow:0 0 0 1px ${e.accent};
}
.sa-fin-prompt{color:${e.prompt};font:600 15px/1 ${se};opacity:0.85;transition:opacity 0.15s;}
.sa-fin-input-pill:focus-within .sa-fin-prompt,.sa-sb-pill:focus-within .sa-fin-prompt{opacity:1;}
.sa-fin-input-pill input{
flex:1;min-width:0;background:none;border:0;outline:none;
font:500 14px/1.4 ${xe};letter-spacing:-0.006em;color:${e.textStrong};padding:8px 0;
}
.sa-fin-input-pill input::placeholder{color:${e.textMuted};font-weight:400;}
${tt(".sa-fin-send-btn",".sa-fin-send-btn.inactive",e)}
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
`}function _n(e,t,n){const i=e.size;return`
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
`}const nt="circle(50% at 50% 50%)",Nn={aurora:"linear-gradient(135deg,#a78bfa 0%,#60a5fa 30%,#34d399 60%,#a78bfa 100%)",sunset:"linear-gradient(135deg,#f97316 0%,#ec4899 50%,#8b5cf6 100%)",ocean:"linear-gradient(135deg,#0ea5e9 0%,#6366f1 50%,#8b5cf6 100%)",neon:"linear-gradient(135deg,#22d3ee 0%,#a855f7 50%,#f43f5e 100%)",candy:"linear-gradient(135deg,#f472b6 0%,#c084fc 50%,#818cf8 100%)",emerald:"linear-gradient(135deg,#10b981 0%,#059669 50%,#047857 100%)",midnight:"linear-gradient(135deg,#1e1b4b 0%,#312e81 50%,#4338ca 100%)",fire:"linear-gradient(135deg,#ef4444 0%,#f97316 50%,#eab308 100%)",frost:"linear-gradient(135deg,#e0f2fe 0%,#bae6fd 30%,#93c5fd 60%,#bfdbfe 100%)"};function Hn(e){switch(e.style){case"solid":return`background:${e.color1};`;case"glass":return`background:${e.color1}44;backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border:1px solid ${e.color1}55;`;case"liquid-glass":return`
background:linear-gradient(135deg,rgba(255,255,255,0.15) 0%,rgba(255,255,255,0.05) 100%);
backdrop-filter:blur(24px) saturate(1.8);
-webkit-backdrop-filter:blur(24px) saturate(1.8);
border:1.5px solid rgba(255,255,255,0.25);
box-shadow:inset 0 1px 2px rgba(255,255,255,0.3),inset 0 -1px 2px rgba(0,0,0,0.05),0 8px 32px rgba(0,0,0,0.08);
`;case"blob":return"background:transparent;";default:return`background:${Nn[e.style]||`linear-gradient(135deg,${e.color1},${e.color2})`};`}}function ee(e,t,n=0){return e==="bottom-left"?`bottom:${t+n}px;left:${t}px;right:auto;`:`bottom:${t+n}px;right:${t}px;left:auto;`}function it(e){return e.replace(/;/g," !important;")}function In(e){const t=e.style==="blob",n=e.style==="liquid-glass",i=we(e),o=e.position==="bottom-left";return`
#sa-widget-bubble{
position:fixed;${ee(e.position,e.offset)}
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
${n?"border-radius:50%;":`clip-path:${nt};`}
${Hn(e)}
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
position:fixed;${ee(e.position,e.offset,e.size+12)}
z-index:2147483646;box-sizing:border-box;margin:0;
max-width:min(320px,calc(100vw - ${e.offset*2+8}px));padding:7px 14px;border-radius:999px;
background:${i.chip};color:${i.textStrong};border:1px solid ${i.border};box-shadow:${i.chipShadow};
font:500 13px/1.5 ${xe};letter-spacing:-0.006em;text-align:left;cursor:pointer;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
transform-origin:${o?"left":"right"} bottom;
animation:sa-greet-in 0.32s cubic-bezier(0.2,0.8,0.2,1);
transition:opacity 0.25s ease,transform 0.25s ease;
}
#sa-widget-greet.out{opacity:0;transform:translateY(6px) scale(0.98);}
@keyframes sa-greet-in{from{opacity:0;transform:translateY(8px) scale(0.96);}}
${_n(e,i,ee(e.position,e.offset+4))}
${e.rings?`
@keyframes sa-ring-pulse{
0%{transform:scale(1);opacity:0.4;}
100%{transform:scale(1.8);opacity:0;}
}
#sa-widget-ring-1,#sa-widget-ring-2{
position:fixed;${ee(e.position,e.offset)}
width:${e.size}px;height:${e.size}px;
z-index:2147483646;clip-path:${nt};
background:${e.color1}22;pointer-events:none;
}
#sa-widget-ring-1{animation:sa-ring-pulse 2s cubic-bezier(0,0,0.2,1) infinite;}
#sa-widget-ring-2{animation:sa-ring-pulse 2.5s cubic-bezier(0,0,0.2,1) infinite;animation-delay:0.3s;}
`:""}
${it(`
#sa-widget-iframe{
position:fixed;${ee(e.position,e.offset+4)}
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
${e.panelSurface==="glass"?it($n()):""}
@media (prefers-reduced-motion:reduce){
#sa-widget-bubble,#sa-widget-blob-svg,#sa-widget-ring-1,#sa-widget-ring-2,
#sa-widget-bubble-inner::before,#sa-widget-greet{animation:none !important;}
#sa-widget-greet{transition:none !important;}
#sa-widget-iframe:not(.search-bar-mode){transform:none !important;}
#sa-widget-iframe.search-bar-mode,#sa-widget-glass{transition:none !important;}
}
`}const ot="If this page sends a Content-Security-Policy, it must allow the widget script in script-src, the API in connect-src, 'unsafe-inline' in style-src, and, if it limits Trusted Types, the policy support-widget.",st=40,Pn=8,rt=12;function Dn(e){const t=pe(e).length,n=t?t*st+(t-1)*Pn+rt:0;return e.barHeight+8+n}function Rn(e){return e.barHeight+8+st+rt}function qn(e,t){const n=e.createElement("div");return n.id="sa-widget-bubble",n.setAttribute("role","button"),n.setAttribute("tabindex","0"),n.setAttribute("aria-label",`Open ${t.agentName}`),W(n,t.style==="blob"?gn(t):`<div id="sa-widget-bubble-inner">
<div id="sa-widget-bubble-icon">${hn(t.icon,t.iconColor)}</div>
</div>`),e.body.appendChild(n),t.style==="blob"&&(mn(n),bn(e,n)),n}function zn({doc:e,design:t,agentId:n,api:i}){const o=e.defaultView??window,s=t.layout==="search-bar";let l=!1,r=!1,u=null,p=null;const f=e.createElement("style");f.id="sa-widget-styles",f.textContent=In(t),e.head.appendChild(f);const a=[];if(t.rings&&!s)for(const b of["sa-widget-ring-1","sa-widget-ring-2"]){const A=e.createElement("div");A.id=b,e.body.appendChild(A),a.push(A)}const c=s?null:qn(e,t),d=e.createElement("iframe");d.id="sa-widget-iframe";const g=(b,A)=>d.style.setProperty(b,A,"important");s&&(d.classList.add("search-bar-mode"),g("width",`${t.barWidth+48}px`),g("max-width","calc(90vw + 48px)")),d.title=t.agentName;const h=s?"sa_widget_card_size":"sa_widget_panel_size",m=s?ce:V,$=t.offset*2+8;let v;function y(b,A,M){const w=s?Math.min(ce.maxWidth,o.innerWidth*.9):Math.min(o.innerWidth-$,Math.max(V.width,o.innerWidth*V.maxWidthShare)),C=s?Math.min(ce.maxHeight,o.innerHeight*.85):o.innerHeight-$,j=Math.round(Math.min(w,Math.max(m.minWidth,b))),N=Math.round(Math.min(C,Math.max(m.minHeight,A)));if(g("width",`${j}px`),g("height",`${N}px`),M){g("transition","none"),clearTimeout(v),v=setTimeout(()=>g("transition",""),250);try{o.localStorage.setItem(h,`${j}x${N}`)}catch{}}}function x(){if(o.innerWidth<=900)return;let b=null;try{b=o.localStorage.getItem(h)}catch{}const A=/^(\d+)x(\d+)$/.exec(b||"");A&&y(Number(A[1]),Number(A[2]),!1)}s||x(),d.setAttribute("loading","lazy"),e.body.appendChild(d);function S(){if(!(r||!d.contentDocument))try{T(d.contentDocument)}catch(b){console.error(`[support-widget] stopped — ${ot} (${b instanceof Error?b.message:b})`),k()}}function T(b){const A=o.getComputedStyle(e.documentElement).colorScheme||"normal";b.documentElement.style.colorScheme=A,d.style.colorScheme=A;const M=b.createElement("style");M.textContent=Ln(t),b.head.appendChild(M),u=sn(b,i,{...t,agentId:n},()=>{s?(l=!1,d.classList.remove("open")):R(!1)},()=>{l=!0,d.classList.add("open")},(C,j)=>{const N=C==="primed"||j,U=(b.querySelector(".sa-sb-pill")?.offsetHeight??0)-t.barHeight;if(d.classList.toggle("primed",N),d.classList.toggle("open",C==="expanded"),p?.show(C==="expanded"),C==="collapsed"){const Y=d.offsetWidth,ae=d.offsetHeight;d.style.setProperty("transition","none","important"),d.style.setProperty("width",`${Y}px`,"important"),d.style.setProperty("height",`${ae}px`,"important"),setTimeout(()=>{g("width",`${t.barWidth+48}px`),g("height",""),setTimeout(()=>d.style.removeProperty("transition"),50)},160)}else g("width",C==="expanded"?"":`${t.barWidth+48}px`),g("height",N?`${(C==="primed"?Dn(t)+Math.max(0,U):Rn(t))+48}px`:"");C==="expanded"&&x()},(C,j)=>y(C,j,!0)),b.body.appendChild(u.element),s&&t.panelSurface==="glass"&&(p=fn(e,d,u.element.querySelector(".sa-sb-card")));const w=u.element;s||o.requestAnimationFrame(()=>w.classList.add("open")),r=!0,b.addEventListener("keydown",P)}function H(){if(d.contentDocument?.readyState==="complete"){S();return}d.addEventListener("load",S,{once:!0}),o.setTimeout(S,50)}let _=null;function R(b){const A=e.activeElement===d,M=ln(o);if(l=b,d.classList.toggle("sa-goo",M),d.classList.toggle("open",b),_?.(),_=M?pn(e,d,c,t,b,()=>l):null,b){I(),c&&!M&&(c.style.display="none");for(const w of a)w.style.display="none";H(),u?.resume(),o.requestAnimationFrame(()=>d.contentDocument?.querySelector('[aria-label="Ask a question"]')?.focus());return}u?.suspend(),o.setTimeout(()=>{if(!l){c&&(c.style.display="");for(const w of a)w.style.display="";A&&c?.focus()}},220)}function P(b){b.key==="Escape"&&(s?u?.close():l&&R(!1))}function q(){l&&(e.hidden?u?.suspend():u?.resume())}const B=()=>u?.close();let E=null,L;function I(){clearTimeout(L),E?.remove(),E=null}if(c&&t.greeting){const b=e.createElement("div");b.id="sa-widget-greet",b.setAttribute("aria-hidden","true"),b.textContent=t.greeting,b.addEventListener("click",()=>R(!0)),e.body.appendChild(b),E=b,L=setTimeout(()=>{b.classList.add("out"),L=setTimeout(I,260)},3e3)}function k(){u?.suspend(),e.removeEventListener("keydown",P),e.removeEventListener("pointerdown",B),e.removeEventListener("visibilitychange",q),I(),_?.();for(const b of[f,c,d,p,...a])b?.remove()}return s?H():c&&(c.addEventListener("click",()=>R(!l)),c.addEventListener("keydown",b=>{(b.key==="Enter"||b.key===" ")&&(b.preventDefault(),R(!l))})),e.addEventListener("keydown",P),e.addEventListener("visibilitychange",q),s&&e.addEventListener("pointerdown",B),k}const Wn=3e4;async function ye(e,t,{fromTheStart:n=!1}={}){const{liveBase:i,cursor:o,withSession:s}=e,l=o.conversationId;if(!l)return[];const r=o.cursor&&!n?`?after=${encodeURIComponent(o.cursor)}`:"",u=`${i}/${l}/messages${r}`;try{const p=await s(t,a=>fetch(u,{headers:{Authorization:`Bearer ${a}`}}));if(p.status===404&&o.forget(l),!p.ok)return null;const f=await p.json();return o.advance(f?.cursor),Array.isArray(f?.messages)?f.messages:[]}catch{return null}}function Bn(e,t,n,i=()=>!0){const{liveBase:o,cursor:s,withSession:l}=e;let r=!1,u=null,p=0;const f=c=>{s.advance(c.cursor),n(c)};async function a(c){const d=c.getReader(),g=new TextDecoder;let h="",m="",$=!1;for(;!r;){const{done:v,value:y}=await d.read();if(v)break;h+=g.decode(y,{stream:!0});const x=h.split(`
`);h=x.pop()||"";for(const S of x)if(!S.startsWith(":")){if(S.startsWith("event: ")){m=S.slice(7).trim();continue}if(S.startsWith("data: "))try{const T=JSON.parse(S.slice(6));m==="message"&&($=!0,f(T)),(m==="busy"||m==="error")&&(p+=1)}catch{}}}return $}return(async()=>{for(;!r&&i();){if(!s.conversationId){await Pe(1e3);continue}try{u=new AbortController;const d=s.cursor?`?after=${encodeURIComponent(s.cursor)}`:"",g=`${o}/${s.conversationId}/messages/stream${d}`,h=u.signal,m=await l(t,y=>fetch(g,{headers:{Authorization:`Bearer ${y}`,Accept:"text/event-stream"},signal:h}));if(!m.ok||!m.body)throw new Error(`channel ${m.status}`);const $=Date.now();(await a(m.body)||Date.now()-$>=Wn)&&(p=0)}catch{p+=1}if(r||!i())break;const c=p>=2;if(c)for(const d of await ye(e,t)??[])n(d);await Pe(On(p,c))}})(),()=>{r=!0,u?.abort()}}function On(e,t){return t?Wt:e===0?Ot:Math.min(1e3*2**(e-1),Bt)}function jn(e){const t=Number(e);return new Error(t>0?`Too many messages just now — try again in ${t<90?`${t}s`:`${Math.ceil(t/60)} min`}.`:"Too many messages just now — try again shortly.")}function Gn(e){return new Error(e?`Busier than usual right now — try again in ${e}s.`:"Busier than usual right now — please try again in a moment.")}function Fn(e){const t=De(),n=jt(),i=`${e}/api/v1/public/chat`,o=Ft(`${e}/api/v1/public/session`),s={liveBase:`${e}/api/v1/public/conversations`,cursor:n,withSession:o};function l(r,u,p,f){return o(r,a=>fetch(i,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${a}`,Accept:p},body:JSON.stringify({message:u,conversation_id:n.conversationId}),signal:f}))}return{sessionId:t,getConversationId(){return n.conversationId},async sendAgentMessage(r,u,p,f){try{let a=await l(u,r,"text/event-stream",f);if(a.status===503&&(p.onStatus?.("Busier than usual — one moment…"),await Re(a.headers.get("Retry-After")),a=await l(u,r,"text/event-stream",f)),a.status===429)throw jn(a.headers.get("Retry-After"));if(a.status===503)throw Gn(a.headers.get("Retry-After"));if(a.status===413||a.status===422)throw new Error("That message is too long — keep it under 2,000 characters.");if(!a.ok)throw new Error(`API error: ${a.status}`);if(!a.body||!(a.headers.get("content-type")||"").includes("text/event-stream")){const $=await a.json();n.remember($.conversation_id),p.onChunk($.message),p.onDone($);return}const c=a.body.getReader(),d=new TextDecoder;let g="",h,m="";for(;;){const{done:$,value:v}=await c.read();if($)break;g+=d.decode(v,{stream:!0});const y=g.split(`
`);g=y.pop()||"";for(const x of y){if(x.startsWith("event: ")){m=x.slice(7).trim();continue}if(!x.startsWith("data: "))continue;const S=x.slice(6).trim();if(!S)continue;let T;try{T=JSON.parse(S)}catch{continue}if(m==="status"&&typeof T.text=="string"&&p.onStatus?.(T.text),m==="step"&&p.onStep?.(T),m==="draft"&&typeof T.text=="string"&&p.onDraft?.(T.text),m==="token"&&typeof T.text=="string"&&p.onChunk(T.text),m==="metadata"&&(h=T,n.remember(h.conversation_id)),m==="error")throw new Error(typeof T.message=="string"?T.message:"Stream failed")}}p.onDone(h)}catch(a){p.onError(a instanceof Error?a:new Error(String(a)))}},async rate(r,u,p,f=""){const a=n.conversationId;if(!a)return!1;try{return(await o(r,d=>fetch(`${s.liveBase}/${a}/feedback`,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${d}`},body:JSON.stringify({run_ref:u,rating:p,comment:f})}))).ok}catch{return!1}},async requestPerson(r,u="",p=""){const f=n.conversationId;if(!f)return null;try{const a=await o(r,d=>fetch(`${s.liveBase}/${f}/handoff`,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${d}`},body:JSON.stringify({email:u,note:p})}));if(!a.ok)return null;const c=await a.json();return{ticket_id:c.ticket_id??null,message:String(c.message||""),human_available:!!c.human_available}}catch{return null}},catchUp:r=>ye(s,r),history:r=>ye(s,r,{fromTheStart:!0}),hasConversation:()=>!!n.conversationId,forget:()=>n.forget(),openReplyChannel:(r,u,p)=>Bn(s,r,u,p)}}const at=typeof document<"u"?document.currentScript||document.querySelector("script[data-agent-id]")||document.querySelector('script[src*="widget.js"]'):null,lt="[support-widget]";function re(e){console.error(`${lt} not started — ${e}`)}function Un(){const e=at?.src;if(!e)return null;try{return new URL(e,window.location.href).origin}catch{return null}}function Yn(e){return`override${e.charAt(0).toUpperCase()}${e.slice(1)}`}function Vn(){const e=window.AgentConfig||{},t=at?.dataset||{},n=(e.agentId||t.agentId||"").trim(),i=(e.apiBase||t.apiBase||Un()||"").replace(/\/+$/,""),o={},s=[];for(const l of $e){const r=t[Yn(l)],u=e.overrides?.[l];u!==void 0?o[l]=String(u):r!==void 0&&(o[l]=r),t[l]!==void 0&&s.push(l)}return s.length&&console.warn(`${lt} ignoring design attributes on the snippet (${s.join(", ")}). The design now comes from Dashboard → Playground and syncs on its own. Copy the shorter snippet to silence this, or rename an attribute to data-override-* to keep pinning it on this page.`),{agentId:n,apiBase:i,overrides:o}}function Kn(){const e=window.AgentConfig;return!e?.preview||!e.design?null:e.design}const Xn=1200;async function Jn(e,t){const n=`${e}/api/v1/agents/public/${encodeURIComponent(t)}/config`;let i=`${e} did not respond`;for(let o=0;o<2;o++){try{const s=await fetch(n,{credentials:"omit"});if(s.ok)return{ok:!0,config:await s.json()};if(s.status===404)return{ok:!1,reason:`${e} does not know agent "${t}"`};if(s.status===403)return{ok:!1,reason:`this page (${window.location.origin}) is not a registered domain for agent "${t}". Register it in the dashboard under Deploy → Registered domains, then reload.`};if(s.status<500)return{ok:!1,reason:`${e} refused the config request (HTTP ${s.status})`};i=`${e} returned HTTP ${s.status}`}catch{i=`could not reach ${e} (network error, or its CORS policy does not allow ${window.location.origin})`}o===0&&await new Promise(s=>setTimeout(s,Xn))}return{ok:!1,reason:i}}async function Zn(){const e=Vn();if(!e.agentId)return re("the snippet has no data-agent-id. Copy it again from Dashboard → Deploy.");if(!e.apiBase)return re("the snippet has no data-api-base and this script was not loaded from a URL, so there is no API to talk to.");const t=Kn();let n;if(t)n=t;else{const i=await Jn(e.apiBase,e.agentId);if(!i.ok)return re(i.reason);n=i.config}try{ve=zn({doc:document,design:$t(n,e.overrides),agentId:e.agentId,api:Fn(e.apiBase)})}catch(i){document.querySelectorAll('[id^="sa-widget"]').forEach(o=>o.remove()),re(`${ot} (${i instanceof Error?i.message:i})`)}}let ve=null;function Qn(){ve?.(),ve=null}function ct(){if(typeof document>"u"||window.__saWidgetMounted||document.getElementById("sa-widget-iframe"))return;window.__saWidgetMounted=!0;const e=()=>{Zn().finally(()=>{window.__saWidgetMounted=!1})};document.body?e():window.addEventListener("DOMContentLoaded",e)}return document.readyState==="loading"?document.addEventListener("DOMContentLoaded",ct):ct(),le.destroy=Qn,Object.defineProperty(le,Symbol.toStringTag,{value:"Module"}),le})({});
//# sourceMappingURL=widget.js.map
