"use strict";
const STATUSES=["New","In Progress","Waiting","Resolved","Closed"];
const NEXT={"New":["In Progress"],"In Progress":["Waiting","Resolved"],"Waiting":["In Progress","Resolved"],"Resolved":["Closed","In Progress"],"Closed":["In Progress"]};
const PRIORITIES=["Critical","High","Medium","Low"];
const SLA_HOURS={Critical:4,High:8,Medium:24,Low:72};
const CATEGORIES=["Hardware","Software","Network","Account & Access","Email","Printer","Other"];
const KEY="yash-helpdesk-demo-v1";
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function seed(){const now=Date.now(),h=3600e3;const mk=(id,title,req,cat,pri,status,ageH)=>({id,title,desc:"",requester:req,category:cat,priority:pri,status,created:now-ageH*h,due:now-ageH*h+SLA_HOURS[pri]*h,resolved:(status==="Resolved"||status==="Closed")?now-ageH*h/2:null});
return[mk(1,"[Demo] VPN drops every 10 minutes","A. Singh","Network","High","In Progress",3),
mk(2,"[Demo] Password reset / account locked","J. Lee","Account & Access","Medium","New",1),
mk(3,"[Demo] Printer on floor 2 jamming","M. Garcia","Printer","Low","Waiting",30),
mk(4,"[Demo] Outlook not syncing mailbox","S. Patel","Email","High","New",9),
mk(5,"[Demo] New starter laptop setup","HR Team","Hardware","Medium","In Progress",5),
mk(6,"[Demo] Wi-Fi dead zone in meeting room","R. Chen","Network","Critical","New",6),
mk(7,"[Demo] Software install request: PDF editor","K. Brown","Software","Low","Resolved",50),
mk(8,"[Demo] Monitor flickering","D. Wilson","Hardware","Medium","Closed",80)];}
let tickets;
try{tickets=JSON.parse(localStorage.getItem(KEY))||seed();}catch(e){tickets=seed();}
function save(){try{localStorage.setItem(KEY,JSON.stringify(tickets));}catch(e){}}
function fmt(ts){return new Date(ts).toLocaleString([],{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"});}
function slaState(t){if(t.status==="Resolved"||t.status==="Closed")return["ok","SLA met/closed"];const left=t.due-Date.now();if(left<0)return["breached","SLA breached"];if(left<SLA_HOURS[t.priority]*3600e3*0.25)return["atrisk","SLA at risk"];return["ok","Within SLA"];}
function render(){
 const open=tickets.filter(t=>!["Resolved","Closed"].includes(t.status));
 const breached=open.filter(t=>t.due<Date.now()).length;
 const atrisk=open.filter(t=>slaState(t)[1]==="SLA at risk").length;
 const done=tickets.filter(t=>t.resolved);
 const avg=done.length?(done.reduce((a,t)=>a+(t.resolved-t.created),0)/done.length/3600e3).toFixed(1)+" h":"—";
 $("stats").innerHTML=[[tickets.length,"Total tickets"],[open.length,"Open"],[breached,"SLA breached"],[atrisk,"SLA at risk"],[avg,"Avg resolution"]]
  .map(([v,l])=>`<div class="card"><div class="stat">${v}</div><div class="label">${l}</div></div>`).join("");
 const q=$("search").value.toLowerCase(),fs=$("fstatus").value,fp=$("fpriority").value;
 const rows=tickets.filter(t=>(!fs||t.status===fs)&&(!fp||t.priority===fp)&&(!q||(t.title+t.requester+t.category).toLowerCase().includes(q)))
  .sort((a,b)=>b.created-a.created);
 $("list").innerHTML=rows.length?rows.map(t=>{const[cls,lab]=slaState(t);return `<article class="ticket">
  <h3>#${t.id} ${esc(t.title)}</h3>
  <div class="meta"><span class="pill">${esc(t.status)}</span> <span class="pill p-${t.priority}">${t.priority} · SLA ${SLA_HOURS[t.priority]}h</span>
  <span class="pill">${esc(t.category)}</span></div>
  ${t.desc?`<p>${esc(t.desc)}</p>`:""}
  <p class="meta">Requester: ${esc(t.requester)} · Created ${fmt(t.created)} · Due ${fmt(t.due)} · <span class="${cls}">${lab}</span></p>
  <div class="actions">${STATUSES.map(s=>{const allowed=NEXT[t.status].includes(s);
   return `<button type="button" class="${allowed?"":"secondary"}" data-id="${t.id}" data-to="${s}" ${allowed?"":"disabled title='Invalid transition from "+t.status+"'"}>${s==="In Progress"&&(t.status==="Resolved"||t.status==="Closed")?"Reopen":s}</button>`;}).join("")}</div>
 </article>`;}).join(""):'<div class="card">No tickets match. Try clearing search/filters or create one.</div>';
 document.querySelectorAll("[data-to]").forEach(b=>b.addEventListener("click",()=>transition(+b.dataset.id,b.dataset.to)));
 save();
}
function transition(id,to){const t=tickets.find(x=>x.id===id);if(!t)return;
 if(!NEXT[t.status].includes(to)){$("msg").textContent=`Blocked: ${t.status} → ${to} is not a valid transition.`;return;}
 t.status=to;t.resolved=(to==="Resolved"||to==="Closed")?Date.now():null;
 $("msg").textContent=`Ticket #${id} moved to ${to}.`;render();}
for(const s of STATUSES)$("fstatus").insertAdjacentHTML("beforeend",`<option>${s}</option>`);
for(const p of PRIORITIES){$("fpriority").insertAdjacentHTML("beforeend",`<option>${p}</option>`);$("t-priority").insertAdjacentHTML("beforeend",`<option>${p}</option>`);}
for(const c of CATEGORIES)$("t-category").insertAdjacentHTML("beforeend",`<option>${c}</option>`);
$("t-priority").value="Medium";
["search","fstatus","fpriority"].forEach(id=>$(id).addEventListener("input",render));
$("toggleForm").addEventListener("click",()=>{$("form").hidden=!$("form").hidden;});
$("reset").addEventListener("click",()=>{tickets=seed();$("msg").textContent="Demo reset to seed tickets.";render();});
$("form").addEventListener("submit",e=>{e.preventDefault();const pri=$("t-priority").value,now=Date.now();
 tickets.push({id:Math.max(0,...tickets.map(t=>t.id))+1,title:$("t-title").value.trim(),desc:$("t-desc").value.trim(),
 requester:$("t-requester").value.trim(),category:$("t-category").value,priority:pri,status:"New",created:now,due:now+SLA_HOURS[pri]*3600e3,resolved:null});
 e.target.reset();$("t-priority").value="Medium";$("form").hidden=true;$("msg").textContent="Ticket created with SLA due "+fmt(now+SLA_HOURS[pri]*3600e3)+".";render();});
render();
