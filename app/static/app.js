"use strict";
const $=id=>document.getElementById(id);
const state={token:null,role:null,username:null,snapshot:null,run:null,runs:[],proposals:[],events:[],findingPage:0,sortKey:null,sortDirection:1,readOnly:false,advisoryId:null};
const flowNames={sales:"Sales Operations",finance:"Finance Intelligence",catalog:"Catalog Intelligence"};
const pageNames={overview:"Overview",run:"New analysis",findings:"Findings",review:"Review queue",audit:"Audit log"};
const roleLabels={analyst:"Analyst",reviewer:"Reviewer",admin:"Administrator"};
function escapeHTML(x){return String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function jsonText(x){return typeof x==="string"?x:JSON.stringify(x??null,null,2);}
function pretty(x){return String(x??"").replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());}
function short(x){return String(x??"").slice(0,8);}
function idKey(){return globalThis.crypto?.randomUUID?.()??Date.now()+"-"+Math.random().toString(16).slice(2);}
function badge(x){const s=String(x??"unknown").toLowerCase();const cls=["completed","applied","approved","low","rules","info","ok"].includes(s)?"green":["high","critical","rejected","failed","stale"].includes(s)?"red":["medium","warning","proposed","pending","needs_clarification"].includes(s)?"amber":"indigo";return '<span class="badge '+cls+'">'+escapeHTML(pretty(x))+'</span>';}
function empty(target,title,body){target.innerHTML='<div class="empty"><strong>'+escapeHTML(title)+'</strong>'+escapeHTML(body)+'</div>';}
function callout(id,message,kind=""){const el=$(id);if(!message){el.innerHTML="";return;}el.innerHTML='<div class="callout '+(kind==="error"?"error":kind==="warning"?"warning":"")+'">'+escapeHTML(message)+'</div>';}
let toastTimer;
function toast(message,err=false){const el=$("toast");el.textContent=message;el.className="toast active"+(err?" error":"");clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove("active"),4500);}
async function api(path,options={}){
 const headers={...(options.headers??{})};
 if(state.token)headers.Authorization="Bearer "+state.token;
 if(options.body&&!(options.body instanceof FormData)){headers["Content-Type"]="application/json";options.body=JSON.stringify(options.body);}
 const r=await fetch(path,{...options,headers});
 if(!r.ok){let detail;try{const j=await r.json();detail=j.detail??j.message??j;}catch{detail=await r.text();}const e=new Error(typeof detail==="string"?detail:jsonText(detail));e.status=r.status;throw e;}
 return options.raw?r:r.json();
}
function requireLogin(){if(!state.token){openLogin();throw new Error("Sign in to continue.");}}
function openLogin(role){if(role){$("username").value=role;$("password").value=role+"-demo";}callout("login-message","");$("logout-button").disabled=!state.token;$("login-dialog").showModal();}
function setPage(page){if(!pageNames[page])return;document.querySelectorAll(".page").forEach(e=>e.classList.toggle("active",e.id==="page-"+page));document.querySelectorAll(".nav-btn").forEach(b=>{b.classList.toggle("active",b.dataset.page===page);if(b.dataset.page===page)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");});$("crumb").textContent=pageNames[page];window.scrollTo({top:0,behavior:"instant"});if(page==="review"&&state.token)loadReview();if(page==="audit"&&state.token)loadAudit();}
function selectWorkflow(flow){$("workflow").value=flow??"";const examples={sales:"Show CRM pipeline health and order inconsistencies.",finance:"Reconcile invoices and receipts, including overdue balances.",catalog:"Check course metadata, duplicate courses and taxonomy tags."};if(flow)$("request").value=examples[flow]??"";setPage("run");}
function syncAccount(){
 for(const id of ["refresh-audit","audit-filter","audit-download","audit-run"])$(id).disabled=!canAudit();
 const label=state.username?state.username+" · "+(roleLabels[state.role]||state.role):"Sign in";$("account-button").textContent=label;$("overview-role").textContent=state.username?label:"Not signed in";$("review-notice").textContent=state.readOnly?"Public read-only mode: analysis uploads, decisions and sandbox mutations are disabled.":state.role==="reviewer"?"Reviewer session active. Inspect the data, record your reason and explicitly apply only approved changes.":"Sign in as a distinct reviewer to approve or reject a proposed change.";$("review-notice").className="callout "+(state.role==="reviewer"?"":"warning");$("seed-button").disabled=state.readOnly||(!!state.role&&!["analyst","admin"].includes(state.role));$("upload-button").disabled=state.readOnly||(!!state.role&&!["analyst","admin"].includes(state.role));$("run-submit").disabled=state.readOnly||(!!state.role&&!["analyst","admin"].includes(state.role));$("upload-area").dataset.hidden=false;}
async function health(){try{const h=await api("/healthz");const ready=await api("/readyz").catch(()=>({}));state.readOnly=!!ready.public_readonly;
 $("provider-row").dataset.hidden=!ready.provider_status||ready.provider_status==="not_required";
 $("provider-status").textContent=pretty(ready.provider_status);
 syncAccount();$("health-badge").textContent="● Service online";$("mode-badge").textContent="Mode: "+pretty(ready.model_mode??ready.mode??h.mode??"rules");}catch{$("health-badge").textContent="● Service unavailable";$("health-badge").className="badge red";}}
function snapshotDisplay(s){state.snapshot=s;$("snapshot").value=s.id??"";$("overview-snapshot").textContent=s.id?short(s.id):"Not loaded";const rows=Object.entries(s.row_counts??{}).map(([k,v])=>pretty(k)+": "+v).join(" · ");const issues=Array.isArray(s.issues)?s.issues.length:s.issue_count??0;const box=$("data-message");box.innerHTML='<div class="callout"><b>Snapshot loaded</b><p class="code">'+escapeHTML(s.id)+'</p><p>'+escapeHTML(rows)+'</p><p>'+escapeHTML(issues)+" validation issue(s)"+(s.hash?" · SHA-256 "+escapeHTML(short(s.hash)):"")+'</p></div>';if(Array.isArray(s.issues)&&s.issues.length)box.innerHTML+='<details><summary>View validation report</summary><pre class="evidence">'+escapeHTML(jsonText(s.issues))+'</pre></details>';}
async function loadSnapshots(){try{const list=await api("/v1/snapshots");if(list.length){const preferred=state.snapshot&&list.find(s=>s.id===state.snapshot.id);snapshotDisplay(preferred||list[0]);}}catch{}}
async function loadRecent(){try{state.runs=await api("/v1/runs");renderRecent();}catch{state.runs=[];renderRecent();}}
function renderRecent(){const elem=$("recent-runs");if(!state.runs.length){empty(elem,"No runs available","Create a snapshot and run a workflow.");return;}elem.className="";elem.innerHTML=state.runs.slice(0,5).map(r=>'<div class="list-item"><div><b>'+escapeHTML(flowNames[r.workflow]??"Unclassified request")+'</b><p class="code">'+escapeHTML(short(r.id))+' · '+escapeHTML(r.mode??"unknown")+'</p></div><div>'+badge(r.status)+' <button class="btn link small" data-run-id="'+escapeHTML(r.id)+'">Open →</button></div></div>').join("");elem.querySelectorAll("[data-run-id]").forEach(b=>b.onclick=()=>openRun(b.dataset.runId));}
async function login(e){e.preventDefault();const submit=e.submitter;try{submit.disabled=true;callout("login-message","");const result=await api("/v1/auth/login",{method:"POST",body:{username:$("username").value.trim(),password:$("password").value}});clearQueues();state.token=result.access_token;state.role=result.role;state.readOnly=!!result.public_readonly;state.username=result.username??$("username").value;syncAccount();$("login-dialog").close();$("password").value="";toast("Signed in as "+state.username+".");await Promise.all([loadRecent(),loadSnapshots()]);if($("page-review").classList.contains("active"))loadReview();if(state.run)renderFindings();if($("page-audit").classList.contains("active")){
 if(state.role==="analyst"){state.events=[];empty($("audit-events"),"Reviewer access required","Sign in as reviewer or administrator.");setPage("overview");}else loadAudit();
}}catch(e){callout("login-message",e.message,"error");}finally{submit.disabled=false;}}
function logout(){clearQueues();state.token=null;state.role=null;state.username=null;state.run=null;state.runs=[];state.snapshot=null;state.proposals=[];state.events=[];syncAccount();renderRecent();renderResult();$("snapshot").value="";$("overview-snapshot").textContent="Not loaded";$("data-message").innerHTML="";empty($("review-list"),"No proposals loaded","Sign in and refresh the queue.");empty($("audit-events"),"No events loaded","Sign in as reviewer or administrator.");$("login-dialog").close();toast("Signed out.");}
async function loadSeed(){try{requireLogin();$("seed-button").disabled=true;callout("data-message","Building and validating synthetic dataset…");const seed=Number($("seed").value);if(!Number.isInteger(seed)||seed<1||seed>999999)throw new Error("Enter a valid integer seed.");const s=await api("/v1/snapshots",{method:"POST",body:{seed}});snapshotDisplay(s);toast("Synthetic snapshot ready.");}catch(e){callout("data-message",e.message,"error");}finally{$("seed-button").disabled=state.readOnly||(!!state.role&&!["analyst","admin"].includes(state.role));}}
async function upload(){try{requireLogin();const files=[...$("upload-files").files];if(!files.length)throw new Error("Select CSV files first.");const body=new FormData();for(const f of files)body.append("files",f);$("upload-button").disabled=true;callout("data-message","Validating uploaded files…");const s=await api("/v1/snapshots/upload",{method:"POST",body});snapshotDisplay(s);toast("CSV snapshot validated.");}catch(e){callout("data-message",e.message,"error");}finally{$("upload-button").disabled=state.readOnly||(!!state.role&&!["analyst","admin"].includes(state.role));}}
async function startRun(e){e.preventDefault();try{requireLogin();$("run-submit").disabled=true;$("run-submit").textContent="Analyzing…";callout("run-message","Running validated workflow tools. The original snapshot will not change.");const body={snapshot_id:$("snapshot").value.trim(),request:$("request").value.trim(),as_of_date:$("as-of").value,dry_run:true};if($("workflow").value)body.workflow=$("workflow").value;const run=await api("/v1/runs",{method:"POST",body,headers:{"Idempotency-Key":idKey()}});state.run=run;state.findingPage=0;renderResult();loadRecent();callout("run-message",run.status==="needs_clarification"?"Please select a workflow or clarify the request.":"Analysis complete.",run.status==="needs_clarification"?"warning":"");setPage("findings");toast(run.status==="needs_clarification"?"Clarification needed.":"Analysis complete.");}catch(e){callout("run-message",e.message,"error");}finally{$("run-submit").disabled=state.readOnly||(!!state.role&&!["analyst","admin"].includes(state.role));$("run-submit").textContent="Run analysis";}}
async function openRun(id){try{requireLogin();state.run=await api("/v1/runs/"+encodeURIComponent(id));state.findingPage=0;renderResult();setPage("findings");}catch(e){toast(e.message,true);}}
function metricFormat(k,v){if(typeof v==="boolean")return v?"Yes":"No";if(typeof v!=="number")return escapeHTML(jsonText(v));if(k.includes("cents"))return escapeHTML(new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(v/100));if(k.endsWith("_pct")||k.endsWith("_percentage")||k.endsWith("_percent"))return escapeHTML(v.toLocaleString("en-US",{maximumFractionDigits:2})+"%");return escapeHTML(v.toLocaleString("en-US",{maximumFractionDigits:3}));}
function metricKey(k){return pretty(k.replace(/_cents$/,"")+"").replace("Bps","(bps)");}
const metricNotes={
 open_pipeline_cents:"Total value of opportunities still open.",
 weighted_pipeline_cents:"Each open amount multiplied by its recorded probability, summed and rounded to cents.",
 weekly_bookings_cents:"Booked orders since Monday with matching opportunity accounts.",
 confirmed_allocated_cents:"Referenced payments applied up to each invoice balance in the analysis.",
 accepted_receipt_cents:"Receipts through the analysis date after excluding suspected duplicates.",
 outstanding_cents:"Invoice total minus confirmed allocations.",
 aging_cents:"Unpaid balances by days past due on the analysis date.",
 unapplied_cents:"Accepted receipts minus confirmed allocations, including surplus and ambiguous payments.",
 complete_rows:"Courses with a title, description and tags.",
 valid_metadata_rows:"Complete courses that pass category, language, level, duration and tag checks.",
 tag_abstentions:"Courses with no glossary-supported suggestion.",
 duplicate_pairs:"Candidate pairs for human review. Records remain separate.",
 quarantined_findings:"Validation issues on rows excluded from analysis.",
 finding_count:"All reported issues, including quarantines. One record can have several."
};
function renderMetric(k,v){
 const note=Object.hasOwn(metricNotes,k)?'<p class="metric-detail">'+escapeHTML(metricNotes[k])+'</p>':'';
 if(typeof v==="object"&&v!==null&&!Array.isArray(v))return '<div class="metric"><div class="metric-key">'+escapeHTML(metricKey(k))+'</div><dl>'+Object.entries(v).map(([a,b])=>'<div><dt>'+escapeHTML(pretty(a))+'</dt><dd>'+metricFormat(k.endsWith("_cents")?k:a,b)+'</dd></div>').join("")+'</dl>'+note+'</div>';return '<div class="metric"><div class="metric-key">'+escapeHTML(metricKey(k))+'</div><div class="metric-val">'+metricFormat(k,v)+'</div>'+note+'</div>';}
function renderResult(){state.sortKey=null;const r=state.run;$("run-lookup").value=r?.id??"";$("review-run").value=r?.id??"";$("audit-run").value=r?.id??"";$("export-csv").disabled=!r||r.status!=="completed";$("export-json").disabled=!r;if(!r){empty($("result-summary"),"No selected analysis","Run a workflow or load a run ID.");$("result-metrics").innerHTML="";$("findings-card").dataset.hidden=true;$("workflow-detail").dataset.hidden=true;return;}
 $("mode-badge").textContent="Mode: "+pretty(r.mode??"unknown");
 const summary=typeof r.summary==="string"?r.summary:jsonText(r.summary);
 $("result-summary").innerHTML='<article class="card"><div class="section-head"><h2>'+escapeHTML(flowNames[r.workflow]??"Workflow clarification")+'</h2>'+badge(r.status)+'</div><div class="actions" style="margin-bottom:10px">'+badge(r.mode??"unknown")+'<span class="badge">Run '+escapeHTML(short(r.id))+'</span><span class="badge">Snapshot '+escapeHTML(short(r.snapshot_id))+'</span>'+(r.latency_ms!=null?'<span class="badge">'+escapeHTML(Math.round(r.latency_ms))+' ms</span>':'')+'</div><p>'+escapeHTML(summary||"Review the findings and evidence below.")+'</p>'+((r.fallback_reason||r.plan?.fallback_reason)?'<div class="callout warning">'+escapeHTML(r.fallback_reason||r.plan?.fallback_reason)+'</div>':'')+'<div class="actions" style="margin-top:14px"><button class="btn secondary small" id="go-review">Review proposals →</button><button class="btn secondary small" id="recompute-btn">Create snapshot from sandbox</button></div></article>';
 $("go-review").onclick=()=>setPage("review");$("recompute-btn").onclick=()=>branchSnapshot(r.snapshot_id);$("recompute-btn").disabled=state.readOnly||!["analyst","admin"].includes(state.role);renderWorkflowDetail(r);
 $("result-metrics").innerHTML=Object.entries(r.metrics??{}).map(([k,v])=>renderMetric(k,v)).join("");
 const f=r.findings??[];$("findings-card").dataset.hidden=(r.status!=="completed");const vals=(prop)=>[...new Set(f.map(x=>x[prop]).filter(Boolean))].sort();$("rule-filter").innerHTML='<option value="">All rules</option>'+vals("rule").map(v=>'<option>'+escapeHTML(v)+'</option>').join("");$("severity-filter").innerHTML='<option value="">All severities</option>'+vals("severity").map(v=>'<option value="'+escapeHTML(v)+'">'+escapeHTML(pretty(v))+'</option>').join("");$("finding-query").value="";renderFindings();}
function renderWorkflowDetail(r){
 const box=$("workflow-detail");box.dataset.hidden=true;box.innerHTML="";
 if(r.workflow==="finance"&&Array.isArray(r.invoice_status)){
   const invoices=r.invoice_status;
   box.dataset.hidden=false;
   box.innerHTML='<article class="card"><div class="section-head"><h2>Invoice status register</h2><span class="muted">'+invoices.length+' validated invoices</span></div><div class="filters"><input id="invoice-search" placeholder="Search invoice ID" aria-label="Search invoice"><select id="invoice-filter" aria-label="Payment status"><option value="">All statuses</option><option>paid</option><option>partial</option><option>unpaid</option><option>overdue</option></select></div><div class="table-wrap" style="max-height:330px"><table><thead><tr><th>Invoice</th><th>Status</th><th>Outstanding</th><th>Overdue</th></tr></thead><tbody id="invoice-body"></tbody></table></div><details style="margin-top:12px"><summary>Confirmed allocations ('+(r.allocations?.length??0)+')</summary><div class="table-wrap" style="max-height:330px;margin-top:8px"><table><thead><tr><th>Receipt</th><th>Invoice</th><th>Allocated amount</th></tr></thead><tbody>'+ (r.allocations??[]).map(a=>'<tr><td class="code">'+escapeHTML(a.receipt_id)+'</td><td class="code">'+escapeHTML(a.invoice_id)+'</td><td>'+metricFormat("amount_cents",a.amount_cents)+'</td></tr>').join("")+'</tbody></table></div></details></article>';
   const render=()=>{const q=$("invoice-search").value.toLowerCase(),filter=$("invoice-filter").value;const rows=invoices.filter(x=>String(x.invoice_id).toLowerCase().includes(q)&&(!filter||(filter==="overdue"?x.overdue:x.status===filter)));$("invoice-body").innerHTML=rows.map(x=>'<tr><td class="code">'+escapeHTML(x.invoice_id)+'</td><td>'+badge(x.status)+'</td><td>'+metricFormat("balance_cents",x.balance_cents)+'</td><td>'+ (x.overdue?badge("Overdue"):"No")+'</td></tr>').join("")||'<tr><td colspan="4" class="empty">No matching invoices</td></tr>';};
   $("invoice-search").oninput=render;$("invoice-filter").onchange=render;render();
 }else if(r.workflow==="catalog"&&r.tag_suggestions){
   box.dataset.hidden=false;
   const entries=Object.entries(r.tag_suggestions);
   box.innerHTML='<article class="card"><div class="section-head"><h2>Taxonomy tag suggestions</h2><span class="muted">Approved vocabulary only</span></div><div class="filters"><input id="tag-search" placeholder="Search course ID or suggested tag" aria-label="Search tag suggestions"></div><div class="table-wrap" style="max-height:310px"><table><thead><tr><th>Course</th><th>Proposed taxonomy tags</th></tr></thead><tbody id="tag-body"></tbody></table></div></article>';
   const render=()=>{$("tag-body").innerHTML=entries.filter(x=>jsonText(x).toLowerCase().includes($("tag-search").value.toLowerCase())).map(([id,tags])=>'<tr><td class="code">'+escapeHTML(id)+'</td><td>'+ (Array.isArray(tags)&&tags.length?tags.map(t=>'<span class="badge green">'+escapeHTML(t)+'</span>').join(" "):escapeHTML("Abstained — insufficient evidence"))+'</td></tr>').join("")||'<tr><td colspan="2" class="empty">No matching suggestions</td></tr>';};$("tag-search").oninput=render;render();
 }
}
const severityOrder=["info","low","medium","high","critical"];
const sortButtons=document.querySelectorAll("[data-sort]");
for(const button of sortButtons){
 button.onclick=()=>{
  const key=button.dataset.sort;
  state.sortDirection=state.sortKey===key?-state.sortDirection:(key==="severity"?-1:1);
  state.sortKey=key;
  state.findingPage=0;
  renderFindings();
 };
}
function sortFindings(rows){
 const {sortKey:key,sortDirection:direction}=state;
 for(const button of sortButtons){
  const selected=button.dataset.sort===key;
  const header=button.closest("th");
  if(selected)header.setAttribute("aria-sort",direction===1?"ascending":"descending");
  else header.removeAttribute("aria-sort");
  button.querySelector("span").textContent=selected?(direction===1?"↑":"↓"):"↕";
 }
 if(!key)return;
 const collator=new Intl.Collator("en",{numeric:true});
 rows.sort((a,b)=>direction*(key==="severity"?severityOrder.indexOf(a.severity)-severityOrder.indexOf(b.severity):collator.compare(a[key],b[key])));
}
function renderFindings(){const f=state.run?.findings??[];const query=$("finding-query").value.trim().toLowerCase(),sev=$("severity-filter").value,rule=$("rule-filter").value;const filtered=f.filter(x=>(!query||jsonText(x).toLowerCase().includes(query))&&(!sev||x.severity===sev)&&(!rule||x.rule===rule));sortFindings(filtered);const pageSize=25;const pageCount=Math.max(1,Math.ceil(filtered.length/pageSize));state.findingPage=Math.min(state.findingPage,pageCount-1);const rows=filtered.slice(state.findingPage*pageSize,(state.findingPage+1)*pageSize);$("finding-count").textContent=filtered.length+" of "+f.length+" findings";const props=state.run?.proposals??[];
 $("finding-body").innerHTML=rows.length?rows.map(x=>'<tr><td class="code">'+escapeHTML(x.rule)+'</td><td>'+badge(x.severity)+'</td><td><div class="message">'+escapeHTML(x.message)+'</div></td><td><details><summary>Inspect evidence ('+(x.evidence?.length??0)+')</summary><pre class="evidence">'+escapeHTML(jsonText(x.evidence??[]))+'</pre></details></td><td>'+(props.some(p=>p.finding_id===x.id)?'<button class="btn link" data-review="1">Review patch</button>':(state.role==="reviewer"&&!state.readOnly?'<button class="btn link" data-ack="'+escapeHTML(x.id)+'">Acknowledge</button>':'<span class="muted">Advisory</span>'))+'</td></tr>').join(""):'<tr><td colspan="5" class="empty">No findings match the selected filters.</td></tr>';
 $("finding-body").querySelectorAll("[data-review]").forEach(b=>b.onclick=()=>setPage("review"));$("finding-body").querySelectorAll("[data-ack]").forEach(b=>b.onclick=()=>{state.advisoryId=b.dataset.ack;$("ack-reason").value="";callout("ack-message","");$("ack-dialog").showModal();});$("finding-pages").innerHTML='<button class="btn secondary small" id="prev-find" '+(state.findingPage===0?"disabled":"")+'>Previous</button><span class="muted" style="align-self:center;font-size:12px">Page '+(state.findingPage+1)+' of '+pageCount+'</span><button class="btn secondary small" id="next-find" '+(state.findingPage>=pageCount-1?"disabled":"")+'>Next</button>';$("prev-find").onclick=()=>{state.findingPage--;renderFindings();};$("next-find").onclick=()=>{state.findingPage++;renderFindings();};}
async function branchSnapshot(id){try{requireLogin();const s=await api("/v1/snapshots/"+encodeURIComponent(id)+"/branch",{method:"POST"});snapshotDisplay(s);setPage("run");toast("Created new snapshot from working sandbox. Run analysis to recompute.");}catch(e){toast(e.message,true);}}
async function download(url,fname){try{requireLogin();const response=await api(url,{raw:true});const blob=await response.blob();const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=fname;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);toast("Report exported.");}catch(e){toast(e.message,true);}}
let reviewGeneration=0;
let reviewPage=0;
async function fetchPage(path,params,page,size){
 params.set("limit",size);
 params.set("offset",page*size);
 const response=await api(path+"?"+params,{raw:true});
 const rows=await response.json();
 const total=Number(response.headers.get("X-Total-Count")??rows.length);
 const pages=Math.max(1,Math.ceil(total/size));
 if(page>=pages)return fetchPage(path,params,0,size);
 return {rows,page,total,pages};
}
function showPager(id,{page,total,pages},load){
 const container=$(id);
 container.replaceChildren();
 if(pages<=1)return;
 const info=document.createElement("span");
 info.setAttribute("role","status");
 info.textContent="Page "+(page+1)+" of "+pages+" · "+total+" records";
 container.append(info);
 for(const direction of [-1,1]){
  const button=document.createElement("button");
  button.className="btn secondary small";
  button.textContent=direction===1?"Next":"Previous";
  button.disabled=page+direction<0||page+direction>=pages;
  button.onclick=()=>load(page+direction);
  container.append(button);
 }
}
async function loadReview(page=0){
 const generation=++reviewGeneration;
 try{
  requireLogin();
  const params=new URLSearchParams();
  if($("review-run").value.trim())params.set("run_id",$("review-run").value.trim());
  if($("review-status").value)params.set("status",$("review-status").value);
  const result=await fetchPage("/v1/proposals",params,page,10);
  if(generation!==reviewGeneration)return;
  reviewPage=result.page;
  state.proposals=result.rows;
  showPager("review-pages",result,loadReview);
  renderReview();
 }catch(e){
  if(generation!==reviewGeneration)return;
  $("review-pages").replaceChildren();
  empty($("review-list"),"Unable to load proposals",e.message);
 }
}
function renderReview(){const list=$("review-list");if(!state.proposals.length){empty(list,"No proposals found","Try another run ID or status filter.");return;}const canReview=state.role==="reviewer"&&!state.readOnly;list.innerHTML=state.proposals.map(p=>{const status=String(p.status??"proposed").toLowerCase();const f=p.finding??state.run?.findings?.find(f=>f.id===p.finding_id);const hasEvidence=Boolean(f?.evidence?.length||p.evidence?.length);const canDecide=canReview&&hasEvidence;return '<article class="card proposal" data-proposal-id="'+escapeHTML(p.id)+'"><div class="proposal-text"><div class="proposal-head">'+badge(status)+'<span class="badge">Version '+escapeHTML(p.proposal_version??1)+'</span></div><h3>'+escapeHTML(pretty(p.table??p.entity)+" · "+p.row_id)+'</h3><p class="muted">Field: <span class="code">'+escapeHTML(p.field)+'</span> · Expected row version '+escapeHTML(p.expected_row_version??1)+' · Risk: '+escapeHTML(p.risk??'not specified')+'</p>'+(f?'<p>'+escapeHTML(f.message)+'</p>':'')+(!hasEvidence?'<button class="btn secondary small" data-source="'+escapeHTML(p.id)+'">Load source evidence</button>':'')+'<div class="diff"><div><span>Original</span>'+escapeHTML(jsonText(p.before))+'</div><span aria-hidden="true">→</span><div><span>Proposed</span>'+escapeHTML(jsonText(p.after))+'</div></div><details><summary>Evidence &amp; identifiers</summary><pre class="evidence">'+escapeHTML(jsonText({proposal_id:p.id,run_id:p.run_id,finding_id:p.finding_id,evidence:p.evidence??f?.evidence??null}))+'</pre></details></div><div class="proposal-actions">'+(status==="proposed"?'<label for="reason-'+escapeHTML(p.id)+'" style="font-weight:600">Decision reason</label><textarea class="reason" maxlength="500" id="reason-'+escapeHTML(p.id)+'" placeholder="Explain your decision" '+(!canDecide?"disabled":"")+'></textarea><div class="actions"><button class="btn small" data-action="approve" '+(!canDecide?"disabled":"")+'>Approve</button><button class="btn small danger" data-action="reject" '+(!canDecide?"disabled":"")+'>Reject</button></div>':status==="approved"?'<p class="muted">Recorded approval. Apply the exact patch to the sandbox only.</p><button class="btn" data-action="apply" '+(!canDecide?"disabled":"")+'>Apply approved change</button>':'<p class="muted">No further action is available for this proposal.</p>')+'</div></article>';}).join("");
 list.querySelectorAll("button[data-source]").forEach(btn=>btn.onclick=async()=>{try{const p=state.proposals.find(x=>x.id===btn.dataset.source);const r=await api("/v1/runs/"+encodeURIComponent(p.run_id));for(const item of state.proposals.filter(x=>x.run_id===p.run_id))item.finding=r.findings.find(f=>f.id===item.finding_id);renderReview();}catch(e){toast(e.message,true);}});
 list.querySelectorAll("button[data-action]").forEach(btn=>btn.onclick=()=>proposalAction(btn.closest("[data-proposal-id]").dataset.proposalId,btn.dataset.action,btn));
}
async function proposalAction(id,action,btn){const p=state.proposals.find(x=>x.id===id);try{requireLogin();if(state.role!=="reviewer")throw new Error("Sign in as a reviewer.");btn.disabled=true;const body={proposal_version:p.proposal_version??1};if(action==="apply"){await api("/v1/proposals/"+encodeURIComponent(id)+"/apply",{method:"POST",body,headers:{"Idempotency-Key":idKey()}});}else{body.decision=action;body.reason=$("reason-"+id).value.trim();if(!body.reason)throw new Error("Enter a decision reason.");await api("/v1/proposals/"+encodeURIComponent(id)+"/decision",{method:"POST",body});}toast(action==="apply"?"Applied to sandbox. Original snapshot unchanged.":"Decision recorded.");await loadReview(reviewPage);}catch(e){toast(e.message,true);btn.disabled=false;}}
let auditGeneration=0;
function canAudit(){return !!state.token&&["reviewer","admin"].includes(state.role);}
function clearQueues(){
 auditGeneration++;
 reviewGeneration++;
 state.proposals=[];
 $("review-pages").replaceChildren();
 $("audit-pages").replaceChildren();
 $("review-list").replaceChildren();
 state.events=[];
 $("ops-panel").hidden=true;
 $("ops-summary").replaceChildren();
 empty($("audit-events"),"Reviewer access required","Sign in as reviewer or administrator.");
}
function opsCard(label,value,description){
 return '<div class="metric"><div class="metric-key">'+escapeHTML(label)+'</div><div class="metric-val">'+escapeHTML(value)+'</div><p class="metric-detail">'+escapeHTML(description)+'</p></div>';
}
function renderOperations(m){
 const rate=m.acceptance_rate===null?"—":m.acceptance_rate.toLocaleString("en-US",{style:"percent",maximumFractionDigits:1});
 const cards=[
  opsCard("Completed runs",m.completed,m.findings+" findings · "+m.clarifications+" clarifications"),
  opsCard("Fallbacks",m.fallbacks,"Runs that switched to rules"),
  opsCard("Approval rate",rate,m.approved+" approved · "+m.rejected+" rejected · "+m.applied+" applied"),
  opsCard("Blocked requests",m.blocked_requests,"Since this server started")
 ];
 const rows=m.groups.map(g=>'<tr><td>'+escapeHTML(flowNames[g.workflow]??g.workflow)+'</td><td>'+badge(g.mode)+'</td><td>'+escapeHTML(g.runs)+'</td><td>'+escapeHTML(g.findings)+'</td><td>'+metricFormat("ms",g.p50_ms)+'</td><td>'+metricFormat("ms",g.p95_ms)+'</td></tr>').join("");
 $("ops-summary").innerHTML='<div class="metrics-grid">'+cards.join("")+'</div>'+
  (rows?'<h3>Completed runs by workflow</h3><div class="table-wrap" role="region" tabindex="0" aria-label="Workflow performance"><table aria-label="Completed runs and latency in milliseconds"><thead><tr><th>Workflow</th><th>Mode</th><th>Runs</th><th>Findings</th><th>Median (ms)</th><th>P95 (ms)</th></tr></thead><tbody>'+rows+'</tbody></table></div><p class="sub">P95 is the time within which 95% of runs finished. Small samples can make this the slowest run.</p>':'<p class="sub">Complete an analysis to compare workflow times.</p>')+
  '<p class="sub">Approval rate counts approvals among decided proposals. A dash means there are no decisions yet. Applying an approval is a separate step.</p>';
}
async function loadOperations(generation){
 $("ops-panel").hidden=false;
 $("ops-summary").textContent="Loading workspace activity…";
 try{
  const metrics=await api("/v1/metrics");
  if(generation===auditGeneration&&canAudit())renderOperations(metrics);
 }catch(e){
  if(generation===auditGeneration&&canAudit())empty($("ops-summary"),"Unable to load workspace activity",e.message);
 }
}
function auditTime(value){
 const date=new Date(value);
 if(!Number.isFinite(date.getTime()))return escapeHTML(value);
 const iso=date.toISOString();
 return '<time datetime="'+iso+'" title="'+escapeHTML(value)+'">'+iso.slice(0,10)+'<br>'+iso.slice(11,19)+' UTC</time>';
}
async function loadAudit(page=0){
 if(!canAudit())return;
 const generation=++auditGeneration;
 loadOperations(generation);
 try{const params=new URLSearchParams();if($("audit-run").value.trim())params.set("run_id",$("audit-run").value.trim());const result=await fetchPage("/v1/audit",params,page,25);
 if(generation!==auditGeneration||!canAudit())return;
 showPager("audit-pages",result,loadAudit);
 const list=result.rows;
 state.events=list;const el=$("audit-events");el.className="";el.innerHTML=list.length?list.map(e=>'<div class="event"><span class="event-icon" aria-hidden="true"></span>'+auditTime(e.ts??e.timestamp??e.created_at??"")+'<div><b>'+escapeHTML(pretty(e.action??e.event_type))+'</b><p>'+escapeHTML(e.actor??e.actor_id??"")+' · <span class="code">'+escapeHTML(e.object_id??e.id??"")+'</span></p><details><summary>Event metadata</summary><pre class="evidence">'+escapeHTML(jsonText(e.metadata??{}))+'</pre></details></div></div>').join(""):'<div class="empty">No audit events match the filter.</div>';}catch(e){if(generation!==auditGeneration)return;$("audit-pages").replaceChildren();state.events=[];empty($("audit-events"),"Unable to load activity",e.message);}}
function exportAudit(){if(!["reviewer","admin"].includes(state.role)){toast("Reviewer or administrator sign-in required.",true);return;}const blob=new Blob([JSON.stringify({disclaimer:"Independent synthetic sandbox; no real company records",events:state.events},null,2)],{type:"application/json"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="sesameflow-audit.json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);}
document.querySelectorAll("[data-page]").forEach(b=>b.onclick=()=>setPage(b.dataset.page));document.querySelectorAll("[data-workflow]").forEach(b=>b.onclick=()=>selectWorkflow(b.dataset.workflow));document.querySelectorAll("[data-example]").forEach(b=>b.onclick=()=>{$("request").value=b.dataset.example;$("workflow").value=b.dataset.exampleFlow;});document.querySelectorAll("[data-role]").forEach(b=>b.onclick=()=>{$("username").value=b.dataset.role;$("password").value=b.dataset.role+"-demo";});
$("ack-close").onclick=()=>$("ack-dialog").close();
$("ack-form").onsubmit=async e=>{e.preventDefault();try{await api("/v1/findings/"+encodeURIComponent(state.advisoryId)+"/acknowledge",{method:"POST",body:{reason:$("ack-reason").value.trim()}});$("ack-dialog").close();toast("Advisory finding acknowledged. No data changed.");}catch(err){callout("ack-message",err.message,"error");}};
$("start-button").onclick=()=>setPage("run");$("account-button").onclick=()=>openLogin();$("review-switch").onclick=()=>openLogin("reviewer");$("close-login").onclick=()=>$("login-dialog").close();$("login-form").onsubmit=login;$("logout-button").onclick=logout;$("seed-button").onclick=loadSeed;$("upload-button").onclick=upload;$("analysis-form").onsubmit=startRun;$("load-run").onclick=()=>openRun($("run-lookup").value.trim());$("refresh-review").onclick=()=>loadReview();$("review-status").onchange=()=>loadReview();$("refresh-audit").onclick=()=>loadAudit();$("audit-filter").onclick=()=>loadAudit();$("audit-download").onclick=exportAudit;
for(const type of ["csv","json"]){$("export-"+type).onclick=()=>{if(state.run)download("/v1/runs/"+encodeURIComponent(state.run.id)+"/export?format="+type,"sesameflow-"+short(state.run.id)+"."+type);};}
for(const id of ["finding-query","rule-filter","severity-filter"]){$(id).addEventListener(id==="finding-query"?"input":"change",()=>{state.findingPage=0;renderFindings();});}
renderResult();syncAccount();health();
