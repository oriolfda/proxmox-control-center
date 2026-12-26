
function renderProjectsTemplate(){
  const title=document.getElementById("title");
  const subtitle=document.getElementById("subtitle");
  const summary=document.getElementById("summary");
  const content=document.getElementById("content");
  title.textContent=window.PCCI18n.t("Projectes");
  subtitle.textContent=window.PCCI18n.t("Validació i promoció de projectes · vista preliminar");
  summary.innerHTML='<span style="opacity:.7" data-i18n="Plantilla · sense operacions habilitades">Plantilla · sense operacions habilitades</span>';
  content.innerHTML=`
    <section style="display:grid;gap:18px;max-width:1180px;margin:0 auto">
      <div style="padding:24px;border:1px solid var(--border,#374151);border-radius:16px;background:var(--card-bg,rgba(127,127,127,.05))">
        <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:14px">
          <div><div style="font-size:12px;letter-spacing:.09em;text-transform:uppercase;opacity:.65" data-i18n="URIester · Project delivery">URIester · Project delivery</div>
            <h2 style="margin:8px 0" data-i18n="Centre de projectes">Centre de projectes</h2>
            <p style="margin:0;opacity:.7" data-i18n="Un únic espai per descobrir projectes, revisar QA i controlar-ne la promoció.">Un únic espai per descobrir projectes, revisar QA i controlar-ne la promoció.</p></div>
          <span style="border:1px solid currentColor;border-radius:999px;padding:7px 12px;font-size:12px;opacity:.65" data-i18n="Mode demostració">Mode demostració</span>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px">
        <div style="padding:18px;border:1px solid var(--border,#374151);border-radius:12px"><div style="opacity:.65;font-size:13px" data-i18n="Projectes registrats">Projectes registrats</div><div style="font-size:27px;font-weight:700;margin-top:7px">—</div><small style="opacity:.6" data-i18n="Pendent de connectar l'inventari">Pendent de connectar l'inventari</small></div>
        <div style="padding:18px;border:1px solid var(--border,#374151);border-radius:12px"><div style="opacity:.65;font-size:13px" data-i18n="Pendents de validar">Pendents de validar</div><div style="font-size:27px;font-weight:700;margin-top:7px">—</div><small style="opacity:.6" data-i18n="Entorn T01">Entorn T01</small></div>
        <div style="padding:18px;border:1px solid var(--border,#374151);border-radius:12px"><div style="opacity:.65;font-size:13px" data-i18n="Pendents de promoció">Pendents de promoció</div><div style="font-size:27px;font-weight:700;margin-top:7px">—</div><small style="opacity:.6" data-i18n="Destinació P01">Destinació P01</small></div>
      </div>
      <div style="border:1px solid var(--border,#374151);border-radius:14px;overflow:hidden">
        <div style="padding:18px 20px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;border-bottom:1px solid var(--border,#374151)">
          <div><h3 style="margin:0 0 5px" data-i18n="Catàleg de projectes">Catàleg de projectes</h3><span style="font-size:13px;opacity:.65" data-i18n="Els projectes apareixeran aquí quan s'activi el descobriment.">Els projectes apareixeran aquí quan s'activi el descobriment.</span></div>
          <button type="button" disabled title="${esc(window.PCCI18n.t("Disponible en una fase posterior"))}" data-i18n-title="Disponible en una fase posterior" style="padding:9px 14px;border-radius:8px;opacity:.45;cursor:not-allowed" data-i18n="+ Afegir / descobrir">+ Afegir / descobrir</button>
        </div>
        <div style="padding:38px 20px;text-align:center">
          <div style="font-size:32px;opacity:.6">◇</div>
          <h3 style="margin:12px 0 6px" data-i18n="Encara no hi ha projectes carregats">Encara no hi ha projectes carregats</h3>
          <p style="opacity:.65;margin:0" data-i18n="Aquesta vista no consulta repositoris ni executa cap acció.">Aquesta vista no consulta repositoris ni executa cap acció.</p>
        </div>
      </div>
      <div style="border:1px solid var(--border,#374151);border-radius:14px;padding:20px">
        <h3 style="margin:0 0 14px" data-i18n="Flux de lliurament previst">Flux de lliurament previst</h3>
        <div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px">
          <span style="padding:10px 14px;border:1px solid var(--border,#374151);border-radius:9px">GitHub / qa</span><span aria-hidden="true">→</span>
          <span style="padding:10px 14px;border:1px solid var(--border,#374151);border-radius:9px">Forgejo / qa</span><span aria-hidden="true">→</span>
          <span style="padding:10px 14px;border:1px solid var(--border,#374151);border-radius:9px" data-i18n="T01 · Validació">T01 · Validació</span><span aria-hidden="true">→</span>
          <span style="padding:10px 14px;border:1px solid var(--border,#374151);border-radius:9px" data-i18n="O01 · Aprovació">O01 · Aprovació</span><span aria-hidden="true">→</span>
          <span style="padding:10px 14px;border:1px solid var(--border,#374151);border-radius:9px" data-i18n="P01 · Producció">P01 · Producció</span>
        </div>
        <p style="font-size:13px;opacity:.65;margin:14px 0 0" data-i18n="Les polítiques de desplegament i promoció (manual / automàtica) es configuraran per projecte.">Les polítiques de desplegament i promoció (manual / automàtica) es configuraran per projecte.</p>
      </div>
    </section>`;
}

let currentPage="overview";
let refreshTimer=null;
let selectedApp=null;
let appDetailMode="normal";
window.appUpdateAssessments=window.appUpdateAssessments||{};
let selectedResource=null;
let appSearch="";
const APP_HOST_FILTER_STORAGE_KEY="pcc.apps.hostFilters";
let appHostFilters=new Set();

function loadAppHostFilters(){
  try{
    const raw=JSON.parse(localStorage.getItem(APP_HOST_FILTER_STORAGE_KEY)||"[]");
    appHostFilters=new Set((Array.isArray(raw)?raw:[]).map(Number).filter(Number.isFinite));
  }catch(_error){
    appHostFilters=new Set();
  }
}

function persistAppHostFilters(){
  try{
    localStorage.setItem(APP_HOST_FILTER_STORAGE_KEY,JSON.stringify([...appHostFilters]));
  }catch(_error){}
}

function normalizedAppHostFilters(data){
  const known=new Set(Object.values(data?.hosts||{}).map(h=>Number(h.ct)));
  const valid=new Set([...appHostFilters].filter(ct=>known.has(Number(ct))));
  if(valid.size!==appHostFilters.size){
    appHostFilters=valid;
    persistAppHostFilters();
  }
  return valid;
}

function toggleAppHostFilter(ct){
  ct=Number(ct);
  const data=window.currentAppsData;
  const known=Object.values(data?.hosts||{}).map(h=>Number(h.ct)).filter(Number.isFinite);
  if(!known.includes(ct))return;
  // Empty is the compact persisted representation of “all hosts visible”.
  // On the first click, materialize all hosts and switch only the clicked light off.
  if(appHostFilters.size===0) appHostFilters=new Set(known);
  if(appHostFilters.has(ct)){
    // Keep at least one host visible; “Tots” is the explicit reset to all.
    if(appHostFilters.size>1) appHostFilters.delete(ct);
  }else{
    appHostFilters.add(ct);
  }
  // Canonicalize a fully-enabled set back to the compact “all” representation.
  if(known.length && known.every(hostCt=>appHostFilters.has(hostCt))) appHostFilters.clear();
  persistAppHostFilters();
  renderAppHostFilters();
  renderAppsTable();
}

function clearAppHostFilters(){
  appHostFilters.clear();
  persistAppHostFilters();
  renderAppHostFilters();
  renderAppsTable();
}

function renderAppHostFilters(){
  const data=window.currentAppsData;
  const target=document.getElementById("hostHealth");
  if(!data||!target)return;
  const filters=normalizedAppHostFilters(data);
  const hosts=Object.values(data.hosts||{}).sort((a,b)=>a.ct-b.ct);
  if(!hosts.length){
    target.innerHTML='<div class="host-pill offline" data-i18n="Managed App Host pendent">Managed App Host pendent</div>';
    return;
  }
  target.innerHTML=`
    <button class="host-pill host-filter ${filters.size===0?"active":""}"
            type="button" onclick="clearAppHostFilters()" aria-pressed="${filters.size===0}">
      ${esc(window.PCCI18n.t("Tots"))}
    </button>
    ${hosts.map(h=>{
      const ct=Number(h.ct);
      const active=filters.size===0||filters.has(ct);
      const count=(data.apps||[]).filter(a=>Number(a.ct)===ct).length;
      return `<button class="host-pill host-filter ${active?"active":""} ${h.online?"":"offline"}"
                      type="button" onclick="toggleAppHostFilter(${ct})" aria-pressed="${active}"
                      title="${esc(window.PCCI18n.t(active?"Oculta les apps de CT{ct}":"Mostra les apps de CT{ct}",{ct}))}">
                <span class="host-filter-light" aria-hidden="true"></span>
                <span class="host-filter-label">CT${ct} ${esc(h.name)}</span>
                <span class="host-filter-count">${count}</span>
              </button>`;
    }).join("")}`;
}

function updateInstalledAppsSummary(apps,data){
  const healthSummary=apps.reduce((acc,app)=>{
    const status=getAppHealth(app).status;
    acc[status]=(acc[status]||0)+1;
    return acc;
  },{});
  const offline=Object.values(data?.hosts||{}).filter(h=>!h.online).length;
  const filters=normalizedAppHostFilters(data);
  const badges=[
    window.PCCI18n.t(filters.size?"{count} filtered apps":"{count} apps",{count:apps.length}),
    healthSummary.healthy?`${healthSummary.healthy} ${window.PCCI18n.t("healthy")}`:null,
    healthSummary.running?`${healthSummary.running} ${window.PCCI18n.t("running")}`:null,
    healthSummary.degraded?`${healthSummary.degraded} ${window.PCCI18n.t("degraded")}`:null,
    healthSummary.unhealthy?`${healthSummary.unhealthy} ${window.PCCI18n.t("unhealthy")}`:null,
    healthSummary.starting?`${healthSummary.starting} ${window.PCCI18n.t("starting")}`:null,
    healthSummary.problem?`${healthSummary.problem} ${window.PCCI18n.t("problem")}`:null,
    healthSummary.stopped?`${healthSummary.stopped} ${window.PCCI18n.t("stopped")}`:null,
    offline?window.PCCI18n.t("{count} hosts offline",{count:offline}):window.PCCI18n.t("Tots els hosts online")
  ].filter(Boolean);
  const summary=document.getElementById("summary");
  if(summary)summary.innerHTML=badges.map(x=>`<div class="badge">${esc(x)}</div>`).join("");
}
let setupStatusCache=null;
let onboardingActive=false;
let onboardingValidationNonce=0;
let onboardingValidatedNonce=null;
let onboardingValidationResult=null;
let onboardingMode="automatic";
let onboardingJourneyCache=null;
let systemSetupFocus=null;
let featureStateCache=null;
let attentionAlertsCache={count:0,alerts:[]};
let overviewCache=null;
let overviewCustomize=false;
let overviewDrag=null;
let overviewDraft=null;
let overviewDraftDirty=false;
let overviewResize=null;
let overviewSettingsTab="system";
// Keep last manual checks across reloads within this browser tab only.
// Cached results are historical, never live health or protocol verification.
const ORCHESTRATOR_CHECK_STORAGE_KEY="pcc-orchestrator-checks-v1";
const ORCHESTRATOR_CHECK_MAX_AGE_MS=15*60*1000;
function restoreOrchestratorChecks(){
  try{
    const data=JSON.parse(sessionStorage.getItem(ORCHESTRATOR_CHECK_STORAGE_KEY)||"{}");
    if(!data||typeof data!=="object")return {};
    const valid=check=>check&&typeof check==="object"&&
      (check.status==="reachable"||check.status==="unavailable")&&
      typeof check.endpoint==="string"&&
      Number.isSafeInteger(check.checkedAt)&&
      check.checkedAt<=Date.now()&&Date.now()-check.checkedAt<ORCHESTRATOR_CHECK_MAX_AGE_MS&&
      (check.projectCount===null||(Number.isSafeInteger(check.projectCount)&&check.projectCount>=0));
    const projects=valid(data.projects)?data.projects:null;
    const native={};
    if(data.native&&typeof data.native==="object"){
      for(const [id,check] of Object.entries(data.native)){
        if(/^[a-z][a-z0-9-]{0,62}$/.test(id)&&valid(check))native[id]=check;
      }
    }
    return {projects,native};
  }catch(_error){return {};}
}
const restoredOrchestratorChecks=restoreOrchestratorChecks();
let projectsOrchestratorCheck=restoredOrchestratorChecks.projects||null;
const nativeOrchestratorChecks=new Map(Object.entries(restoredOrchestratorChecks.native||{}));
function rememberOrchestratorChecks(){
  try{
    sessionStorage.setItem(ORCHESTRATOR_CHECK_STORAGE_KEY,JSON.stringify({
      projects:projectsOrchestratorCheck,
      native:Object.fromEntries(nativeOrchestratorChecks)
    }));
  }catch(_error){/* Storage may be disabled; checks still work in memory. */}
}
let managedHostWorkspaceOpen=false;
let managedHostSetup={
  loading:false,
  candidates:null,
  selected:null,
  selectedIds:[],
  batchCompleted:[],
  batchActive:false,
  preflight:null,
  plan:null,
  session:null,
  bootstrap:null,
  bootstrapVerification:null,
  bootstrapCopied:false,
  assistedVerification:null,
  assistedCopied:false,
  copyFeedback:null,
  bootstrapCollapsed:false,
  batchBootstrap:null,
  batchBootstrapResults:null,
  batchPlans:null,
  batchRun:null,
  restartVerification:null,
  restartRequested:false,
  restartPollTimer:null,
  restartPollToken:0,
  sessionPollTimer:null,
  sessionPollToken:0,
  error:null
};

function esc(value){
  const div=document.createElement("div");
  div.textContent=value ?? "";
  return div.innerHTML;
}

function bytes(v){
  if(!v)return "0 GB";
  return (v/1024/1024/1024).toFixed(1)+" GB";
}

function resourceDiskUsage(resource){
  const used=Math.max(0,Number(resource?.disk)||0);
  const total=Math.max(0,Number(resource?.maxdisk)||0);
  if(!total)return null;
  const pct=Math.max(0,Math.min((used/total)*100,100));
  const free=Math.max(0,total-used);
  const gib=1024*1024*1024;
  // Capacity-aware thresholds: absolute free space matters more than a raw
  // percentage, while very full filesystems still become urgent when their
  // remaining headroom is genuinely small.
  const critical=free<=5*gib || (pct>=95 && free<=20*gib);
  const warning=!critical && (free<=10*gib || (pct>=90 && free<=50*gib));
  const level=critical?"critical":warning?"warning":"ok";
  return {used,total,free,pct,level};
}

function resourceDiskHtml(resource,{compact=false}={}){
  // Proxmox reports configured virtual disk capacity for QEMU guests, but not
  // filesystem usage inside the guest unless a separate guest-aware source is
  // available. Do not present a missing measurement as 0% usage.
  if(resource?.type==="qemu"){
    const assigned=Math.max(0,Number(resource?.maxdisk)||0);
    if(!assigned)return '<span class="resource-muted">—</span>';
    return `<span class="resource-muted" title="${esc(window.PCCI18n.t("Ús intern del guest no disponible"))}">${esc(window.PCCI18n.t("{size} assignats").replace("{size}",bytes(assigned)))}</span>`;
  }
  const disk=resourceDiskUsage(resource);
  if(!disk)return '<span class="resource-muted">—</span>';
  return `
    <div class="resource-disk ${disk.level} ${compact?"compact":""}" title="${bytes(disk.used)} usats · ${bytes(disk.free)} lliures · ${bytes(disk.total)} totals">
      <div class="resource-disk-label">
        <span>${bytes(disk.used)} / ${bytes(disk.total)}</span>
        <strong>${disk.pct.toFixed(0)}%</strong>
      </div>
      <div class="resource-disk-track"><span style="width:${disk.pct.toFixed(1)}%"></span></div>
    </div>`;
}

function dataSize(v){
  v=Number(v||0);
  if(!v)return "0 B";

  const units=["B","KB","MB","GB","TB"];
  let i=0;

  while(v>=1024 && i<units.length-1){
    v/=1024;
    i++;
  }

  const decimals=i>=3 ? 1 : 0;
  return `${v.toFixed(decimals)} ${units[i]}`;
}

function memShort(v){
  if(!v)return "—";
  if(v>=1024*1024*1024)return (v/1024/1024/1024).toFixed(1)+" GB";
  return Math.round(v/1024/1024)+" MB";
}

function imageVersion(image){
  if(!image)return "—";
  const part=image.split("/").pop();
  if(!part.includes(":"))return "local";
  return part.substring(part.lastIndexOf(":")+1);
}

function appVersion(app){
  if(!app?.components?.length)return "—";
  const versions=[...new Set(
    app.components
      .map(c=>imageVersion(c.image))
      .filter(v=>v && v!=="local" && v!=="latest" && v!=="—")
  )];
  if(versions.length===1)return versions[0];
  if(versions.length>1)return versions.slice(0,2).join(", ");
  return imageVersion(app.components[0]?.image);
}

function pccDisplayMessage(value){
  const message=String(value??"");
  const t=window.PCCI18n?.t;
  if(!t)return message;
  const patterns=[
    [/^Cal reiniciar (.+)$/,"Cal reiniciar {name}","name"],
    [/^Missing widget (id|provider|title)$/,"Missing widget {field}","field"],
    [/^Invalid widget source: (html|css|js)$/,"Invalid widget source: {field}","field"],
    [/^Interval de refresc: enter entre (\d+) i 3600 segons$/,"Interval de refresc: enter entre {minimum} i 3600 segons","minimum"],
    [/^Error HTTP (\d+)$/,"Error HTTP {status}","status"]
  ];
  for(const [pattern,key,param] of patterns){const match=message.match(pattern);if(match)return t(key,{[param]:match[1]});}
  return t(message);
}

function updateActivePageTitle(){
  const heading=document.getElementById("title");
  if(!heading)return;
  const key=featureLabel(currentPage==="settings"?"Configuració":currentPage);
  heading.removeAttribute("data-i18n-initial");
  heading.dataset.i18n=key;
  heading.textContent=window.PCCI18n.t(key);
}

function setHead(title,subtitle,badges=[]){
  if(title!=="Apps"){
    document.getElementById("globalAppSearchHead")?.remove();
  }

  if(title!=="Proxy / Dominis"){
    document.getElementById("proxyHeadControls")?.remove();
  }

  updateActivePageTitle();
  document.getElementById("subtitle").textContent=subtitle;
  document.getElementById("summary").innerHTML=
    badges.map(x=>`<div class="badge">${esc(x)}</div>`).join("");
}

function resourceUptime(seconds){
  seconds=Number(seconds||0);

  const days=Math.floor(seconds/86400);
  const hours=Math.floor((seconds%86400)/3600);
  const mins=Math.floor((seconds%3600)/60);

  if(days)return `${days}d ${hours}h`;
  if(hours)return `${hours}h ${mins}m`;
  return `${mins}m`;
}

function selectResource(id){
  selectedResource=id;

  document.querySelectorAll(".containers-table tbody tr").forEach(row=>{
    row.classList.toggle("selected",row.dataset.resource===id);
  });

  const item=(window.currentResources||[]).find(x=>x.id===id);
  renderResourceDetail(item);
}


function appPolicyLabel(mode){
  if(mode==="readonly") return "Restringit";
  if(mode==="limited") return "Gestió segura";
  if(mode==="managed") return "Gestió completa";
  return "No gestionat";
}

async function setContainerAppPolicy(resourceId,mode){
  const response=await fetch(`/api/managed-app-hosts/policies/${encodeURIComponent(resourceId)}`,{
    method:"PUT", headers:{"Content-Type":"application/json"}, body:JSON.stringify({mode})
  });
  const data=await response.json().catch(()=>({}));
  if(!response.ok || data.ok===false) throw new Error(data.error||"No s'ha pogut canviar la política.");
  await loadContainers();
  if(typeof loadApps==="function") await loadApps();
}

async function setDefaultInstallHost(resourceId,enabled){
  const response=await fetch(enabled
    ? `/api/managed-app-hosts/default-install-host/${encodeURIComponent(resourceId)}`
    : "/api/managed-app-hosts/default-install-host", {method:enabled?"PUT":"DELETE"});
  const data=await response.json().catch(()=>({}));
  if(!response.ok || data.ok===false) throw new Error(data.error||"No s'ha pogut canviar el destí predeterminat.");
  await loadContainers();
}


function appPolicyDescription(mode){
  if(mode==="readonly") return window.PCCI18n.t("Només inventari i monitorització.");
  if(mode==="limited") return window.PCCI18n.t("Operació quotidiana i actualitzacions; sense instal·lar ni desinstal·lar.");
  if(mode==="managed") return window.PCCI18n.t("Instal·lacions, actualitzacions i desinstal·lacions.");
  return "";
}

function managementIpSuffix(ip){
  return ip ? ` · <bdi style="overflow-wrap:anywhere">${esc(ip)}</bdi>` : "";
}

function closeContainerAppPolicyDialog(){
  document.getElementById("containerAppPolicyDialog")?.remove();
}

function openContainerAppPolicyDialog(resourceId){
  const x=(window.currentResources||[]).find(item=>item.id===resourceId);
  const appManagement=x?.app_management||{};
  if(!x || !appManagement.managed_host) return;
  closeContainerAppPolicyDialog();
  const dialog=document.createElement("div");
  dialog.id="containerAppPolicyDialog";
  dialog.className="container-policy-dialog-backdrop";
  dialog.onclick=event=>{ if(event.target===dialog) closeContainerAppPolicyDialog(); };
  const policy=appManagement.policy;
  dialog.innerHTML=`
    <div class="container-policy-dialog" role="dialog" aria-modal="true" aria-labelledby="containerPolicyTitle">
      <div class="container-policy-dialog-head">
        <div><div class="detail-label" data-i18n="GESTIÓ D'APLICACIONS">GESTIÓ D'APLICACIONS</div><h3 id="containerPolicyTitle">${esc(x.name||x.id)}</h3><div class="resource-muted" data-i18n="Defineix què pot fer PCC amb les aplicacions d'aquest CT.">Defineix què pot fer PCC amb les aplicacions d'aquest CT.</div></div>
        <button type="button" class="icon-btn" aria-label="${esc(window.PCCI18n.t("Tancar"))}" onclick="closeContainerAppPolicyDialog()">×</button>
      </div>
      <div class="app-policy-options">
        ${[
          ["readonly","Restringit","Només inventari i monitorització."],
          ["limited","Gestió segura","Operació quotidiana i actualitzacions; sense instal·lar ni desinstal·lar."],
          ["managed","Gestió completa","Instal·lacions, actualitzacions i desinstal·lacions."]
        ].map(([mode,title,description])=>`
          <button type="button" class="app-policy-option ${policy===mode?"selected":""}" data-policy="${mode}">
            <span class="app-policy-radio">${policy===mode?"●":"○"}</span>
            <span><strong>${esc(window.PCCI18n.t(title))}</strong><small>${esc(window.PCCI18n.t(description))}</small></span>
          </button>`).join("")}
      </div>
      <div class="container-policy-error" data-policy-error hidden></div>
      <div class="container-policy-placement">
        <div class="detail-label" data-i18n="DESTÍ D'INSTAL·LACIONS">DESTÍ D'INSTAL·LACIONS</div>
        <label class="default-install-toggle ${policy!=="managed"||!appManagement.install_placement_allowed?"disabled":""}">
          <input type="checkbox" ${appManagement.default_install_host?"checked":""}
                 ${policy!=="managed"||!appManagement.install_placement_allowed?"disabled":""}>
          <span data-i18n="Host predeterminat per instal·lar aplicacions">Host predeterminat per instal·lar aplicacions</span>
        </label>
        ${policy==="managed"&&!appManagement.install_placement_allowed?'<div class="resource-muted app-policy-note" data-i18n="Aquest host encara no està preparat com a destí de noves instal·lacions.">Aquest host encara no està preparat com a destí de noves instal·lacions.</div>':""}
      </div>
    </div>`;
  document.body.appendChild(dialog);
  const showPolicyError=error=>{
    const target=dialog.querySelector("[data-policy-error]");
    if(!target)return;
    target.hidden=false;
    target.textContent=pccDisplayMessage(error?.message||"No s'ha pogut aplicar el canvi.");
  };
  dialog.querySelectorAll("[data-policy]").forEach(button=>button.onclick=async()=>{
    try{ await setContainerAppPolicy(appManagement.host_id,button.dataset.policy); closeContainerAppPolicyDialog(); openContainerAppPolicyDialog(resourceId); }
    catch(error){ showPolicyError(error); }
  });
  const toggle=dialog.querySelector('.default-install-toggle input');
  if(toggle) toggle.onchange=async()=>{
    try{ await setDefaultInstallHost(appManagement.host_id,toggle.checked); closeContainerAppPolicyDialog(); openContainerAppPolicyDialog(resourceId); }
    catch(error){ showPolicyError(error); }
  };
}

let containerRuntimeHealthToken=0;

async function loadContainerRuntimeHealth(resource){
  const target=document.querySelector("[data-pcc-runtime-health]");
  if(!target||!resource?.app_management?.managed_host)return;
  const token=++containerRuntimeHealthToken;
  target.innerHTML='<span class="resource-muted" data-i18n="Comprovant components PCC…">Comprovant components PCC…</span>';
  try{
    const response=await fetch(`/api/managed-app-hosts/runtime-health/${encodeURIComponent(resource.app_management?.host_id||resource.id)}`,{cache:"no-store"});
    const data=await response.json();
    if(token!==containerRuntimeHealthToken||selectedResource!==resource.id)return;
    if(!response.ok||data.ok===false)throw new Error(data.error||"No disponible");
    const health=data.health||{};
    if(health.status==="current"){
      target.innerHTML=`<div class="pcc-runtime-summary ok"><span><strong data-i18n="Components PCC actualitzats">Components PCC actualitzats</strong><small>Runtime ${esc(health.revision||"")}</small></span><span class="status-dot ok"></span></div>`;
      return;
    }
    if(health.status==="update_available"){
      target.innerHTML=`<div class="pcc-runtime-summary warning"><span><strong data-i18n="Actualització de gestió disponible">Actualització de gestió disponible</strong><small>Els components PCC d'aquest host són anteriors al runtime ${esc(health.revision||"")}.</small></span><button type="button" class="mini-btn attention" data-pcc-runtime-update data-i18n="Actualitzar">Actualitzar</button></div>`;
      target.querySelector("[data-pcc-runtime-update]")?.addEventListener("click",()=>openPccRuntimeDialog(resource,data));
      return;
    }
    target.innerHTML=`<div class="pcc-runtime-summary warning"><span><strong data-i18n="No s’ha pogut verificar la gestió PCC">No s’ha pogut verificar la gestió PCC</strong><small>${esc(health.detail||health.error||window.PCCI18n.t("Revisa la connectivitat del Managed App Host."))}</small></span></div>`;
  }catch(error){
    if(token!==containerRuntimeHealthToken)return;
    target.innerHTML=`<div class="pcc-runtime-summary warning"><span><strong data-i18n="Gestió PCC no disponible">Gestió PCC no disponible</strong><small>${esc(pccDisplayMessage(error?.message||"No s’ha pogut comprovar el runtime del host."))}</small></span></div>`;
  }
}

function closePccRuntimeDialog(){ document.getElementById("pccRuntimeDialog")?.remove(); }
function openPccRuntimeDialog(resource,data){
  closePccRuntimeDialog();
  const reconcile=data.reconciliation||{};
  const dialog=document.createElement("div");
  dialog.id="pccRuntimeDialog";
  dialog.className="container-policy-dialog-backdrop";
  dialog.onclick=event=>{if(event.target===dialog)closePccRuntimeDialog();};
  dialog.innerHTML=`<div class="container-policy-dialog" role="dialog" aria-modal="true">
    <div class="container-policy-dialog-head"><div><div class="detail-label" data-i18n="GESTIÓ PCC">GESTIÓ PCC</div><h3>${esc(resource.name||resource.id)}</h3><div class="resource-muted" data-i18n="Actualitza els components de gestió sense modificar Docker, les apps ni les dades.">Actualitza els components de gestió sense modificar Docker, les apps ni les dades.</div></div><button class="icon-btn" type="button" aria-label="${esc(window.PCCI18n.t("Tancar"))}">×</button></div>
    <div class="pcc-runtime-changes">${(reconcile.changes||[]).map(x=>`<div>✓ ${esc(x)}</div>`).join("")}</div>
    <div class="managed-host-command"><pre>${esc(reconcile.command||"")}</pre></div>
    <div class="pcc-runtime-dialog-actions"><button type="button" class="mini-btn attention" data-copy-runtime data-i18n="Copiar ordre per a PVE">Copiar ordre per a PVE</button><button type="button" class="mini-btn" data-verify-runtime data-i18n="Ja l'he executat · Verificar">Ja l'he executat · Verificar</button></div>
    <div class="container-policy-error" data-runtime-error hidden></div>
  </div>`;
  document.body.appendChild(dialog);
  dialog.querySelector('.icon-btn').onclick=closePccRuntimeDialog;
  dialog.querySelector('[data-copy-runtime]').onclick=async()=>{
    const copy=dialog.querySelector('[data-copy-runtime]');
    const errorBox=dialog.querySelector('[data-runtime-error]');
    try{
      await writeManagedHostClipboard(reconcile.command||"");
      copy.textContent=window.PCCI18n.t("✓ Ordre copiada");
      dialog.querySelector('[data-verify-runtime]').classList.add('attention');
      copy.classList.remove('attention');
      errorBox.hidden=true;
      errorBox.textContent="";
    }catch(error){
      errorBox.hidden=false;
      errorBox.textContent=pccDisplayMessage(error.message||"No s'ha pogut copiar. Selecciona l'ordre manualment.");
    }
  };
  dialog.querySelector('[data-verify-runtime]').onclick=async()=>{
    const button=dialog.querySelector('[data-verify-runtime]'); button.disabled=true; button.textContent=window.PCCI18n.t("Verificant…");
    try{
      const response=await fetch(`/api/managed-app-hosts/runtime-health/${encodeURIComponent(resource.app_management?.host_id||resource.id)}?refresh=true`,{cache:"no-store"});
      const fresh=await response.json();
      if(!response.ok||fresh.ok===false||fresh.health?.status!=="current")throw new Error("Els components encara no coincideixen amb aquesta versió de PCC.");
      closePccRuntimeDialog(); loadContainerRuntimeHealth(resource);
    }catch(error){const box=dialog.querySelector('[data-runtime-error]');box.hidden=false;box.textContent=pccDisplayMessage(error.message);button.disabled=false;button.textContent=window.PCCI18n.t("Tornar a verificar");}
  };
}

function renderResourceDetail(x){
  const panel=document.getElementById("resourceDetail");
  if(!panel)return;

  if(!x){
    panel.innerHTML=`
      <div class="no-selection">
        Selecciona una VM o container per veure'n els detalls.
      </div>`;
    return;
  }

  const running=x.status==="running";
  const isVM=x.type==="qemu";
  const appManagement=x.app_management||{};
  const appPolicy=appManagement.policy;
  const resourceActionState=(window.resourceActions||{})[
    `${x.type}:${x.vmid}`
  ];
  const cpu=((Number(x.cpu)||0)*100).toFixed(1);

  const ramPct=x.maxmem
    ? Math.max(0,Math.min((x.mem/x.maxmem)*100,100))
    : 0;

  const apps=!isVM
    ? (window.currentApps||[])
        .filter(app=>Number(app.ct)===Number(x.vmid))
        .sort((a,b)=>String(a.name).localeCompare(
          String(b.name),
          undefined,
          {sensitivity:"base",numeric:true}
        ))
    : [];

  panel.innerHTML=`
    <div class="detail-head">
      <div class="detail-title">
        <div class="detail-app-identity">
          <span class="resource-detail-icon ${isVM?"vm":"ct"}">
            ${isVM?"▰":"▣"}
          </span>

          <div>
            <h2>${esc(x.name||x.id)}</h2>
            <div class="meta">
              ${isVM?"VM":"CT"}${x.vmid} · ${esc(x.node||"")}${managementIpSuffix(x.app_management?.management_ip)}
            </div>
          </div>
        </div>

        <div class="status ${
          resourceActionState ? "busy" :
          running ? "ok" : "stopped-text"
        }">
          ● ${
            resourceActionState==="shutdown" ||
            resourceActionState==="stop"
              ? window.PCCI18n.t("Aturant")
              : resourceActionState==="start"
                ? window.PCCI18n.t("Iniciant")
                : resourceActionState==="reboot"
                  ? window.PCCI18n.t("Reiniciant")
                  : running
                    ? window.PCCI18n.t("Running")
                    : window.PCCI18n.t("Stopped")
          }
        </div>
      </div>
    </div>

    <div class="detail-body">

      <div class="detail-section resource-controls">
        <div class="control-buttons">
          ${resourceActionState
            ? `
              <button class="action-btn disabled" disabled>
                <span class="state-dot busy"></span>
                ${
                  resourceActionState==="reboot" ? window.PCCI18n.t("Reiniciant...") :
                  resourceActionState==="shutdown" ? window.PCCI18n.t("Aturant...") :
                  resourceActionState==="stop" ? window.PCCI18n.t("Aturant...") :
                  resourceActionState==="start" ? window.PCCI18n.t("Iniciant...") :
                  window.PCCI18n.t("Processant...")
                }
              </button>
            `
            : running
              ? `
                <button class="action-btn"
                        onclick="resourceAction('${x.type}',${x.vmid},'reboot')"
                        title="Reiniciar ${isVM?"la VM":"el container"}">
                  <span class="action-icon">↻</span>
                  ${esc(window.PCCI18n.t("Reiniciar"))}
                </button>

                <button class="action-btn"
                        onclick="resourceAction('${x.type}',${x.vmid},'shutdown')"
                        title="Aturar ${isVM?"la VM":"el container"}">
                  <span class="action-icon">⏻</span>
                  ${esc(window.PCCI18n.t("Aturar"))}
                </button>
              `
              : `
                <button class="action-btn primary"
                        onclick="resourceAction('${x.type}',${x.vmid},'start')"
                        title="Iniciar ${isVM?"la VM":"el container"}">
                  <span class="action-icon">▶</span>
                  ${esc(window.PCCI18n.t("Iniciar"))}
                </button>
              `}
        </div>
      </div>

      <div class="resource-stats-grid">

        <div class="resource-stat-column resource-info-column">
          <div class="detail-label" data-i18n="Resource Info">${esc(window.PCCI18n.t("Resource Info"))}</div>

          <div class="info-row">
            <span data-i18n="Tipus">Tipus</span>
            <span>${isVM?"Virtual Machine":"LXC Container"}</span>
          </div>

          <div class="info-row">
            <span>VMID</span>
            <span>${x.vmid}</span>
          </div>

          <div class="info-row">
            <span data-i18n="Node">Node</span>
            <span>${esc(x.node||"—")}</span>
          </div>

          <div class="info-row">
            <span>CPU</span>
            <span>${running?`${cpu}% / ${x.maxcpu||0} cores`:"—"}</span>
          </div>

          <div class="info-row">
            <span>RAM</span>
            <span>
              ${running
                ? `${bytes(x.mem)} / ${bytes(x.maxmem)} · ${ramPct.toFixed(0)}%`
                : "—"}
            </span>
          </div>

          <div class="info-row resource-disk-detail-row">
            <span data-i18n="Disc">Disc</span>
            <span>${resourceDiskHtml(x)}</span>
          </div>

          <div class="info-row">
            <span data-i18n="Uptime">Uptime</span>
            <span>${running?resourceUptime(x.uptime):"—"}</span>
          </div>
        </div>

        <div class="resource-stat-column activity-column">
          <div class="detail-label" data-i18n="Activity">Activity</div>

          <div class="info-row">
            <span data-i18n="Disk read">Disk read</span>
            <span>${dataSize(x.diskread)}</span>
          </div>

          <div class="info-row">
            <span data-i18n="Disk write">Disk write</span>
            <span>${dataSize(x.diskwrite)}</span>
          </div>

          <div class="info-row">
            <span data-i18n="Network in">Network in</span>
            <span>${dataSize(x.netin)}</span>
          </div>

          <div class="info-row">
            <span data-i18n="Network out">Network out</span>
            <span>${dataSize(x.netout)}</span>
          </div>
        </div>

      </div>

      ${!isVM && appManagement.managed_host ? `
        <div class="detail-section app-management-policy app-management-policy-compact">
          <div class="app-policy-compact-main">
            <div class="detail-label" data-i18n="Gestió d'aplicacions">Gestió d'aplicacions</div>
            <div class="app-policy-compact-status">
              <strong>${appPolicyLabel(appPolicy)}</strong>
              ${appManagement.default_install_host?' · <span class="app-policy-default-inline" data-i18n="Destí predeterminat">Destí predeterminat</span>':""}
            </div>
          </div>
          <button type="button" class="mini-btn app-policy-configure"
                  onclick="openContainerAppPolicyDialog('${esc(x.id)}')" data-i18n="Configurar">Configurar</button>
        </div>
      `:""}

      ${!isVM && appManagement.managed_host ? `
        <div class="detail-section pcc-runtime-section">
          <div class="detail-label" data-i18n="Gestió PCC">Gestió PCC</div>
          <div data-pcc-runtime-health><span class="resource-muted" data-i18n="Comprovant components PCC…">Comprovant components PCC…</span></div>
        </div>
      `:""}

      ${apps.length ? `
        <div class="detail-section resource-apps-section">
          <div class="detail-label" data-i18n="Applications">Applications</div>

          <div class="resource-app-list">
            ${apps.map(app=>{
              const runtime=getAppRuntime(app);
              const components=
                app.components||app.containers||app.workloads||[];

              return `
                <div class="resource-app-row"
                     title="${esc(appCatalogIdentity(app).title)}">

                  <img class="resource-app-icon"
                       src="${esc(appIcon(app))}"
                       alt=""
                       onerror="this.src='/static/icons/app.svg'">

                  <button class="resource-app-main resource-app-open"
                          type="button"
                          onclick="event.stopPropagation();openInstalledApp(${Number(app.ct)},'${esc(app.name)}')">
                    <div class="resource-app-name">
                      ${esc(appCatalogIdentity(app).title)}
                    </div>

                    <div class="resource-app-meta">
                      ${components.length}
                      ${components.length===1?"component":"components"}
                    </div>
                  </button>

                  ${
                    installedAppHasDiscoverSheet(app)
                      ? `
                        <button class="resource-app-sheet-link"
                                type="button"
                                onclick="event.stopPropagation();openDiscoverAppForInstalled(${Number(app.ct)},'${esc(app.name)}','containers')">
                          Veure Fitxa
                        </button>
                      `
                      : ""
                  }

                  <span class="state-dot ${
                    runtime==="running"
                      ? "ok"
                      : runtime==="problem"
                        ? "warning"
                        : "stopped"
                  }"
                  title="${esc(runtime)}"></span>
                </div>`;
            }).join("")}
          </div>
        </div>
      ` : ""}

    </div>`;

  if(!isVM && appManagement.managed_host) loadContainerRuntimeHealth(x);
}

async function loadContainers(){
  await loadIconIndex();
  await ensureDiscoverCatalog();

  const [resourcesResponse,appsResponse]=await Promise.all([
    pageRead("/api/containers",{cache:"no-store"}),
    pageRead("/api/apps",{cache:"no-store"})
  ]);

  if(!resourcesResponse.ok)throw new Error("Containers API");
  if(!appsResponse.ok)throw new Error("Apps API");

  const items=await resourcesResponse.json();
  const appData=await appsResponse.json();
  if(currentPage!=="containers")return;
  const containerStatus=appData.features?.containers ||
    appData.providers?.proxmox;

  window.currentApps=appData.apps||[];

  items.sort((a,b)=>{
    const ta=a.type==="qemu" ? 0 : 1;
    const tb=b.type==="qemu" ? 0 : 1;
    if(ta!==tb)return ta-tb;
    return Number(a.vmid)-Number(b.vmid);
  });

  window.currentResources=items;

  const running=items.filter(x=>x.status==="running").length;

  setHead(
    window.PCCI18n.t("Containers & VMs"),
    "",
    [
      `${items.length} recursos`,
      `${running} actius`
    ]
  );

  if(!items.length && containerStatus && !containerStatus.available){
    selectedResource=null;
    window.currentResources=[];
    document.getElementById("content").innerHTML=featureState(
      window.PCCI18n.t("Inventari Proxmox no disponible"),
      statusMessage(containerStatus,"Proxmox"),
      window.PCCI18n.t("L'aplicació continua operativa; només aquesta vista depèn de Proxmox accessible."),
      "proxmox"
    );
    bindSystemSetupLinks();
    return;
  }

  if(!selectedResource && items.length)
    selectedResource=items[0].id;

  if(selectedResource && !items.some(x=>x.id===selectedResource))
    selectedResource=items[0]?.id||null;

  document.getElementById("content").innerHTML=`
    <div class="containers-layout">

      <div class="table-wrap containers-wrap">
        <table class="containers-table">
          <thead>
            <tr>
              <th data-i18n="Tipus">Tipus</th>
              <th data-i18n="Nom">Nom</th>
              <th>ID</th>
              <th data-i18n="Estat">Estat</th>
              <th>CPU</th>
              <th>RAM</th>
              <th data-i18n="Disc">Disc</th>
              <th data-i18n="Uptime">Uptime</th>
            </tr>
          </thead>

          <tbody>
            ${items.map(x=>{
              const running=x.status==="running";
              const isVM=x.type==="qemu";
              const action=(window.resourceActions||{})[
                `${x.type}:${x.vmid}`
              ];

              const actionLabel=
                action==="reboot" ? window.PCCI18n.t("Reiniciant...") :
                action==="shutdown" ? window.PCCI18n.t("Aturant...") :
                action==="stop" ? window.PCCI18n.t("Aturant...") :
                action==="start" ? window.PCCI18n.t("Iniciant...") :
                null;

              const cpu=((Number(x.cpu)||0)*100).toFixed(1);

              const ramPct=x.maxmem
                ? Math.max(0,Math.min((x.mem/x.maxmem)*100,100))
                : 0;

              return `
                <tr data-resource="${esc(x.id)}"
                    class="${selectedResource===x.id?"selected":""}"
                    onclick="selectResource('${esc(x.id)}')">

                  <td>
                    <div class="resource-type ${isVM?"vm":"ct"}">
                      <span class="resource-icon">${isVM?"▰":"▣"}</span>
                      ${isVM?"VM":"CT"}
                    </div>
                  </td>

                  <td>
                    <div class="resource-name">${esc(x.name||x.id)}</div>
                    <div class="resource-node">${esc(x.node||"")}${managementIpSuffix(x.app_management?.management_ip)}</div>
                  </td>

                  <td class="resource-id">${x.vmid}</td>

                  <td>
                    ${actionLabel
                      ? `
                        <span class="state-dot busy"></span>
                        <span>${actionLabel}</span>
                      `
                      : `
                        <span class="state-dot ${running?"ok":"stopped"}"></span>
                        <span class="${running?"ok":"stopped-text"}">
                          ${running?window.PCCI18n.t("Running"):window.PCCI18n.t("Stopped")}
                        </span>
                      `}
                  </td>

                  <td>
                    ${running
                      ? `${cpu}% <span class="resource-muted">/ ${x.maxcpu||0} cores</span>`
                      : "—"}
                  </td>

                  <td>
                    ${running
                      ? `${bytes(x.mem)} <span class="resource-muted">/ ${bytes(x.maxmem)} · ${ramPct.toFixed(0)}%</span>`
                      : "—"}
                  </td>

                  <td>${resourceDiskHtml(x,{compact:true})}</td>

                  <td>
                    ${running?resourceUptime(x.uptime):"—"}
                  </td>

                </tr>`;
            }).join("")}
          </tbody>
        </table>
      </div>

      <aside id="resourceDetail" class="detail-panel"></aside>

    </div>`;

  renderResourceDetail(
    items.find(x=>x.id===selectedResource)
  );
}

function updateResourceUI(resource){
  if(!resource) return;

  const key=`${resource.type}:${resource.vmid}`;
  const action=(window.resourceActions||{})[key];

  const index=(window.currentResources||[]).findIndex(
    x=>x.type===resource.type &&
       Number(x.vmid)===Number(resource.vmid)
  );

  if(index>=0)
    window.currentResources[index]=resource;

  const row=document.querySelector(
    `tr[data-resource="${CSS.escape(resource.id)}"]`
  );

  if(row){
    const cells=row.querySelectorAll("td");
    const running=resource.status==="running";
    const stopping=action==="shutdown" || action==="stop";
    const starting=action==="start";
    const rebooting=action==="reboot";
    const busy=stopping || starting || rebooting;

    const actionLabel=
      action==="reboot" ? "Reiniciant..." :
      action==="shutdown" ? "Aturant..." :
      action==="stop" ? "Aturant..." :
      action==="start" ? "Iniciant..." :
      null;

    const cpu=((Number(resource.cpu)||0)*100).toFixed(1);

    const ramPct=resource.maxmem
      ? Math.max(
          0,
          Math.min(
            (resource.mem/resource.maxmem)*100,
            100
          )
        )
      : 0;

    cells[3].innerHTML=actionLabel
      ? `
        <span class="state-dot busy"></span>
        <span>${actionLabel}</span>
      `
      : `
        <span class="state-dot ${running?"ok":"stopped"}"></span>
        <span class="${running?"ok":"stopped-text"}">
          ${esc(window.PCCI18n.t(running?"Running":"Stopped"))}
        </span>
      `;

    cells[4].innerHTML=running
      ? `${cpu}% <span class="resource-muted">/ ${resource.maxcpu||0} cores</span>`
      : "—";

    cells[5].innerHTML=running
      ? `${bytes(resource.mem)} <span class="resource-muted">/ ${bytes(resource.maxmem)} · ${ramPct.toFixed(0)}%</span>`
      : "—";

    cells[6].innerHTML=resourceDiskHtml(resource,{compact:true});

    cells[7].innerHTML=running
      ? resourceUptime(resource.uptime)
      : "—";
  }

  if(selectedResource===resource.id)
    renderResourceDetail(resource);
}

function getAppHealth(app){
  const components=app.components||app.containers||app.workloads||[];
  const total=components.length;

  let running=0;
  let healthy=0;
  let unhealthy=0;
  let starting=0;
  let healthchecks=0;

  components.forEach(c=>{
    const state=String(c.state||"").toLowerCase();
    const health=String(c.health||"").toLowerCase();

    if(state==="running")
      running++;

    if(health){
      healthchecks++;

      if(health==="healthy")
        healthy++;
      else if(health==="unhealthy")
        unhealthy++;
      else if(health==="starting")
        starting++;
    }
  });

  let status="problem";

  if(total>0 && running===0){
    status="stopped";
  }else if(running<total){
    status="degraded";
  }else if(unhealthy>0){
    status="unhealthy";
  }else if(starting>0){
    status="starting";
  }else if(running===total){
    status=healthchecks>0 ? "healthy" : "running";
  }

  return {
    status,
    total,
    running,
    healthy,
    unhealthy,
    starting,
    healthchecks
  };
}

function getAppRuntime(app){
  const health=getAppHealth(app);

  if(health.status==="stopped")
    return "stopped";

  if(
    health.status==="healthy" ||
    health.status==="running"
  )
    return "running";

  return "problem";
}

function appOperationDecision(app,operation){
  return app?.authorization?.[operation] || {
    allowed:true,
    operation,
    policy:"managed",
    reason:null
  };
}

function appOperationAllowed(app,operation){
  return appOperationDecision(app,operation).allowed!==false;
}

function blockedAppAction(label,icon,decision,extraClass=""){
  return `
    <button class="action-btn disabled ${extraClass}"
            type="button"
            title="${esc(window.PCCI18n.t(decision?.reason||"Operació bloquejada per policy"))}" disabled>
      <span class="action-icon">${icon}</span>
      ${esc(window.PCCI18n.t(label))}
    </button>
  `;
}


let truenasIconIndex={};
let dashboardIconIndex=[];

async function loadIconIndex(){
  if(
    Object.keys(truenasIconIndex).length &&
    dashboardIconIndex.length
  )return;

  try{
    const [truenasResponse,dashboardResponse]=await Promise.all([
      fetch("/static/icons/truenas/index.json",{cache:"no-store"}),
      fetch("/static/icons/dashboard/index.json",{cache:"no-store"})
    ]);

    if(truenasResponse.ok)
      truenasIconIndex=await truenasResponse.json();

    if(dashboardResponse.ok)
      dashboardIconIndex=await dashboardResponse.json();
  }catch(e){
    if(!truenasIconIndex)truenasIconIndex={};
    if(!dashboardIconIndex)dashboardIconIndex=[];
  }
}

function appCatalogIdentity(app){
  const key=`${app.ct}:${app.name}`;
  const assessment=window.appUpdateAssessments?.[key];
  const catalog=assessment?.catalog;

  return {
    name:String(catalog?.name||app.name||""),
    title:String(catalog?.title||app.name||"")
  };
}

function appAutomaticIcon(app){
  const technicalName=String(app?.name||"").toLowerCase();
  const identity=appCatalogIdentity(app);
  const catalogName=identity.name.toLowerCase();

  const file=
    truenasIconIndex[catalogName] ||
    truenasIconIndex[technicalName];

  if(file)
    return `/static/icons/truenas/${file}`;

  return "/static/icons/app.svg";
}

function appIcon(app){
  return app?.custom_icon || appAutomaticIcon(app);
}

function availableAppIcons(){
  const icons=[];
  const seen=new Set();

  const add=(path,source)=>{
    if(!path || seen.has(path))return;
    seen.add(path);
    icons.push({path,source});
  };

  [
    "/static/icons/app.svg",
    "/static/icons/immich.svg",
    "/static/icons/radarr.svg",
    "/static/icons/seerr.svg",
    "/static/icons/sonarr.svg"
  ].forEach(path=>add(path,"uriester"));

  Object.values(truenasIconIndex||{}).forEach(file=>{
    if(file)add(`/static/icons/truenas/${file}`,"truenas");
  });

  (dashboardIconIndex||[]).forEach(file=>{
    if(file)add(`/static/icons/dashboard/${file}`,"dashboard");
  });

  return icons.sort((a,b)=>
    appIconLabel(a.path).localeCompare(
      appIconLabel(b.path),
      undefined,
      {sensitivity:"base",numeric:true}
    )
  );
}

let appIconPickerSource="all";

function setAppIconPickerSource(source){
  appIconPickerSource=source||"all";

  document.querySelectorAll("[data-icon-source-filter]").forEach(button=>{
    button.classList.toggle(
      "primary",
      button.dataset.iconSourceFilter===appIconPickerSource
    );
  });

  filterAppIconPicker();
}

function filterAppIconPicker(){
  const q=String(
    document.getElementById("appIconPickerSearch")?.value||""
  ).trim().toLowerCase();

  document.querySelectorAll(
    "#appIconPickerGrid [data-icon-path]"
  ).forEach(node=>{
    const text=String(node.dataset.iconPath||"").toLowerCase();
    const source=String(node.dataset.iconSource||"");
    const sourceMatches=
      appIconPickerSource==="all" ||
      source===appIconPickerSource;
    const queryMatches=!q || text.includes(q);

    node.style.display=
      sourceMatches && queryMatches ? "" : "none";
  });
}

function appIconLabel(path){
  return String(path||"")
    .split("/")
    .pop()
    .replace(/\.(svg|png|webp)$/i,"")
    .replace(/[-_]+/g," ");
}

function closeAppIconPicker(){
  document.getElementById("appIconPickerDialog")?.remove();
}

async function saveAppCustomIcon(ct,name,path){
  const response=await fetch(
    `/api/apps/${encodeURIComponent(ct)}/${encodeURIComponent(name)}/icon`,
    {
      method:"PUT",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({icon:path})
    }
  );

  const result=await response.json();

  if(!response.ok || !result?.ok)
    throw new Error(result?.error||"No s'ha pogut guardar la icona");

  const app=window.currentAppsData?.apps?.find(
    item=>Number(item.ct)===Number(ct) && item.name===name
  );

  if(app)app.custom_icon=path;

  closeAppIconPicker();
  renderAppsTable();

  if(app)
    renderAppDetail(app,window.currentAppsData?.hosts||{});
}

async function resetAppCustomIcon(ct,name){
  const response=await fetch(
    `/api/apps/${encodeURIComponent(ct)}/${encodeURIComponent(name)}/icon`,
    {method:"DELETE"}
  );

  const result=await response.json();

  if(!response.ok || !result?.ok)
    throw new Error(result?.error||"No s'ha pogut restaurar la icona");

  const app=window.currentAppsData?.apps?.find(
    item=>Number(item.ct)===Number(ct) && item.name===name
  );

  if(app)app.custom_icon=null;

  closeAppIconPicker();
  renderAppsTable();

  if(app)
    renderAppDetail(app,window.currentAppsData?.hosts||{});
}

function openAppIconPicker(ct,name){
  const app=window.currentAppsData?.apps?.find(
    item=>Number(item.ct)===Number(ct) && item.name===name
  );

  if(!app)return;

  closeAppIconPicker();

  const icons=availableAppIcons();
  const automatic=appAutomaticIcon(app);
  const selected=app.custom_icon||"";
  appIconPickerSource="all";

  const dialog=document.createElement("div");
  dialog.id="appIconPickerDialog";
  dialog.className="app-icon-picker-backdrop";

  dialog.innerHTML=`
    <div class="app-icon-picker-dialog">
      <div class="app-icon-picker-head">
        <div>
          <h3>Icona de ${esc(appCatalogIdentity(app).title)}</h3>
          <div class="muted">
            Tria una icona o deixa que URIester la seleccioni automàticament.
          </div>
        </div>
        <button class="action-btn"
                onclick="closeAppIconPicker()">×</button>
      </div>

      <div class="app-icon-picker-tools">
        <input id="appIconPickerSearch"
               class="search"
               type="search"
               placeholder="${esc(window.PCCI18n.t("Cerca una icona..."))}"
               oninput="filterAppIconPicker()">

        <button class="action-btn ${selected?"":"primary"}"
                onclick="resetAppCustomIcon(${Number(app.ct)},'${esc(app.name)}')">
          Automàtica
        </button>
      </div>

      <div class="app-icon-source-filters">
        <button class="action-btn primary"
                data-icon-source-filter="all"
                onclick="setAppIconPickerSource('all')">
          Totes
        </button>
        <button class="action-btn"
                data-icon-source-filter="truenas"
                onclick="setAppIconPickerSource('truenas')">
          TrueNAS
        </button>
        <button class="action-btn"
                data-icon-source-filter="dashboard"
                onclick="setAppIconPickerSource('dashboard')">
          Dashboard
        </button>
        <button class="action-btn"
                data-icon-source-filter="uriester"
                onclick="setAppIconPickerSource('uriester')">
          URIester
        </button>
      </div>

      <button class="app-icon-auto-card ${selected?"":"selected"}"
              onclick="resetAppCustomIcon(${Number(app.ct)},'${esc(app.name)}')">
        <img src="${esc(automatic)}"
             alt=""
             onerror="this.src='/static/icons/app.svg'">
        <span>
          <strong data-i18n="Automàtica">Automàtica</strong>
          <small data-i18n="URIester escull la millor icona disponible">URIester escull la millor icona disponible</small>
        </span>
      </button>

      <div id="appIconPickerGrid" class="app-icon-picker-grid">
        ${icons.map(icon=>`
          <button class="app-icon-choice ${selected===icon.path?"selected":""}"
                  data-icon-path="${esc(icon.path)}"
                  data-icon-source="${esc(icon.source)}"
                  title="${esc(appIconLabel(icon.path))}"
                  onclick="saveAppCustomIcon(${Number(app.ct)},'${esc(app.name)}','${esc(icon.path)}')">
            <img src="${esc(icon.path)}"
                 alt=""
                 loading="lazy"
                 onerror="this.parentElement.style.display='none'">
            <span>${esc(appIconLabel(icon.path))}</span>
          </button>
        `).join("")}
      </div>
    </div>
  `;

  dialog.addEventListener("click",event=>{
    if(event.target===dialog)closeAppIconPicker();
  });

  document.body.appendChild(dialog);
  document.getElementById("appIconPickerSearch")?.focus();
}

function renderAppDetail(app,hosts){
  const panel=document.getElementById("appDetail");
  if(!panel)return;

  delete panel.dataset.updateKey;

  if(!app){
    panel.innerHTML=`<div class="no-selection">${esc(window.PCCI18n.t("Selecciona una aplicació per veure'n els detalls."))}</div>`;
    return;
  }

  const host=hosts?.[String(app.ct)] || hosts?.[app.ct];
  const offline=host && !host.online;
  const cpu=Number(app.cpu||0);
  const memory=Number(app.memory||0);
  const appKey=`${app.ct}:${app.name}`;
  const updateAssessment=window.appUpdateAssessments?.[appKey];
  const lifecyclePolicy=appOperationDecision(app,"restart");

  panel.innerHTML=`
    ${offline?`<div class="offline-banner">${esc(window.PCCI18n.t("CT{ct} no respon. Es mostren les últimes dades conegudes.",{ct:app.ct}))}</div>`:""}
    ${lifecyclePolicy.policy && lifecyclePolicy.policy!=="managed"?`
      <div class="offline-banner">
        ${esc(window.PCCI18n.t("Policy {policy} · {reason}",{policy:lifecyclePolicy.policy,reason:window.PCCI18n.t(lifecyclePolicy.reason||"Algunes operacions estan restringides.")}))}
      </div>
    `:""}
    <div class="detail-head">
      <div class="detail-title">
        <div class="detail-app-identity">
          <button class="detail-app-icon-button"
                  type="button"
                  title="${esc(window.PCCI18n.t("Canviar icona"))}"
                  onclick="openAppIconPicker(${Number(app.ct)},'${esc(app.name)}')">
            <img class="detail-app-icon"
                 src="${appIcon(app)}"
                 alt=""
                 onerror="this.src='/static/icons/app.svg'">
            <span class="detail-app-icon-edit">✎</span>
          </button>
          <div>
            <h2>${esc(appCatalogIdentity(app).title)}</h2>
            <div class="meta">CT${app.ct} · ${esc(app.host)}</div>
          </div>
        </div>
        <div class="app-detail-head-actions">
          ${(()=>{
            const h=getAppHealth(app);

            let statusHtml;

            if(h.status==="stopped")
              statusHtml='<div class="status stopped-text" data-i18n="● Stopped">● Stopped</div>';
            else if(h.status==="healthy")
              statusHtml='<div class="status ok" data-i18n="● Healthy">● Healthy</div>';
            else if(h.status==="running")
              statusHtml='<div class="status ok" data-i18n="● Running">● Running</div>';
            else if(h.status==="starting")
              statusHtml='<div class="status warn" data-i18n="● Starting">● Starting</div>';
            else if(h.status==="degraded")
              statusHtml='<div class="status warn" data-i18n="● Degraded">● Degraded</div>';
            else if(h.status==="unhealthy")
              statusHtml='<div class="status ko" data-i18n="● Unhealthy">● Unhealthy</div>';
            else
              statusHtml='<div class="status ko" data-i18n="● Problem">● Problem</div>';

            return `
              ${statusHtml}
              ${
                installedAppHasDiscoverSheet(app)
                  ? `
                    <button class="app-detail-sheet-link"
                            type="button"
                            onclick="openDiscoverAppForInstalled(${Number(app.ct)},'${esc(app.name)}','installed')">
                      ${esc(window.PCCI18n.t("Veure Fitxa"))}
                    </button>
                  `
                  : ""
              }
            `;
          })()}
        </div>
      </div>
    </div>
    <div class="detail-body">
      <div class="detail-section">
        <div class="control-buttons">
          ${(()=>{
            const key=`${app.ct}:${app.name}`;
            const action=(window.appActions||{})[key];
            const runtime=getAppRuntime(app);
            const stopped=runtime==="stopped";
            const startDecision=appOperationDecision(app,"start");
            const stopDecision=appOperationDecision(app,"stop");
            const restartDecision=appOperationDecision(app,"restart");
            const logsDecision=appOperationDecision(app,"logs");
            const updateDecision=appOperationDecision(app,"update");
            const uninstallDecision=appOperationDecision(app,"uninstall");

            if(action==="stopping"){
              return `
                <button class="action-btn disabled" disabled>
                  <span class="state-dot busy"></span>
                  ${esc(window.PCCI18n.t("Aturant..."))}
                </button>
              `;
            }

            if(action==="starting"){
              return `
                <button class="action-btn disabled" disabled>
                  <span class="state-dot busy"></span>
                  ${esc(window.PCCI18n.t("Iniciant..."))}
                </button>
              `;
            }

            if(action==="restarting"){
              return `
                <button class="action-btn disabled" disabled>
                  <span class="state-dot busy"></span>
                  ${esc(window.PCCI18n.t("Reiniciant..."))}
                </button>
              `;
            }

            if(stopped){
              return `
                ${startDecision.allowed
                  ? `<button class="action-btn primary"
                             onclick="startApp(${app.ct},'${esc(app.name)}')">
                       <span class="action-icon">▶</span>
                       ${esc(window.PCCI18n.t("Iniciar"))}
                     </button>`
                  : blockedAppAction("Iniciar","▶",startDecision,"primary")}

                ${logsDecision.allowed
                  ? `<button class="action-btn"
                             onclick="openLogs(${app.ct},'${esc(app.name)}')">
                       <span class="action-icon">≡</span>
                       ${esc(window.PCCI18n.t("Logs"))}
                     </button>`
                  : blockedAppAction("Logs","≡",logsDecision)}

                ${uninstallDecision.allowed
                  ? `<button class="action-btn danger"
                             onclick="openAppUninstall(${app.ct},'${esc(app.name)}')">
                       <span class="action-icon">×</span>
                       ${esc(window.PCCI18n.t("Desinstal·lar"))}
                     </button>`
                  : blockedAppAction("Desinstal·lar","×",uninstallDecision,"danger")}
              `;
            }

            return `
              ${getAppConfig(app.ct,app.name).url
                ? `<button class="action-btn"
                           onclick="openApp(${app.ct},'${esc(app.name)}')">
                     <span class="action-icon">↗</span>
                     ${esc(window.PCCI18n.t("Obrir"))}
                   </button>`
                : `<button class="action-btn disabled"
                           title="${esc(window.PCCI18n.t("Aquesta aplicació no té una interfície web configurada"))}"
                           disabled>
                     <span class="action-icon">↗</span>
                     ${esc(window.PCCI18n.t("Obrir"))}
                   </button>`
              }

              ${restartDecision.allowed
                ? `<button class="action-btn primary"
                           onclick="restartApp(${app.ct},'${esc(app.name)}')">
                     <span class="action-icon">↻</span>
                     ${esc(window.PCCI18n.t("Reiniciar"))}
                   </button>`
                : blockedAppAction("Reiniciar","↻",restartDecision,"primary")}

              ${stopDecision.allowed
                ? `<button class="action-btn danger"
                           onclick="stopApp(${app.ct},'${esc(app.name)}')">
                     <span class="action-icon">■</span>
                     ${esc(window.PCCI18n.t("Aturar"))}
                   </button>`
                : blockedAppAction("Aturar","■",stopDecision,"danger")}

              ${logsDecision.allowed
                ? `<button class="action-btn"
                           onclick="openLogs(${app.ct},'${esc(app.name)}')">
                     <span class="action-icon">≡</span>
                     ${esc(window.PCCI18n.t("Logs"))}
                   </button>`
                : blockedAppAction("Logs","≡",logsDecision)}

              ${
                updateAssessment?.update_available
                  ? updateDecision.allowed
                    ? `<button class="action-btn update-action-btn"
                               onclick="openAppUpdate('${appKey}')">
                         <span class="action-icon">↑</span>
                         ${esc(window.PCCI18n.t("Actualitzar"))}
                       </button>`
                    : blockedAppAction("Actualitzar","↑",updateDecision,"update-action-btn")
                  : ""
              }

              ${uninstallDecision.allowed
                ? `<button class="action-btn danger"
                           onclick="openAppUninstall(${app.ct},'${esc(app.name)}')">
                     <span class="action-icon">×</span>
                     ${esc(window.PCCI18n.t("Desinstal·lar"))}
                   </button>`
                : blockedAppAction("Desinstal·lar","×",uninstallDecision,"danger")}
            `;
          })()}
        </div>
        <div id="actionStatus"
             class="status muted"
             style="margin-top:10px"></div>
        </div>

      <div class="detail-section">
        <div class="detail-label" data-i18n="Health">Health</div>
        ${(()=>{
          const h=getAppHealth(app);

          return `
            <div class="info-row">
              <span data-i18n="Components">Components</span>
              <span>${esc(window.PCCI18n.t("{running} / {total} running",{running:h.running,total:h.total}))}</span>
            </div>

            <div class="info-row">
              <span data-i18n="Healthchecks">Healthchecks</span>
              <span>${
                h.healthchecks
                  ? esc(window.PCCI18n.t("{healthy} / {total} healthy",{healthy:h.healthy,total:h.healthchecks}))
                  : esc(window.PCCI18n.t("No healthchecks"))
              }</span>
            </div>

            <div class="component-health-list">
              ${(app.components||[]).map(c=>{
                const state=String(c.state||"").toLowerCase();
                const health=String(c.health||"").toLowerCase();

                let cls="stopped";
                let label=state||"unknown";

                if(state==="running" && health==="healthy"){
                  cls="ok";
                  label="healthy";
                }else if(state==="running" && health==="starting"){
                  cls="warn";
                  label="starting";
                }else if(state==="running" && health==="unhealthy"){
                  cls="ko";
                  label="unhealthy";
                }else if(state==="running"){
                  cls="ok";
                  label="running";
                }

                return `
                  <div class="component-health-row">
                    <span class="component-health-name">
                      ${esc(c.service||c.name)}
                    </span>
                    <span class="${cls}">
                      ● ${esc(window.PCCI18n.t(label))}
                    </span>
                  </div>
                `;
              }).join("")}
            </div>
          `;
        })()}
      </div>

      <div id="appUpdateSection"
           class="detail-section update-section"
           style="display:none"></div>

      <div class="detail-section">
        <div class="detail-label" data-i18n="Application Info">${esc(window.PCCI18n.t("Application Info"))}</div>
        <div class="info-row"><span data-i18n="Versió">Versió</span><span>${esc(appVersion(app))}</span></div>
        <div class="info-row"><span data-i18n="Host">Host</span><span>CT${app.ct} · ${esc(app.host)}</span></div>
        <div class="info-row"><span data-i18n="Components">Components</span><span>${app.components?.length||0}</span></div>
        <div class="info-row"><span>CPU</span><span>${cpu?cpu.toFixed(1)+"%":"—"}</span></div>
        <div class="info-row"><span>RAM</span><span>${memory?memShort(memory):"—"}</span></div>
      </div>

      </div>
    </div>`;

  loadAppUpdateAssessment(app);
}

function updateRiskLabel(assessment){
  const issues=assessment.known_issues||[];
  const exactOpen=issues.some(
    i=>i.state==="open" && i.relevance==="exact_upgrade_match"
  );

  if(assessment.direct_upgrade===false)
    return {
      cls:"ko",
      text:"Upgrade path blocked"
    };

  if(exactOpen)
    return {
      cls:"warn",
      text:"Review required"
    };

  if(assessment.direct_upgrade==="unknown")
    return {
      cls:"warn",
      text:"Path not verified"
    };

  return {
    cls:"ok",
    text:"Upgrade path verified"
  };
}

async function loadAppUpdateAssessment(app){
  const section=document.getElementById("appUpdateSection");
  if(!section)return;

  try{
    const response=await fetch(
      `/api/apps/${app.ct}/${encodeURIComponent(app.name)}/update-assessment`
    );

    if(!response.ok)
      return;

    const data=await response.json();

    if(!data.ok || !data.supported || !data.assessment)
      return;

    const key=`${app.ct}:${app.name}`;
    window.appUpdateAssessments[key]=data.assessment;

    // L'usuari pot haver seleccionat una altra app mentre
    // esperàvem la resposta.
    if(selectedApp!==key || appDetailMode!=="normal" || currentPage!=="apps")return;
    renderAppUpdateAssessment(data.assessment);
  }catch(error){
    console.warn("Update assessment unavailable",error);
  }
}

function renderAppUpdateAssessment(a){
  const section=document.getElementById("appUpdateSection");
  if(!section)return;

  const issues=a.known_issues||[];
  const openIssues=issues.filter(i=>i.state==="open");
  const risk=updateRiskLabel(a);

  const versionText=a.update_available
    ? `${esc(a.installed||"—")} → ${esc(a.latest||"—")}`
    : esc(a.installed||"—");

  const pathText=a.direct_upgrade===false
    ? (
        a.next_safe_version
          ? esc(window.PCCI18n.t("Next safe: {version}",{version:a.next_safe_version}))
          : esc(window.PCCI18n.t("Intermediate upgrade required"))
      )
    : (
        a.direct_upgrade==="unknown"
          ? esc(window.PCCI18n.t("Direct upgrade not verified"))
          : esc(window.PCCI18n.t("Direct upgrade verified"))
      );

  section.style.display="block";

  section.innerHTML=`
    <div class="update-head">
      <div>
        <div class="detail-label" data-i18n="Update">Update</div>
        <div class="update-version">${versionText}</div>
      </div>

      <span class="update-state ${risk.cls}">
        ● ${esc(window.PCCI18n.t(risk.text))}
      </span>
    </div>

    <div class="update-summary">
      <div class="info-row">
        <span data-i18n="Versió instal·lada">Versió instal·lada</span>
        <span>${esc(a.installed||"—")}</span>
      </div>
      <div class="info-row">
        <span data-i18n="Latest">Latest</span>
        <span>${esc(a.latest||"—")}</span>
      </div>

      <div class="info-row">
        <span data-i18n="Upgrade path">Upgrade path</span>
        <span>${pathText}</span>
      </div>

      ${
        openIssues.length
          ? `
            <div class="update-warning">
              <span class="update-warning-icon">⚠</span>
              <div>
                <strong>${esc(window.PCCI18n.t(openIssues.length===1?"{count} known upgrade issue":"{count} known upgrade issues",{count:openIssues.length}))}</strong>
                <span>${
                  esc(openIssues[0].title||window.PCCI18n.t("Requires review"))
                }</span>
              </div>
            </div>
          `
          : ""
      }
    </div>

    <button class="action-btn update-review-btn"
            onclick="reviewAppUpdate()">
      ${esc(window.PCCI18n.t("Review update"))}
      <span>›</span>
    </button>
  `;
}

function reviewAppUpdate(){
  if(selectedApp)openAppUpdate(selectedApp);
}

async function resourceAction(type,vmid,action){
  const resource=(window.currentResources||[]).find(
    x=>x.type===type && Number(x.vmid)===Number(vmid)
  );

  if(!resource) return;

  const isVM=type==="qemu";
  const kind=isVM?"VM":"container";
  const target=`${resource.name||resource.id} · ${isVM?"VM":"CT"}${vmid}`;
  const self=type==="lxc" && Number(vmid)===110;

  const config={
    start:{
      title:`Iniciar ${kind}`,
      text:`S'iniciarà ${isVM?"la màquina virtual":"el container"}.`,
      icon:"▶",
      confirmText:"Iniciar"
    },
    reboot:{
      title:`Reiniciar ${kind}`,
      text:self
        ?"Es reiniciarà el container infra. El Control Center quedarà temporalment inaccessible fins que CT110 torni a estar disponible."
        :`Es reiniciarà ${isVM?"la màquina virtual":"el container"} de forma ordenada. Els seus serveis poden no estar disponibles durant uns instants.`,
      icon:"↻",
      confirmText:"Reiniciar"
    },
    shutdown:{
      title:`Aturar ${kind}`,
      text:self
        ?"S'apagarà el container infra. El Control Center deixarà d'estar disponible i l'hauràs de tornar a iniciar des de Proxmox."
        :`Es farà una aturada ordenada ${isVM?"de la màquina virtual":"del container"}.`,
      icon:"⏻",
      confirmText:"Aturar"
    },
    stop:{
      title:`Aturar ${kind}`,
      text:self
        ?"ATENCIÓ: s'aturarà forçadament CT110, que allotja el mateix Control Center. La interfície deixarà de respondre immediatament."
        :`ATENCIÓ: aquesta és una aturada forçada. Utilitza-la només si ${isVM?"la VM":"el container"} no respon a una aturada ordenada.`,
      icon:"■",
      confirmText:"Aturar"
    }
  };

  const cfg=config[action];
  if(!cfg) return;

  const confirmed=await showConfirm({
    ...cfg,
    target,
    forceText:action==="shutdown" ? window.PCCI18n.t("Forçar aturada") : null
  });

  if(!confirmed) return;

  if(action==="shutdown" && confirmed==="force")
    action="stop";

  try{
    window.resourceActions=window.resourceActions||{};
    window.resourceActions[`${type}:${vmid}`]=action;

    updateResourceUI(resource);

    const r=await fetch(
      `/api/resources/${type}/${vmid}/${action}`,
      {method:"POST"}
    );

    const result=await r.json();

    if(!r.ok || !result.ok)
      throw new Error(result.error||`HTTP ${r.status}`);

    await waitForResourceState(type,vmid,action);
  }catch(e){
    console.error("Resource action failed:",e);
    delete window.resourceActions[`${type}:${vmid}`];

    await loadContainers();

    const current=(window.currentResources||[]).find(
      x=>x.type===type && Number(x.vmid)===Number(vmid)
    );

    if(current) renderResourceDetail(current);
  }
}

async function waitForResourceState(type,vmid,action){
  const initial=(window.currentResources||[]).find(
    x=>x.type===type && Number(x.vmid)===Number(vmid)
  );

  const initialUptime=Number(initial?.uptime)||0;
  const key=`${type}:${vmid}`;

  for(let i=0;i<45;i++){
    await new Promise(resolve=>setTimeout(resolve,1000));

    try{
      const response=await fetch(
        `/api/resources/${type}/${vmid}`,
        {cache:"no-store"}
      );

      if(!response.ok) continue;

      const resource=await response.json();

      if(resource.ok===false) continue;

      let completed=false;

      if(action==="shutdown" || action==="stop"){
        completed=resource.status==="stopped";
      }else if(action==="start"){
        completed=resource.status==="running";
      }else if(action==="reboot"){
        completed=
          resource.status==="running" &&
          Number(resource.uptime)<initialUptime;
      }

      if(completed){
        delete window.resourceActions[key];

        // Només ara exposem l'estat final confirmat.
        updateResourceUI(resource);
        return;
      }

      // L'acció continua pendent.
      // Guardem les dades noves de PVE però resourceActions
      // continua sent l'autoritat de l'estat visual.
      updateResourceUI(resource);

    }catch(e){
      console.debug("Resource polling retry:",e);
    }
  }

  // Si PVE no ha pogut confirmar el resultat, no inventem
  // Running/Stopped. Conservem l'acció pendent visualment.
  const resource=(window.currentResources||[]).find(
    x=>x.type===type && Number(x.vmid)===Number(vmid)
  );

  if(resource)
    updateResourceUI(resource);
}
function showConfirm({
  title,
  text,
  target,
  icon="?",
  confirmText=window.PCCI18n.t("Confirmar"),
  forceText=null
}){
  return new Promise(resolve=>{
    const backdrop=document.getElementById("modalBackdrop");
    const confirm=document.getElementById("modalConfirm");
    const cancel=document.getElementById("modalCancel");
    const force=document.getElementById("modalForce");

    document.getElementById("modalTitle").textContent=window.PCCI18n.t(title);
    document.getElementById("modalText").textContent=window.PCCI18n.t(text);
    document.getElementById("modalTarget").textContent=target;
    document.getElementById("modalIcon").textContent=icon;

    confirm.textContent=window.PCCI18n.t(confirmText);

    if(forceText){
      force.textContent=window.PCCI18n.t(forceText);
      force.style.display="";
    }else{
      force.style.display="none";
    }

    function close(result){
      backdrop.classList.remove("open");
      document.removeEventListener("keydown",keyboard);
      confirm.onclick=null;
      cancel.onclick=null;
      force.onclick=null;
      backdrop.onclick=null;
      resolve(result);
    }

    function keyboard(e){
      if(e.key==="Escape") close(false);
      if(e.key==="Enter") close("confirm");
    }

    confirm.onclick=()=>close("confirm");
    cancel.onclick=()=>close(false);
    force.onclick=()=>close("force");

    backdrop.onclick=e=>{
      if(e.target===backdrop) close(false);
    };

    document.addEventListener("keydown",keyboard);
    backdrop.classList.add("open");

    setTimeout(()=>confirm.focus(),50);
  });
}

async function stopApp(ct,name){
  const confirmed=await showConfirm({
    title:window.PCCI18n.t("Aturar aplicació"),
    text:window.PCCI18n.t("Tots els components d'aquesta aplicació s'aturaran i deixaran d'estar disponibles."),
    target:`${name} · CT${ct}`,
    icon:"■",
    confirmText:"Aturar"
  });

  if(!confirmed) return;

  await runAppAction(ct,name,"stop","stopping","Aturant aplicació...");
}

async function startApp(ct,name){
  await runAppAction(ct,name,"start","starting","Iniciant aplicació...");
}

async function runAppAction(ct,name,action,state,message){
  const key=`${ct}:${name}`;
  const status=document.getElementById("actionStatus");

  window.appActions=window.appActions||{};
  window.appActions[key]=state;

  if(status){
    status.className="action-progress";
    status.innerHTML=
      `<span class="state-dot busy"></span> ${esc(window.PCCI18n.t(message))}`;
  }

  renderAppsTable();

  try{
    const r=await fetch(
      `/api/apps/${ct}/${encodeURIComponent(name)}/${action}`,
      {method:"POST"}
    );

    const result=await r.json();

    if(!result.ok)
      throw new Error(result.error||`${action} failed`);

    invalidateAppsRead();
    await waitForAppState(ct,name,action);

  }catch(e){
    window.appActions[key]="failed";
    renderAppsTable();

    const box=document.getElementById("actionStatus");
    if(box){
      box.className="action-progress ko";
      box.textContent="✕ "+pccDisplayMessage(e.message);
    }
  }
}

async function waitForAppState(ct,name,action){
  const key=`${ct}:${name}`;

  for(let attempt=0;attempt<30;attempt++){
    await new Promise(r=>setTimeout(r,2000));

    try{
      const r=await fetch(
        `/api/apps/${ct}/${encodeURIComponent(name)}`,
        {cache:"no-store"}
      );
      const app=await r.json();

      if(!r.ok || app.ok===false) continue;

      const index=window.currentAppsData?.apps?.findIndex(
        a=>a.ct===ct && a.name===name
      );

      invalidateAppsRead();
      if(index>=0)
        window.currentAppsData.apps[index]=app;

      const runtime=getAppRuntime(app);

      const reached =
        action==="stop"
          ? runtime==="stopped"
          : runtime==="running";

      if(reached){
        delete window.appActions[key];
        renderAppsTable();

        const box=document.getElementById("actionStatus");

        if(box){
          box.className="action-progress ok";
          box.textContent=
            action==="stop"
              ? "✓ Aplicació aturada"
              : "✓ Aplicació operativa";
        }

        return;
      }

      renderAppsTable();

    }catch(e){}
  }

  window.appActions[key]="failed";
  renderAppsTable();

  const box=document.getElementById("actionStatus");
  if(box){
    box.className="action-progress ko";
    box.textContent=window.PCCI18n.t("✕ No s'ha pogut confirmar el nou estat");
  }
}

async function restartApp(ct,name){
  const confirmed=await showConfirm({
    title:window.PCCI18n.t("Reiniciar aplicació"),
    text:window.PCCI18n.t("Els serveis d'aquesta aplicació es reiniciaran. Durant uns segons poden no estar disponibles."),
    target:`${name} · CT${ct}`,
    icon:"↻",
    confirmText:"Reiniciar"
  });

  if(!confirmed) return;

  const key=`${ct}:${name}`;
  const status=document.getElementById("actionStatus");

  window.appActions=window.appActions||{};
  window.appActions[key]="restarting";

  if(status){
    status.className="action-progress";
    status.innerHTML=
      '<span class="state-dot busy"></span> Reiniciant aplicació...';
  }

  renderAppsTable();

  try{
    const r=await fetch(
      `/api/apps/${ct}/${encodeURIComponent(name)}/restart`,
      {method:"POST"}
    );

    const result=await r.json();

    if(!result.ok)
      throw new Error(result.error||"Restart failed");

    window.appActions[key]="starting";
    renderAppsTable();

    if(status){
      status.className="action-progress";
      status.innerHTML=
        '<span class="state-dot busy"></span> Esperant serveis...';
    }

    invalidateAppsRead();
    await waitForHealthy(ct,name);

  }catch(e){
    window.appActions[key]="failed";
    renderAppsTable();

    const box=document.getElementById("actionStatus");
    if(box){
      box.className="action-progress ko";
      box.textContent="✕ "+pccDisplayMessage(e.message);
    }
  }
}

async function waitForHealthy(ct,name){
  const key=`${ct}:${name}`;

  for(let attempt=0;attempt<30;attempt++){
    await new Promise(r=>setTimeout(r,2000));

    try{
      const r=await fetch(
        `/api/apps/${ct}/${encodeURIComponent(name)}`,
        {cache:"no-store"}
      );
      const app=await r.json();

      if(!r.ok || app.ok===false) continue;

      const index=window.currentAppsData?.apps?.findIndex(
        a=>a.ct===ct && a.name===name
      );

      invalidateAppsRead();
      if(index>=0)
        window.currentAppsData.apps[index]=app;

      if(app.healthy){
        delete window.appActions[key];

        renderAppsTable();

        const box=document.getElementById("actionStatus");
        if(box){
          box.className="action-progress ok";
          box.textContent=window.PCCI18n.t("✓ Aplicació operativa");

          setTimeout(()=>{
            if(box) box.remove();
          },4000);
        }

        return;
      }

      renderAppsTable();

    }catch(e){}
  }

  window.appActions[key]="failed";
  renderAppsTable();

  const box=document.getElementById("actionStatus");
  if(box){
    box.className="action-progress ko";
    box.textContent=
      window.PCCI18n.t("✕ L'aplicació no ha recuperat l'estat correcte");
  }
}

function openAppUpdate(key){
  selectedApp=key;
  appDetailMode="update";

  document.querySelectorAll(".app-table tbody tr").forEach(row=>{
    row.classList.toggle("selected",row.dataset.key===key);
  });

  const data=window.currentAppsData;
  if(!data)return;

  const app=data.apps.find(
    a=>`${a.ct}:${a.name}`===key
  );

  if(!app)return;

  renderAppUpdatePanel(app,data.hosts);
}

function closeAppUpdate(){
  appDetailMode="normal";

  const data=window.currentAppsData;
  if(!data || !selectedApp)return;

  const app=data.apps.find(
    a=>`${a.ct}:${a.name}`===selectedApp
  );

  renderAppDetail(app,data.hosts);
}

function renderAppUpdatePanel(app,hosts){
  const panel=document.getElementById("appDetail");
  if(!panel)return;

  const key=`${app.ct}:${app.name}`;
  panel.dataset.updateKey=key;
  const assessment=window.appUpdateAssessments?.[key];

  panel.innerHTML=`
    <div class="detail-head">
      <div class="detail-title">
        <div class="detail-app-identity">
          <img class="detail-app-icon"
               src="${appIcon(app)}"
               alt=""
               onerror="this.src='/static/icons/app.svg'">
          <div>
            <h2>${esc(app.name)}</h2>
            <div class="meta">${esc(window.PCCI18n.t("Update Intelligence"))} · CT${app.ct}</div>
          </div>
        </div>
        <div class="status warn" data-i18n="● Update">● Update</div>
      </div>
    </div>

    <div class="detail-body">
      <div class="detail-section">
        <div class="control-buttons">
          <button class="action-btn"
                  onclick="closeAppUpdate()">
            <span class="action-icon">←</span>
            ${esc(window.PCCI18n.t("Enrere"))}
          </button>

          ${
            assessment?.truenas?.changelog_url
              ? `
                <button class="action-btn"
                        onclick="window.open('${esc(assessment.truenas.changelog_url)}','_blank','noopener')">
                  <span class="action-icon">↗</span>
                  ${esc(window.PCCI18n.t("Release notes"))}
                </button>
              `
              : ""
          }

          ${
            assessment?.update_available && appOperationAllowed(app,"update")
              ? `
                <button class="action-btn update-action-btn"
                        id="runUpdatePreflight"
                        onclick="startUpdatePreflight('${esc(key)}')">
                  <span class="action-icon">↑</span>
                  ${esc(window.PCCI18n.t("Actualitzar"))}
                </button>
              `
              : ""
          }
        </div>
      </div>

      <div id="updatePanelContent"
           class="detail-section">
        ${
          assessment
            ? renderUpdatePanelContent(assessment)
            : `
              <div class="update-loading">
                <span class="state-dot busy"></span>
                ${esc(window.PCCI18n.t("Analitzant actualització..."))}
              </div>
            `
        }
      </div>
    </div>
  `;

  if(!assessment)
    loadUpdatePanelAssessment(app);
}

async function loadUpdatePanelAssessment(app){
  try{
    const r=await fetch(
      `/api/apps/${app.ct}/${encodeURIComponent(app.name)}/update-assessment`,
      {cache:"no-store"}
    );

    const data=await r.json();

    if(!r.ok || !data.ok || !data.supported || !data.assessment)
      throw new Error(data.error||"Update assessment unavailable");

    const key=`${app.ct}:${app.name}`;
    window.appUpdateAssessments[key]=data.assessment;

    if(appDetailMode!=="update" || selectedApp!==key)
      return;

    renderAppUpdatePanel(
      app,
      window.currentAppsData?.hosts||{}
    );

    renderAppsTable();

  }catch(error){
    const box=document.getElementById("updatePanelContent");

    if(box){
      box.innerHTML=`
        <div class="status ko">
          ✕ ${esc(window.PCCI18n.t("No s'ha pogut analitzar l'actualització"))}
        </div>
      `;
    }
  }
}


async function startUpdatePreflight(key){
  const data=window.currentAppsData;
  if(!data)return;

  const app=data.apps.find(
    a=>`${a.ct}:${a.name}`===key
  );
  if(!app)return;

  const content=document.getElementById("updatePanelContent");
  const button=document.getElementById("runUpdatePreflight");

  if(button){
    button.disabled=true;
    button.innerHTML=`
      <span class="state-dot busy"></span>
      ${esc(window.PCCI18n.t("Preparant..."))}
    `;
  }

  if(content){
    content.innerHTML=`
      <div class="update-block">
        <div class="detail-label" data-i18n="Preparing update">Preparing update</div>
        <div class="update-loading">
          <span class="state-dot busy"></span>
          ${esc(window.PCCI18n.t("Executant comprovacions prèvies..."))}
        </div>
      </div>
    `;
  }

  try{
    const r=await fetch(
      `/api/update/preflight/${app.ct}/${encodeURIComponent(app.name)}`,
      {
        method:"POST",
        cache:"no-store"
      }
    );

    const result=await r.json();

    if(!r.ok || !result.ok || !result.preflight)
      throw new Error(
        result.error||"Preflight unavailable"
      );

    window.appUpdatePreflights=
      window.appUpdatePreflights||{};

    window.appUpdatePreflights[key]=result.preflight;

    if(
      result.assessment &&
      window.appUpdateAssessments
    ){
      window.appUpdateAssessments[key]=
        result.assessment;
    }

    if(
      appDetailMode!=="update" ||
      selectedApp!==key
    )return;

    renderAppUpdatePreflight(
      app,
      result.preflight
    );

  }catch(error){
    if(content){
      content.innerHTML=`
        <div class="update-block">
          <div class="detail-label" data-i18n="Preflight">Preflight</div>
          <div class="status ko">
            ✕ ${esc(window.PCCI18n.t("No s'han pogut executar les comprovacions"))}
          </div>
          <div class="muted">
            ${esc(pccDisplayMessage(error.message||String(error)))}
          </div>
        </div>
      `;
    }

    if(button){
      button.disabled=false;
      button.innerHTML=`
        <span class="action-icon">↑</span>
        ${esc(window.PCCI18n.t("Actualitzar"))}
      `;
    }
  }
}

function renderAppUpdatePreflight(app,preflight){
  const content=document.getElementById(
    "updatePanelContent"
  );
  if(!content)return;

  const rawChecks=Array.isArray(preflight.checks)
    ? preflight.checks
    : [];

  const checks=rawChecks.map(item=>{
    const rawStatus=String(item.status||"unknown").toLowerCase();

    const statusMap={
      ok:"pass",
      pass:"pass",
      warning:"warning",
      manual:"manual",
      blocked:"blocked",
      unknown:"unknown"
    };

    return {
      ...item,
      status:statusMap[rawStatus]||"unknown",
      title:item.title||item.label||item.code||item.id||"Check",
      message:item.message||item.detail||""
    };
  });

  const counts={
    pass:checks.filter(x=>x.status==="pass").length,
    warning:checks.filter(x=>x.status==="warning").length,
    manual:checks.filter(x=>x.status==="manual").length,
    blocked:checks.filter(x=>x.status==="blocked").length,
    unknown:checks.filter(x=>x.status==="unknown").length
  };

  const backendStatus=String(preflight.status||"").toUpperCase();
  const oldSummary=preflight.summary||{};

  const hasBlockers=
    counts.blocked>0 ||
    backendStatus==="BLOCKED" ||
    oldSummary.has_blockers===true;

  const hasManualActions=
    counts.manual>0 ||
    oldSummary.has_manual_actions===true;

  const hasUnknowns=
    counts.unknown>0 ||
    rawChecks.length===0 ||
    oldSummary.has_unknowns===true;

  const requiresConfirmation=
    counts.warning>0 ||
    oldSummary.requires_confirmation===true;

  const explicitlyReady=
    backendStatus==="READY" ||
    (
      !backendStatus &&
      oldSummary.can_continue===true
    );

  const canContinue=
    explicitlyReady &&
    !hasBlockers &&
    !hasManualActions &&
    !hasUnknowns;

  const summary={
    ...oldSummary,
    counts,
    has_blockers:hasBlockers,
    has_manual_actions:hasManualActions,
    has_unknowns:hasUnknowns,
    requires_confirmation:requiresConfirmation,
    can_continue:canContinue
  };

  preflight.summary=summary;

  const statusMeta={
    pass:{
      icon:"✓",
      label:"PASS",
      cls:"ok"
    },
    warning:{
      icon:"⚠",
      label:"WARNING",
      cls:"warn"
    },
    manual:{
      icon:"✋",
      label:"MANUAL",
      cls:"warn"
    },
    blocked:{
      icon:"✕",
      label:"BLOCKED",
      cls:"ko"
    },
    unknown:{
      icon:"?",
      label:"UNKNOWN",
      cls:"warn"
    }
  };

  const cards=checks.map(item=>{
    const meta=
      statusMeta[item.status]||
      statusMeta.unknown;

    return `
      <div class="preflight-check ${esc(item.status)}">
        <div class="preflight-check-head">
          <span class="preflight-check-icon ${meta.cls}">
            ${meta.icon}
          </span>

          <div class="preflight-check-title">
            <strong>${esc(pccDisplayMessage(item.title||item.code))}</strong>
            <span class="${meta.cls}">
              ${esc(window.PCCI18n.t(meta.label))}
            </span>
          </div>
        </div>

        ${
          item.message
            ? `
              <div class="preflight-check-message">
                ${esc(pccDisplayMessage(item.message))}
              </div>
            `
            : ""
        }

        ${
          item.source_url
            ? `
              <button type="button"
                      class="inline-link"
                      onclick="window.open('${esc(item.source_url)}','_blank','noopener')">
                ${esc(window.PCCI18n.t("Official / upstream information"))} ↗
              </button>
            `
            : ""
        }

        ${
          item.status==="manual"
            ? `
              <div class="preflight-verification">
                ${
                  item.verification==="automatic"
                    ? esc(window.PCCI18n.t("Automatic verification available"))
                    : item.verification==="manual_confirmation"
                      ? esc(window.PCCI18n.t("Manual confirmation required"))
                      : esc(window.PCCI18n.t("Cannot be automatically verified"))
                }
              </div>
            `
            : ""
        }
      </div>
    `;
  }).join("");

  let verdict;

  if(summary.has_blockers){
    verdict=`
      <div class="preflight-verdict blocked">
        <strong data-i18n="✕ Actualització bloquejada">✕ Actualització bloquejada</strong>
        <span>
          ${esc(window.PCCI18n.t("Hi ha comprovacions que impedeixen continuar."))}
        </span>
      </div>
    `;
  }else if(summary.has_manual_actions){
    verdict=`
      <div class="preflight-verdict manual">
        <strong data-i18n="✋ Acció manual necessària">✋ Acció manual necessària</strong>
        <span>
          ${esc(window.PCCI18n.t("Cal completar els passos manuals abans de continuar."))}
        </span>
      </div>
    `;
  }else if(summary.has_unknowns){
    verdict=`
      <div class="preflight-verdict unknown">
        <strong data-i18n="⚠ Preparat amb punts per revisar">⚠ Preparat amb punts per revisar</strong>
        <span>
          ${esc(window.PCCI18n.t("No hi ha cap bloqueig, però hi ha informació que no s'ha pogut verificar. Revisa-la abans de decidir si vols continuar."))}
        </span>
      </div>
    `;
  }else if(summary.requires_confirmation){
    verdict=`
      <div class="preflight-verdict warning">
        <strong data-i18n="⚠ Actualització amb advertiments">⚠ Actualització amb advertiments</strong>
        <span>
          ${esc(window.PCCI18n.t("Cal revisar i acceptar els advertiments abans de continuar."))}
        </span>
      </div>
    `;
  }else{
    verdict=`
      <div class="preflight-verdict ready">
        <strong data-i18n="✓ Preparat per actualitzar">✓ Preparat per actualitzar</strong>
        <span>
          ${esc(window.PCCI18n.t("Totes les comprovacions han finalitzat correctament."))}
        </span>
      </div>
    `;
  }

  content.innerHTML=`
    <div class="update-block">
      <div class="detail-label" data-i18n="Preflight">Preflight</div>

      <div class="preflight-summary">
        <div>
          <strong>${counts.pass||0}</strong>
          <span data-i18n="Pass">Pass</span>
        </div>
        <div>
          <strong>${counts.warning||0}</strong>
          <span data-i18n="Warnings">Warnings</span>
        </div>
        <div>
          <strong>${counts.manual||0}</strong>
          <span data-i18n="Manual">Manual</span>
        </div>
        <div>
          <strong>${counts.blocked||0}</strong>
          <span data-i18n="Blocked">Blocked</span>
        </div>
        <div>
          <strong>${counts.unknown||0}</strong>
          <span data-i18n="Unknown">Unknown</span>
        </div>
      </div>
    </div>

    <div class="update-block">
      <div class="detail-label" data-i18n="Checks">Checks</div>
      <div class="preflight-checks">
        ${cards}
      </div>
    </div>

    <div class="update-block">
      ${verdict}
    </div>

    <div class="update-block">
      <div class="detail-label" data-i18n="Execution">Execution</div>

      ${
        summary.can_continue
          ? `
            <div class="prepare-intro">
              <div class="muted">
                ${esc(window.PCCI18n.t("No hi ha cap bloqueig ni acció manual pendent. Pots continuar amb la preparació de l'actualització."))}
              </div>

              <button type="button"
                      class="btn update-action"
                      onclick="startUpdatePrepare('${esc(`${app.ct}:${app.name}`)}')">
                <span class="action-icon">→</span>
                ${esc(window.PCCI18n.t("Continuar"))}
              </button>
            </div>
          `
          : `
            <div class="muted">
              ${esc(window.PCCI18n.t("No s'ha fet cap canvi al sistema. Cal resoldre els punts anteriors abans de poder actualitzar."))}
            </div>
          `
      }
    </div>
  `;

  const button=document.getElementById(
    "runUpdatePreflight"
  );

  if(button){
    button.disabled=false;
    button.innerHTML=`
      <span class="action-icon">↻</span>
      ${esc(window.PCCI18n.t("Tornar a comprovar"))}
    `;
  }
}

async function startDockerComposePrepare(key,app){
  const content=document.getElementById(
    "updatePanelContent"
  );
  if(!content)return;

  content.innerHTML=`
    <div class="update-block">
      <div class="detail-label" data-i18n="Prepare Update">Prepare Update</div>
      <div class="preflight-verdict warning">
        <strong data-i18n="Preparant protecció">Preparant protecció</strong>
        <span>
          Creant un backup natiu verificat abans
          de l'actualització.
        </span>
      </div>
    </div>

    <div class="update-block">
      <div class="detail-label" data-i18n="Protection plan">Protection plan</div>
      <div class="preflight-checks">

        <div class="preflight-check unknown"
             id="providerProtectionCheck">
          <div class="preflight-check-head">
            <span class="preflight-check-icon warn">○</span>
            <div class="preflight-check-title">
              <strong data-i18n="Radarr native backup">Radarr native backup</strong>
              <span class="warn" data-i18n="CREATING">CREATING</span>
            </div>
          </div>
          <div class="preflight-check-message">
            Creant backup...
            <span id="providerBackupElapsed">0 s</span>
          </div>
        </div>

        <div class="preflight-check unknown"
             id="composeProtectionCheck">
          <div class="preflight-check-head">
            <span class="preflight-check-icon warn">○</span>
            <div class="preflight-check-title">
              <strong data-i18n="Compose definition">Compose definition</strong>
              <span class="warn" data-i18n="WAITING">WAITING</span>
            </div>
          </div>
          <div class="preflight-check-message">
            Esperant el backup natiu.
          </div>
        </div>

        <div class="preflight-check unknown"
             id="finalProtectionCheck">
          <div class="preflight-check-head">
            <span class="preflight-check-icon warn">○</span>
            <div class="preflight-check-title">
              <strong data-i18n="Final validation">Final validation</strong>
              <span class="warn" data-i18n="PENDING">PENDING</span>
            </div>
          </div>
          <div class="preflight-check-message">
            Esperant les proteccions prèvies.
          </div>
        </div>

      </div>
    </div>
  `;

  let timer=null;
  const started=Date.now();

  try{
    timer=setInterval(()=>{
      const el=document.getElementById(
        "providerBackupElapsed"
      );
      if(el){
        el.textContent=
          `${Math.floor((Date.now()-started)/1000)} s`;
      }
    },1000);

    const sessionResponse=await fetch(
      "/api/update/prepare-session",
      {method:"POST"}
    );
    const sessionResult=await sessionResponse.json();

    if(!sessionResponse.ok || !sessionResult.ok){
      throw new Error(
        sessionResult.error ||
        "Prepare session creation failed"
      );
    }

    const sessionId=sessionResult.session_id;

    const prepareResponse=await fetch(
      "/api/update/docker-compose/prepare?session_id="
        + encodeURIComponent(sessionId)
        + "&app_key="
        + encodeURIComponent(key),
      {method:"POST"}
    );

    const result=await prepareResponse.json();

    clearInterval(timer);
    timer=null;

    if(!prepareResponse.ok || !result.ok){
      throw new Error(
        result.error || "Provider protection failed"
      );
    }

    const sessionResponse2=await fetch(
      "/api/update/prepare-session/"
        + encodeURIComponent(sessionId),
      {cache:"no-store"}
    );
    const sessionResult2=await sessionResponse2.json();
    const session=sessionResult2.session||{};
    const protection=session.provider_protection||{};

    if(
      !sessionResponse2.ok ||
      !sessionResult2.ok ||
      session.status!=="ready" ||
      session.protection_policy!=="provider-only" ||
      protection.verified!==true ||
      protection.app!=="radarr"
    ){
      throw new Error(
        "Backend did not validate the Prepare Session"
      );
    }

    const providerCheck=document.getElementById(
      "providerProtectionCheck"
    );
    if(providerCheck){
      providerCheck.className="preflight-check ready";
      providerCheck.innerHTML=`
        <div class="preflight-check-head">
          <span class="preflight-check-icon ok">✓</span>
          <div class="preflight-check-title">
            <strong data-i18n="Radarr native backup">Radarr native backup</strong>
            <span class="ok" data-i18n="VERIFIED">VERIFIED</span>
          </div>
        </div>
        <div class="preflight-check-message">
          ${(Number(protection.size||0)/1024/1024).toFixed(1)} MiB ·
          ZIP verificat.
        </div>
      `;
    }

    const composeCheck=document.getElementById(
      "composeProtectionCheck"
    );
    if(composeCheck){
      composeCheck.className="preflight-check ready";
      composeCheck.innerHTML=`
        <div class="preflight-check-head">
          <span class="preflight-check-icon ok">✓</span>
          <div class="preflight-check-title">
            <strong data-i18n="Compose definition">Compose definition</strong>
            <span class="ok" data-i18n="VERIFIED">VERIFIED</span>
          </div>
        </div>
        <div class="preflight-check-message">
          Definició Docker Compose preservada i validada.
        </div>
      `;
    }

    const finalCheck=document.getElementById(
      "finalProtectionCheck"
    );
    if(finalCheck){
      finalCheck.className="preflight-check ready";
      finalCheck.innerHTML=`
        <div class="preflight-check-head">
          <span class="preflight-check-icon ok">✓</span>
          <div class="preflight-check-title">
            <strong data-i18n="Final validation">Final validation</strong>
            <span class="ok" data-i18n="READY">READY</span>
          </div>
        </div>
        <div class="preflight-check-message">
          Protecció específica de Radarr verificada.
          No és necessari protegir tot CT${Number(app.ct)}.
        </div>
      `;
    }

    content.insertAdjacentHTML(
      "beforeend",
      `
        <div class="update-block">
          <div class="preflight-verdict ready">
            <strong data-i18n="Preparació completada">Preparació completada</strong>
            <span>
              Radarr està protegit per a aquesta actualització.
              Encara no s'ha executat cap actualització.
            </span>
          </div>

          <div style="margin-top:16px">
            <button
              class="primary-btn"
              onclick="executePreparedRadarrUpdate('${sessionId}','${esc(key)}')">
              Update Radarr · 6.4.1.10545 → 6.4.4.10685
            </button>
          </div>
        </div>
      `
    );

  }catch(error){
    if(timer)clearInterval(timer);

    const providerCheck=document.getElementById(
      "providerProtectionCheck"
    );

    if(providerCheck){
      providerCheck.className="preflight-check blocked";
      providerCheck.innerHTML=`
        <div class="preflight-check-head">
          <span class="preflight-check-icon bad">×</span>
          <div class="preflight-check-title">
            <strong data-i18n="Protection">Protection</strong>
            <span class="bad" data-i18n="FAILED">FAILED</span>
          </div>
        </div>
        <div class="preflight-check-message">
          ${esc(pccDisplayMessage(String(error.message||error)))}
        </div>
      `;
    }
  }
}

async function executePreparedRadarrUpdate(sessionId,key){
  const confirmed=await showConfirm({
    title:window.PCCI18n.t("Actualitzar Radarr"),
    text:window.PCCI18n.t("El backup natiu i el Docker Compose estan verificats. L'actualització recrearà només el contenidor de Radarr."),
    target:"6.4.1.10545 → 6.4.4.10685 · CT112",
    icon:"↻",
    confirmText:"Actualitzar"
  });

  if(!confirmed)return;

  let content=document.getElementById("updatePanelContent");
  if(!content)return;

  const action=content.querySelector(".update-final-action");
  if(action){
    action.innerHTML=`
      <div class="preflight-verdict warning">
        <strong data-i18n="Actualitzant Radarr…">Actualitzant Radarr…</strong>
        <span>
          Descarregant la nova imatge, recreant només Radarr
          i validant la versió final. No tanquis aquest panell.
        </span>
      </div>
    `;
  }else{
    content.insertAdjacentHTML(
      "beforeend",
      `
        <div class="update-block" id="radarrUpdateExecution">
          <div class="preflight-verdict warning">
            <strong data-i18n="Actualitzant Radarr…">Actualitzant Radarr…</strong>
            <span>
              Descarregant la nova imatge, recreant només Radarr
              i validant la versió final. No tanquis aquest panell.
            </span>
          </div>
        </div>
      `
    );
  }

  try{
    const response=await fetch(
      "/api/update/docker-compose/execute?session_id="
        + encodeURIComponent(sessionId)
        + "&app_key="
        + encodeURIComponent(key),
      {method:"POST"}
    );

    const result=await response.json();

    if(!response.ok || !result.ok){
      throw new Error(
        result.error || "Radarr update failed"
      );
    }

    content=document.getElementById("updatePanelContent");
    if(!content)return;

    const target=
      content.querySelector(".update-final-action")
      || document.getElementById("radarrUpdateExecution");

    if(target){
      target.innerHTML=`
        <div class="preflight-verdict ready">
          <strong data-i18n="Actualització completada">Actualització completada</strong>
          <span>
            Radarr ${esc(result.before)}
            → ${esc(result.after)} · VERIFIED
          </span>
        </div>
      `;
    }

    if(typeof loadApps==="function"){
      await loadApps();
    }

  }catch(error){
    content=document.getElementById("updatePanelContent");
    if(!content)return;

    const target=
      content.querySelector(".update-final-action")
      || document.getElementById("radarrUpdateExecution");

    if(target){
      target.innerHTML=`
        <div class="preflight-verdict blocked">
          <strong data-i18n="Actualització fallida">Actualització fallida</strong>
          <span>
            ${esc(pccDisplayMessage(String(error.message||error)))}
          </span>
        </div>
      `;
    }
  }
}

async function startUpdatePrepare(key){
  const data=window.currentAppsData;
  if(!data)return;

  const app=data.apps.find(
    a=>`${a.ct}:${a.name}`===key
  );
  if(!app)return;

  const preflight=
    (window.appUpdatePreflights||{})[key];

  if(!preflight || !preflight.summary?.can_continue){
    return;
  }

  const content=document.getElementById(
    "updatePanelContent"
  );
  if(!content)return;

  const assessment=
    (window.appUpdateAssessments||{})[key]||{};

  content.innerHTML=`
    <div class="update-block">
      <div class="detail-label" data-i18n="Prepare Update">Prepare Update</div>
      <div class="preflight-verdict warning">
        <strong data-i18n="Preparant protecció…">Preparant protecció…</strong>
        <span>
          Executant el pla de protecció requerit abans
          de l'actualització.
        </span>
      </div>
    </div>
  `;

  try{
    const sessionResponse=await fetch(
      "/api/update/prepare-session"
        + "?ct=" + encodeURIComponent(app.ct)
        + "&name=" + encodeURIComponent(app.name),
      {method:"POST"}
    );
    const sessionResult=await sessionResponse.json();

    if(
      !sessionResponse.ok ||
      !sessionResult.ok ||
      !sessionResult.session_id
    ){
      throw new Error(
        sessionResult.error ||
        "No s'ha pogut crear la sessió d'actualització"
      );
    }

    const sessionId=sessionResult.session_id;

    const prepareResponse=await fetch(
      "/api/update/prepare/"
        + encodeURIComponent(sessionId),
      {method:"POST"}
    );
    const prepareResult=await prepareResponse.json();

    if(!prepareResponse.ok || !prepareResult.ok){
      throw new Error(
        prepareResult.error ||
        "No s'ha pogut preparar l'actualització"
      );
    }

    content.innerHTML=`
      <div class="update-block">
        <div class="detail-label" data-i18n="Prepare Update">Prepare Update</div>
        <div class="preflight-verdict ready">
          <strong data-i18n="✓ Preparació completada">✓ Preparació completada</strong>
          <span>
            Les proteccions requerides han estat creades
            i verificades correctament.
          </span>
        </div>
      </div>

      <div class="update-block update-final-action">
        <div class="detail-label" data-i18n="Execution">Execution</div>
        <div class="prepare-intro">
          <div class="muted">
            ${esc(assessment.installed||"")}
            ${assessment.latest ? " → "+esc(assessment.latest) : ""}
          </div>

          <button type="button"
                  class="primary-btn"
                  onclick="executeGenericPreparedUpdate('${esc(sessionId)}','${esc(key)}')">
            Actualitzar
          </button>
        </div>
      </div>
    `;

  }catch(error){
    content.innerHTML=`
      <div class="update-block">
        <div class="detail-label" data-i18n="Prepare Update">Prepare Update</div>
        <div class="preflight-verdict blocked">
          <strong data-i18n="✕ Preparació fallida">✕ Preparació fallida</strong>
          <span>${esc(pccDisplayMessage(String(error.message||error)))}</span>
        </div>
      </div>
    `;
  }
}

function updateProgressLabel(type){
  const labels={
    compose_image_tag:"Actualitzant definició Docker Compose",
    compose_pull:"Descarregant nova imatge",
    compose_up:"Recreant contenidor",
    container_running:"Comprovant execució del contenidor",
    version_match:"Validant versió final"
  };
  return labels[type]||String(type||"Pas d'actualització")
    .replaceAll("_"," ");
}

function renderGenericUpdateProgress(execution,appName){
  const content=document.getElementById("updatePanelContent");
  if(!content)return;

  const steps=Array.isArray(execution?.steps)
    ? execution.steps
    : [];

  const cards=steps.map(step=>{
    const status=String(step.status||"pending").toLowerCase();

    const meta=
      status==="completed"
        ? {icon:"✓",cls:"ready",state:"ok",label:"COMPLETAT"}
        : status==="running"
          ? {icon:"●",cls:"unknown",state:"warn",label:"EN CURS"}
          : status==="failed"
            ? {icon:"✕",cls:"blocked",state:"bad",label:"ERROR"}
            : {icon:"○",cls:"unknown",state:"warn",label:"PENDENT"};

    return `
      <div class="preflight-check ${meta.cls}">
        <div class="preflight-check-head">
          <span class="preflight-check-icon ${meta.state}">
            ${meta.icon}
          </span>
          <div class="preflight-check-title">
            <strong>${esc(updateProgressLabel(step.type))}</strong>
            <span class="${meta.state}">${meta.label}</span>
          </div>
        </div>
      </div>
    `;
  }).join("");

  content.innerHTML=`
    <div class="update-block">
      <div class="detail-label">Actualitzant ${esc(appName)}…</div>
      <div class="preflight-verdict warning">
        <strong data-i18n="Actualització en curs">Actualització en curs</strong>
        <span>
          El progrés correspon als passos reals executats
          pel motor d'actualització.
        </span>
      </div>
    </div>

    <div class="update-block">
      <div class="detail-label" data-i18n="Progress">Progress</div>
      <div class="preflight-checks">
        ${
          cards || `
            <div class="update-loading">
              <span class="state-dot busy"></span>
              Inicialitzant actualització…
            </div>
          `
        }
      </div>
    </div>
  `;
}

async function pollGenericUpdateProgress(sessionId,appName){
  try{
    const response=await fetch(
      "/api/update/progress/"+encodeURIComponent(sessionId),
      {cache:"no-store"}
    );

    const result=await response.json();

    if(response.ok && result.ok && result.execution){
      renderGenericUpdateProgress(
        result.execution,
        appName
      );
    }
  }catch(error){
    console.warn("Update progress unavailable",error);
  }
}

async function executeGenericPreparedUpdate(sessionId,key){
  const data=window.currentAppsData;
  if(!data)return;

  const app=data.apps.find(
    a=>`${a.ct}:${a.name}`===key
  );
  if(!app)return;

  const assessment=
    (window.appUpdateAssessments||{})[key]||{};

  const confirmed=await showConfirm({
    title:window.PCCI18n.t("Actualitzar")+" "+app.name,
    text:window.PCCI18n.t("La protecció prèvia està verificada. S'executarà l'actualització i es validarà el resultat."),
    target:
      (assessment.installed||"?")
      +" → "
      +(assessment.latest||"?")
      +" · CT"+app.ct,
    icon:"↻",
    confirmText:"Actualitzar"
  });

  if(!confirmed)return;

  const content=document.getElementById(
    "updatePanelContent"
  );
  if(!content)return;

  const action=content.querySelector(
    ".update-final-action"
  );

  if(action){
    action.innerHTML=`
      <div class="preflight-verdict warning">
        <strong>Actualitzant ${esc(app.name)}…</strong>
        <span>
          Executant i validant l'actualització.
          No tanquis aquest panell.
        </span>
      </div>
    `;
  }

  try{
    let progressTimer=setInterval(
      ()=>pollGenericUpdateProgress(sessionId,app.name),
      1000
    );

    await pollGenericUpdateProgress(
      sessionId,
      app.name
    );

    let response;
    let result;

    try{
      response=await fetch(
        "/api/update/execute/"
          + encodeURIComponent(sessionId),
        {method:"POST"}
      );
      result=await response.json();
    }finally{
      clearInterval(progressTimer);
      await pollGenericUpdateProgress(
        sessionId,
        app.name
      );
    }

    if(!response.ok || !result.ok){
      throw new Error(
        result.error ||
        "L'actualització ha fallat"
      );
    }

    if(typeof loadApps==="function"){
      await loadApps();
    }

    const assessmentResponse=await fetch(
      `/api/apps/${app.ct}/${encodeURIComponent(app.name)}/update-assessment`,
      {cache:"no-store"}
    );
    const assessmentResult=
      await assessmentResponse.json();

    if(
      assessmentResponse.ok &&
      assessmentResult.ok &&
      assessmentResult.assessment
    ){
      window.appUpdateAssessments=
        window.appUpdateAssessments||{};
      window.appUpdateAssessments[key]=
        assessmentResult.assessment;
    }

    const finalAssessment=
      (window.appUpdateAssessments||{})[key]||{};

    const currentContent=document.getElementById(
      "updatePanelContent"
    );
    if(!currentContent)return;

    currentContent.innerHTML=`
      <div class="update-block">
        <div class="detail-label" data-i18n="Update">Update</div>
        <div class="preflight-verdict ready">
          <strong data-i18n="✓ Actualització completada">✓ Actualització completada</strong>
          <span>
            ${esc(app.name)}
            ${esc(finalAssessment.installed||assessment.latest||"")}
            · VERIFIED
          </span>
        </div>
      </div>
    `;

  }catch(error){
    const currentContent=document.getElementById(
      "updatePanelContent"
    );
    if(!currentContent)return;

    currentContent.innerHTML=`
      <div class="update-block">
        <div class="detail-label" data-i18n="Update">Update</div>
        <div class="preflight-verdict blocked">
          <strong data-i18n="✕ Actualització fallida">✕ Actualització fallida</strong>
          <span>${esc(pccDisplayMessage(String(error.message||error)))}</span>
        </div>
      </div>
    `;
  }
}

async function executePreparedImmichUpdate(sessionId){
  const confirmed=await showConfirm({
    title:window.PCCI18n.t("Actualitzar Immich"),
    text:
      window.PCCI18n.t("Actualitzar Immich de v3.1.0 a v3.2.2? La protecció prèvia està verificada. Aquesta acció modificarà i reiniciarà Immich."),
    confirmText:"Actualitzar"
  });

  if(!confirmed)return;

  const content=document.getElementById(
    "updatePanelContent"
  );

  if(!content)return;

  content.innerHTML=`
    <div class="update-block">
      <div class="detail-label" data-i18n="Immich Update">Immich Update</div>

      <div class="preflight-verdict warning">
        <strong data-i18n="Actualitzant a v3.2.2">Actualitzant a v3.2.2</strong>
        <span>
          Descarregant imatges, recreant contenidors
          i validant el resultat.
        </span>
      </div>
    </div>
  `;

  try{
    const response=await fetch(
      "/api/update/immich/execute?session_id="
        + encodeURIComponent(sessionId)
        + "&target_version="
        + encodeURIComponent("v3.2.2"),
      {method:"POST"}
    );

    const result=await response.json();

    if(!response.ok || !result.ok){
      throw new Error(
        result.error || "Immich update failed"
      );
    }

    const r=result.result||{};

    content.innerHTML=`
      <div class="update-block">
        <div class="detail-label" data-i18n="Immich Update">Immich Update</div>

        <div class="preflight-verdict ready">
          <strong data-i18n="Update completed">Update completed</strong>
          <span>
            Immich ${esc(r.from_version||"v3.1.0")}
            → ${esc(r.to_version||"v3.2.2")}
          </span>
        </div>
      </div>

      <div class="update-block">
        <div class="preflight-check ready">
          <div class="preflight-check-head">
            <span class="preflight-check-icon ok">✓</span>
            <div class="preflight-check-title">
              <strong data-i18n="Post-update validation">Post-update validation</strong>
              <span class="ok" data-i18n="VERIFIED">VERIFIED</span>
            </div>
          </div>
          <div class="preflight-check-message">
            Server i Machine Learning executant
            ${esc(r.to_version||"v3.2.2")}.
          </div>
        </div>
      </div>
    `;

    try{
      const appResponse=await fetch(
        "/api/apps/113/immich",
        {cache:"no-store"}
      );

      const app=await appResponse.json();

      if(appResponse.ok && app.ok!==false){
        const index=window.currentAppsData?.apps?.findIndex(
          a=>Number(a.ct)===113 && a.name==="immich"
        );

        if(index>=0){
          window.currentAppsData.apps[index]=app;
        }

        const assessmentResponse=await fetch(
          "/api/apps/113/immich/update-assessment",
          {cache:"no-store"}
        );

        const assessment=await assessmentResponse.json();

        if(
          assessmentResponse.ok &&
          assessment.ok &&
          assessment.assessment
        ){
          window.appUpdateAssessments["113:immich"]=
            assessment.assessment;
        }

        renderAppsTable();
      }
    }catch(refreshError){
      console.warn(
        "Post-update Apps refresh unavailable",
        refreshError
      );
    }

  }catch(error){
    content.innerHTML=`
      <div class="update-block">
        <div class="preflight-verdict blocked">
          <strong data-i18n="Update failed">Update failed</strong>
          <span>${esc(pccDisplayMessage(String(error.message||error)))}</span>
        </div>
      </div>

      <div class="update-block">
        <div class="preflight-check warning">
          <div class="preflight-check-head">
            <span class="preflight-check-icon warn">!</span>
            <div class="preflight-check-title">
              <strong data-i18n="Rollback protection">Rollback protection</strong>
              <span class="warn" data-i18n="AVAILABLE">AVAILABLE</span>
            </div>
          </div>
          <div class="preflight-check-message">
            No s'ha executat cap rollback automàtic.
            La protecció prèvia continua disponible.
          </div>
        </div>
      </div>
    `;
  }
}


function renderUpdatePanelContent(a){
  const issues=a.known_issues||[];
  const path=a.path||[];
  const rules=a.official_rules||[];
  const tn=a.truenas||{};

  const directLabel=
    a.direct_upgrade===true
      ? "Verified"
      : a.direct_upgrade===false
        ? "Intermediate version required"
        : "Not verified";

  const directClass=a.direct_upgrade===true ? "ok" : "warn";

  const signalLabel=s=>{
    if(s==="database")return "Database";
    if(s==="migration")return "Migration";
    if(s==="breaking")return "Breaking";
    if(s==="deprecated")return "Deprecated";
    return s;
  };

  return `
    <div class="update-block">
      <div class="detail-label" data-i18n="Version">Version</div>

      <div class="update-version-grid">
        <div>
          <span data-i18n="Installed">Installed</span>
          <strong>${esc(a.installed||"—")}</strong>
        </div>
        <div class="update-arrow">→</div>
        <div>
          <span data-i18n="Available">Available</span>
          <strong>${esc(a.latest||"—")}</strong>
        </div>
      </div>

      <div class="info-row">
        <span data-i18n="Direct upgrade">Direct upgrade</span>
        <span class="${directClass}">${esc(window.PCCI18n.t(directLabel))}</span>
      </div>
    </div>

    <div class="update-block">
      <div class="detail-label" data-i18n="Upgrade path">Upgrade path</div>

      <div class="upgrade-path">
        <div class="upgrade-path-version installed">
          <strong>${esc(a.installed||"—")}</strong>
          <span data-i18n="Installed">Installed</span>
        </div>

        ${path.map(release=>`
          <div class="upgrade-path-arrow">→</div>
          <div class="upgrade-path-version ${
            release.version===a.latest ? "latest" : ""
          }">
            <strong>${esc(release.version)}</strong>

            <div class="release-signals">
              ${(release.signals||[]).map(signal=>`
                <span class="release-signal warn">
                  ${esc(window.PCCI18n.t(signalLabel(signal)))}
                </span>
              `).join("")}

              ${
                !(release.signals||[]).length
                  ? `<span class="release-signal muted" data-i18n="Patch">Patch</span>`
                  : ""
              }
            </div>
          </div>
        `).join("")}
      </div>
    </div>

    ${
      issues.length
        ? `
          <div class="update-block">
            <div class="detail-label" data-i18n="Critical / Known issues">Critical / Known issues</div>

            <div class="known-issues-list">
              ${issues.map(issue=>`
                <button type="button"
                        class="known-issue-card"
                        ${issue.url
                          ? `onclick="window.open('${esc(issue.url)}','_blank','noopener')"`
                          : "disabled"
                        }>
                  <div class="known-issue-top">
                    <span class="known-issue-icon">⚠</span>

                    <strong>
                      #${esc(issue.number)} ·
                      ${esc(window.PCCI18n.t(issue.state==="open"?"OPEN":issue.state))}
                    </strong>

                    ${
                      issue.relevance==="exact_upgrade_match"
                        ? `<span class="issue-match" data-i18n="Exact upgrade match">Exact upgrade match</span>`
                        : ""
                    }
                  </div>

                  <div class="known-issue-title">
                    ${esc(issue.title||window.PCCI18n.t("Known issue"))}
                  </div>

                  ${
                    issue.url
                      ? `<div class="known-issue-link">
                           ${esc(window.PCCI18n.t("Open upstream issue"))} ↗
                         </div>`
                      : ""
                  }
                </button>
              `).join("")}
            </div>
          </div>
        `
        : ""
    }

    <div class="update-block">
      <div class="detail-label" data-i18n="Release notes">Release notes</div>

      <div class="release-list">
        ${path.map(release=>`
          <details class="release-item">
            <summary>
              <div class="release-summary-main">
                <strong>${esc(release.version)}</strong>
                <span>${
                  (release.signals||[]).length
                    ? release.signals.map(signalLabel).map(x=>esc(window.PCCI18n.t(x))).join(" · ")
                    : esc(window.PCCI18n.t("Patch release"))
                }</span>
              </div>
              <span class="release-expand">›</span>
            </summary>

            <div class="release-detail">
              ${
                release.notes
                  ? `<div class="release-notes-text">${esc(release.notes)}</div>`
                  : `<div class="muted" data-i18n="No release-note text available.">No release-note text available.</div>`
              }

              ${
                release.url
                  ? `
                    <button type="button"
                            class="inline-link"
                            onclick="window.open('${esc(release.url)}','_blank','noopener')">
                      ${esc(window.PCCI18n.t("Official release {version}",{version:release.version}))} ↗
                    </button>
                  `
                  : ""
              }
            </div>
          </details>
        `).join("")}
      </div>
    </div>

    <div class="update-block">
      <div class="detail-label" data-i18n="Validation">Validation</div>

      <div class="info-row">
        <span data-i18n="TrueNAS catalog">TrueNAS catalog</span>
        <span class="${tn.supported && tn.healthy ? "ok":"warn"}">
          ${
            tn.app_version
              ? `${esc(tn.app_version)} · ${esc(window.PCCI18n.t(tn.supported?"Supported":"Unsupported"))} · ${esc(window.PCCI18n.t(tn.healthy?"Healthy":"Review"))}`
              : "—"
          }
        </span>
      </div>

      <div class="info-row">
        <span data-i18n="TrueNAS package">TrueNAS package</span>
        <span>${esc(tn.package_version||"—")}</span>
      </div>

      <div class="info-row">
        <span data-i18n="Official blocking rules">Official blocking rules</span>
        <span class="${rules.length?"warn":"ok"}">
          ${esc(window.PCCI18n.t(rules.length?"{count} detected":"None detected",{count:rules.length}))}
        </span>
      </div>

      <div class="info-row">
        <span data-i18n="Upgrade path">Upgrade path</span>
        <span class="${directClass}">${esc(window.PCCI18n.t(directLabel))}</span>
      </div>
    </div>
  `;
}


function normalizedAppIdentity(value){
  return String(value||"")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g,"");
}

function findDiscoverAppForInstalled(app){
  const data=window.discoverCatalogData;
  if(!data || !app)return null;

  const identity=appCatalogIdentity(app);

  const candidates=[
    app.name,
    identity.name,
    identity.title
  ]
    .map(normalizedAppIdentity)
    .filter(Boolean);

  return data.apps.find(item=>{
    const values=[
      item.id,
      item.name,
      item.catalog_name,
      item.title
    ]
      .map(normalizedAppIdentity)
      .filter(Boolean);

    return candidates.some(candidate=>values.includes(candidate));
  })||null;
}

async function openInstalledApp(ct,name){
  currentPage="apps";
  appsView="installed";
  appSearch="";

  document.querySelectorAll("nav button").forEach(button=>{
    button.classList.toggle("active",button.dataset.page==="apps");
  });

  await loadApps();

  const key=`${Number(ct)}:${name}`;
  const app=window.currentAppsData?.apps?.find(
    x=>Number(x.ct)===Number(ct) && x.name===name
  );

  if(!app)return;

  selectedApp=key;
  renderAppsTable();
  selectApp(key);

  document.querySelector(
    `.app-table tbody tr[data-key="${CSS.escape(key)}"]`
  )?.scrollIntoView({
    behavior:"smooth",
    block:"nearest"
  });
}

async function ensureDiscoverCatalog(){
  if(window.discoverCatalogData)return window.discoverCatalogData;

  const [response]=await Promise.all([
    fetch("/api/catalog/apps",{cache:"no-store"}),
    fetchAppsData()
  ]);

  const data=await response.json();

  if(!response.ok || !data.ok)
    throw new Error(data.error||`HTTP ${response.status}`);

  window.discoverCatalogData=data;
  buildGlobalAppSearchIndex();

  return data;
}

function installedAppHasDiscoverSheet(app){
  return !!findDiscoverAppForInstalled(app);
}

async function openDiscoverAppForInstalled(ct,name,origin="installed"){
  let installedApp=(window.currentAppsData?.apps||[]).find(
    x=>Number(x.ct)===Number(ct) && x.name===name
  );

  if(!installedApp){
    await fetchAppsData();
    installedApp=(window.currentAppsData?.apps||[]).find(
      x=>Number(x.ct)===Number(ct) && x.name===name
    );
  }

  if(!installedApp)return;

  await ensureDiscoverCatalog();

  const discoverApp=findDiscoverAppForInstalled(installedApp);
  if(!discoverApp)return;

  discoverDetailOrigin={
    type:origin,
    ct:Number(ct),
    name:name,
    resourceId:selectedResource||null
  };

  currentPage="apps";
  appsView="discover";
  selectedDiscoverApp=discoverApp.id;

  document.querySelectorAll("nav button").forEach(button=>{
    button.classList.toggle("active",button.dataset.page==="apps");
  });

  await loadDiscoverApps(discoverApp.id);
}

async function loadDiscoverUpdateAssessment(ct,name){
  const key=`${Number(ct)}:${name}`;

  try{
    const response=await fetch(
      `/api/apps/${Number(ct)}/${encodeURIComponent(name)}/update-assessment`,
      {cache:"no-store"}
    );

    const data=await response.json();

    if(
      !response.ok ||
      !data.ok ||
      !data.supported ||
      !data.assessment
    ) return;

    window.appUpdateAssessments=
      window.appUpdateAssessments||{};

    window.appUpdateAssessments[key]=data.assessment;

    if(
      currentPage==="apps" &&
      appsView==="discover" &&
      selectedDiscoverApp
    ){
      renderDiscoverDetail();
    }
  }catch(error){
    console.warn("Discover update assessment unavailable",error);
  }
}

async function openDiscoverAppUpdate(ct,name){
  const key=`${Number(ct)}:${name}`;

  currentPage="apps";
  appsView="installed";

  document.querySelectorAll("nav button").forEach(button=>{
    button.classList.toggle("active",button.dataset.page==="apps");
  });

  await loadApps();

  selectedApp=key;
  renderAppsTable();
  openAppUpdate(key);
}

function selectApp(key){
  selectedApp=key;
  appDetailMode="normal";
  document.querySelectorAll(".app-table tbody tr").forEach(row=>{
    row.classList.toggle("selected",row.dataset.key===key);
  });

  const data=window.currentAppsData;
  if(!data)return;
  const app=data.apps.find(a=>`${a.ct}:${a.name}`===key);
  renderAppDetail(app,data.hosts);
}

function filterApps(){
  appSearch=document.getElementById("appSearch")?.value||"";
  renderAppsTable();
}

function renderAppsTable(){
  if(window.currentAppsData?.apps){
    window.currentAppsData.apps.sort((a,b)=>
      a.name.localeCompare(b.name,undefined,{
        sensitivity:"base",
        numeric:true
      })
    );
  }
  const data=window.currentAppsData;
  if(!data)return;

  const q=appSearch.trim().toLowerCase();
  const hostFilters=normalizedAppHostFilters(data);
  const apps=data.apps.filter(a=>{
    if(hostFilters.size && !hostFilters.has(Number(a.ct)))return false;
    if(!q)return true;
    return `${a.name} ${a.host} ${a.ct} ${(a.components||[]).map(c=>c.service+" "+c.image).join(" ")}`
      .toLowerCase().includes(q);
  });
  updateInstalledAppsSummary(apps,data);

  const tbody=document.getElementById("appsBody");
  if(!tbody)return;

  if(selectedApp && !apps.some(a=>`${a.ct}:${a.name}`===selectedApp)){
    selectedApp=apps.length?`${apps[0].ct}:${apps[0].name}`:null;
    appDetailMode="normal";
  }

  tbody.innerHTML=apps.map(a=>{
    const key=`${a.ct}:${a.name}`;
    const host=data.hosts?.[String(a.ct)] || data.hosts?.[a.ct];
    const offline=host && !host.online;
    const cpu=Number(a.cpu||0);
    const memory=Number(a.memory||0);

    return `
      <tr data-key="${esc(key)}"
          class="${selectedApp===key?"selected":""}"
          onclick="selectApp('${esc(key)}')">
        <td>
          <div class="app-identity">
            <img class="app-icon"
                 src="${appIcon(a)}"
                 alt=""
                 onerror="this.src='/static/icons/app.svg'">
            <div>
              <div class="app-name">${esc(appCatalogIdentity(a).title)}</div>
              <div class="app-sub">${esc(window.PCCI18n.t(a.components?.length===1?"{count} component":"{count} components",{count:a.components?.length||0}))}</div>
            </div>
          </div>
        </td>
        <td>
          ${(()=>{
            const action=(window.appActions||{})[key];

            if(action==="restarting")
              return '<span class="state-dot busy"></span><span class="busy-text" data-i18n="restarting">restarting</span>';

            if(action==="starting")
              return '<span class="state-dot busy"></span><span class="busy-text" data-i18n="starting">starting</span>';

            if(action==="stopping")
              return '<span class="state-dot busy"></span><span class="busy-text" data-i18n="stopping">stopping</span>';

            if(action==="failed")
              return '<span class="state-dot"></span><span class="ko" data-i18n="problem">problem</span>';

            const h=getAppHealth(a);

            if(offline)
              return '<span class="state-dot warn"></span><span class="warn" data-i18n="stale">stale</span>';

            if(h.status==="stopped")
              return '<span class="state-dot stopped"></span><span class="stopped-text" data-i18n="stopped">stopped</span>';

            if(h.status==="healthy")
              return '<span class="state-dot ok"></span><span class="ok" data-i18n="healthy">healthy</span>';

            if(h.status==="running")
              return '<span class="state-dot ok"></span><span class="ok" data-i18n="running">running</span>';

            if(h.status==="starting")
              return '<span class="state-dot warn"></span><span class="warn" data-i18n="starting">starting</span>';

            if(h.status==="degraded")
              return '<span class="state-dot warn"></span><span class="warn" data-i18n="degraded">degraded</span>';

            if(h.status==="unhealthy")
              return '<span class="state-dot"></span><span class="ko" data-i18n="unhealthy">unhealthy</span>';

            return '<span class="state-dot"></span><span class="ko" data-i18n="problem">problem</span>';
          })()}
        </td>
        <td class="version" title="${esc(appVersion(a))}">${esc(appVersion(a))}</td>
        <td>CT${a.ct} · ${esc(a.host)}</td>
        <td>${cpu?cpu.toFixed(1)+"%":"—"}</td>
        <td>${memory?memShort(memory):"—"}</td>
        ${(()=>{
          const update=window.appUpdateAssessments?.[key];

          if(update===undefined)
            return `<td class="update-none"><span class="state-dot busy"></span> ${esc(window.PCCI18n.t("checking…"))}</td>`;

          if(update===null)
            return '<td class="update-none">—</td>';

          if(!update.update_available)
            return `<td class="update-none"><span class="ok">${esc(window.PCCI18n.t("✓ up to date"))}</span></td>`;

          const review=(
            update.direct_upgrade===false ||
            update.direct_upgrade==="unknown" ||
            (update.known_issues||[]).some(i=>i.state==="open")
          );

          return `
            <td>
              <button class="table-update-link ${review?"warn":"ok"}"
                      onclick="event.stopPropagation(); openAppUpdate('${esc(key)}')"
                      title="${esc(window.PCCI18n.t("Obrir informació de l'actualització"))}">
                ${review?"⚠":"●"} ${esc(update.latest)}
              </button>
            </td>
          `;
        })()}
      </tr>`;
  }).join("");

  if(!apps.length){
    const docker=data.features?.installed_apps||data.providers?.docker;
    const message=docker && !docker.available
      ? statusMessage(docker,"Docker hosts")
      : window.PCCI18n.t("No hi ha aplicacions instal·lades.");

    tbody.innerHTML=`
      <tr>
        <td colspan="8" class="empty">
          ${esc(message)}
        </td>
      </tr>`;
  }

  if(selectedApp){
    const selected=data.apps.find(a=>`${a.ct}:${a.name}`===selectedApp);
    if(appDetailMode==="update"){
      const panel=document.getElementById("appDetail");
      const currentKey=panel?.dataset?.updateKey;

      if(currentKey!==selectedApp)
        renderAppUpdatePanel(selected,data.hosts);
    }else{
      renderAppDetail(selected,data.hosts);
    }
  }else if(!apps.length){
    renderAppDetail(null,data.hosts);
  }
}

async function loadAllAppUpdateAssessments(){
  const data=window.currentAppsData;
  if(!data?.apps)return;

  window.appUpdateAssessments=window.appUpdateAssessments||{};

  const apps=data.apps.filter(app=>{
    const key=`${app.ct}:${app.name}`;
    return !(key in window.appUpdateAssessments);
  });

  if(!apps.length)return;

  await Promise.allSettled(
    apps.map(async app=>{
      const key=`${app.ct}:${app.name}`;

      try{
        const response=await fetch(
          `/api/apps/${app.ct}/${encodeURIComponent(app.name)}/update-assessment`,
          {cache:"no-store"}
        );

        const result=await response.json();

        if(
          response.ok &&
          result.ok &&
          result.supported &&
          result.assessment
        ){
          window.appUpdateAssessments[key]=result.assessment;
        }else{
          window.appUpdateAssessments[key]=null;
        }
      }catch(error){
        console.warn(
          `Update assessment unavailable for ${key}`,
          error
        );
        window.appUpdateAssessments[key]=null;
      }

      if(window.currentAppsData===data)
        renderAppsTable();
    })
  );

  if(window.currentAppsData===data)
    renderAppsTable();
}


let appsView="installed";
let discoverSearch="";
let globalAppSearchIndex=[];
let globalAppSearchActive=-1;

function globalAppSearchText(item){
  return [
    item.title,
    item.name,
    item.catalog_name,
    item.description,
    item.host,
    ...(item.categories||[]),
    ...(item.tags||[])
  ].filter(Boolean).join(" ").toLowerCase();
}

function buildGlobalAppSearchIndex(){
  const installed=window.currentAppsData?.apps||[];
  const catalog=window.discoverCatalogData?.apps||[];

  const installedItems=installed.map(app=>{
    const identity=appCatalogIdentity(app);
    return {
      type:"installed",
      key:`${app.ct}:${app.name}`,
      ct:app.ct,
      name:app.name,
      title:identity?.title||app.name,
      description:identity?.description||"",
      host:`CT${app.ct}`,
      icon:appIcon(app),
      catalog_name:identity?.catalog_name||"",
      categories:identity?.categories||[],
      tags:identity?.tags||[]
    };
  });

  const installedNames=new Set(
    installedItems.flatMap(item=>[
      String(item.name||"").toLowerCase(),
      String(item.catalog_name||"").toLowerCase(),
      String(item.title||"").toLowerCase()
    ]).filter(Boolean)
  );

  const discoverItems=catalog
    .filter(app=>{
      if(app.installed || (app.installations||[]).length)return false;

      return ![
        app.name,
        app.catalog_name,
        app.title
      ].filter(Boolean).some(value=>
        installedNames.has(String(value).toLowerCase())
      );
    })
    .map(app=>({
      type:"discover",
      id:app.id,
      name:app.name,
      title:app.title||app.name,
      description:app.description||"",
      icon:app.icon||"/static/icons/app.svg",
      catalog_name:app.catalog_name||"",
      categories:app.categories||[],
      tags:app.tags||[]
    }));

  globalAppSearchIndex=[...installedItems,...discoverItems];
}

async function ensureGlobalAppSearchData(){
  const requests=[];

  if(!window.currentAppsData)
    requests.push(fetchAppsData());

  if(!window.discoverCatalogData){
    requests.push(
      fetch("/api/catalog/apps",{cache:"no-store"})
        .then(async response=>{
          const data=await response.json();
          if(!response.ok || !data.ok)
            throw new Error(data.error||`HTTP ${response.status}`);
          window.discoverCatalogData=data;
        })
    );
  }

  if(requests.length)
    await Promise.all(requests);

  buildGlobalAppSearchIndex();
}

function closeGlobalAppSearch(){
  const results=document.getElementById("globalAppSearchResults");
  if(results)results.hidden=true;
  globalAppSearchActive=-1;
}

function renderGlobalAppSearchResults(){
  const input=document.getElementById("globalAppSearch");
  const results=document.getElementById("globalAppSearchResults");
  if(!input || !results)return;

  const q=input.value.trim().toLowerCase();

  if(!q){
    closeGlobalAppSearch();
    return;
  }

  const matches=globalAppSearchIndex
    .filter(item=>globalAppSearchText(item).includes(q))
    .sort((a,b)=>{
      if(a.type!==b.type)
        return a.type==="installed" ? -1 : 1;

      const at=String(a.title||"").toLowerCase();
      const bt=String(b.title||"").toLowerCase();

      const aStarts=at.startsWith(q);
      const bStarts=bt.startsWith(q);

      if(aStarts!==bStarts)return aStarts ? -1 : 1;

      return at.localeCompare(bt,undefined,{
        sensitivity:"base",
        numeric:true
      });
    })
    .slice(0,12);

  globalAppSearchActive=-1;

  if(!matches.length){
    results.innerHTML=`
      <div class="global-app-search-empty">
        Cap aplicació coincideix amb “${esc(input.value.trim())}”.
      </div>
    `;
    results.hidden=false;
    return;
  }

  results.innerHTML=matches.map((item,index)=>`
    <button class="global-app-search-result"
            data-global-search-index="${index}"
            type="button"
            onclick='openGlobalAppSearchResult(${JSON.stringify(item)})'>
      <img src="${esc(item.icon||"/static/icons/app.svg")}"
           alt=""
           loading="lazy"
           onerror="this.src='/static/icons/app.svg'">

      <span class="global-app-search-main">
        <strong>${esc(item.title||item.name)}</strong>
        ${
          item.description
            ? `<small>${esc(item.description)}</small>`
            : ""
        }
      </span>

      <span class="global-app-search-state ${item.type}">
        ${
          item.type==="installed"
            ? `Installed · CT${Number(item.ct)}`
            : "Discover"
        }
      </span>
    </button>
  `).join("");

  results.hidden=false;
}

async function filterGlobalAppSearch(){
  try{
    await ensureGlobalAppSearchData();
    renderGlobalAppSearchResults();
  }catch(error){
    console.error("Global app search failed:",error);
  }
}

function globalAppSearchKeydown(event){
  const results=document.getElementById("globalAppSearchResults");
  if(!results || results.hidden)return;

  const items=[...results.querySelectorAll(".global-app-search-result")];
  if(!items.length)return;

  if(event.key==="Escape"){
    event.preventDefault();
    closeGlobalAppSearch();
    return;
  }

  if(event.key==="ArrowDown"){
    event.preventDefault();
    globalAppSearchActive=
      (globalAppSearchActive+1)%items.length;
  }else if(event.key==="ArrowUp"){
    event.preventDefault();
    globalAppSearchActive=
      globalAppSearchActive<=0
        ? items.length-1
        : globalAppSearchActive-1;
  }else if(event.key==="Enter" && globalAppSearchActive>=0){
    event.preventDefault();
    items[globalAppSearchActive].click();
    return;
  }else{
    return;
  }

  items.forEach((item,index)=>
    item.classList.toggle(
      "active",
      index===globalAppSearchActive
    )
  );

  items[globalAppSearchActive]?.scrollIntoView({
    block:"nearest"
  });
}

async function openGlobalAppSearchResult(item){
  closeGlobalAppSearch();

  const input=document.getElementById("globalAppSearch");
  if(input)input.value="";

  if(item.type==="installed"){
    appsView="installed";
    await loadApps();
    selectApp(item.key);
    return;
  }

  appsView="discover";
  await loadDiscoverApps();
  selectDiscoverApp(item.id);
}

function mountGlobalAppSearchInHead(){
  const existing=document.getElementById("globalAppSearchHead");
  if(existing)return;

  const title=document.getElementById("title");
  const summary=document.getElementById("summary");

  if(!title || !summary)return;

  const container=document.createElement("div");
  container.id="globalAppSearchHead";
  container.className="global-app-search-head";
  container.innerHTML=globalAppSearchHtml();

  summary.parentNode.insertBefore(container,summary);
}

function globalAppSearchHtml(){
  return `
    <div class="global-app-search">
      <div class="global-app-search-box">
        <span class="global-app-search-icon">⌕</span>
        <input id="globalAppSearch"
               type="search"
               autocomplete="off"
               data-i18n-placeholder="Cerca a Installed i Discover..."
               placeholder="${esc(window.PCCI18n.t("Cerca a Installed i Discover..."))}"
               onfocus="filterGlobalAppSearch()"
               oninput="filterGlobalAppSearch()"
               onkeydown="globalAppSearchKeydown(event)">
      </div>
      <div id="globalAppSearchResults"
           class="global-app-search-results"
           hidden></div>
    </div>
  `;
}
let discoverCategory="";
let selectedDiscoverApp=null;
let discoverDetailOrigin=null;
window.discoverCatalogData=null;

async function switchAppsView(view){
  if(view!=="installed" && view!=="discover")return;
  appsView=view;

  document.getElementById("content").innerHTML="";

  if(view==="discover"){
    await loadDiscoverApps();
  }else{
    await loadApps();
  }
}

function discoverInstallLabel(app){
  const installations=app.installations||[];

  if(!installations.length)
    return `<span class="discover-install-state available" data-i18n="Not installed">Not installed</span>`;

  return `
    <span class="discover-install-state installed">
      ✓ Installed · ${installations.map(x=>`CT${x.ct}`).join(", ")}
    </span>
  `;
}

function discoverFilteredApps(){
  const data=window.discoverCatalogData;
  if(!data)return [];

  const q=discoverSearch.trim().toLowerCase();

  return data.apps.filter(app=>{
    if(
      discoverCategory &&
      !(app.categories||[]).includes(discoverCategory)
    ) return false;

    if(!q)return true;

    return [
      app.title,
      app.name,
      app.catalog_name,
      app.description,
      ...(app.categories||[]),
      ...(app.tags||[])
    ].join(" ").toLowerCase().includes(q);
  });
}

function discoverSortRecent(apps){
  return [...apps].sort((a,b)=>{
    const popularity=
      Number(b.deployments||0)-Number(a.deployments||0);

    if(popularity)return popularity;

    if(Boolean(a.recommended)!==Boolean(b.recommended))
      return a.recommended ? -1 : 1;

    const byDate=String(b.last_update||"").localeCompare(
      String(a.last_update||"")
    );

    if(byDate)return byDate;

    return String(a.title||a.name||"").localeCompare(
      String(b.title||b.name||"")
    );
  });
}

function discoverSortNew(apps){
  return [...apps].sort((a,b)=>{
    const byDate=String(b.last_update||"").localeCompare(
      String(a.last_update||"")
    );

    if(byDate)return byDate;

    return String(a.title||a.name||"").localeCompare(
      String(b.title||b.name||"")
    );
  });
}

function discoverCategoryTitle(category){
  return String(category||"")
    .split("-")
    .map(x=>x.charAt(0).toUpperCase()+x.slice(1))
    .join(" ");
}

function toggleDiscoverCategories(force){
  const menu=document.getElementById("discoverCategoryMenu");
  if(!menu)return;

  const show=force===undefined
    ? menu.hidden
    : Boolean(force);

  menu.hidden=!show;

  if(show){
    const input=document.getElementById("discoverCategorySearch");
    if(input){
      input.value="";
      renderDiscoverCategoryOptions("");
      setTimeout(()=>input.focus(),0);
    }
  }
}

function renderDiscoverCategoryOptions(query=""){
  const menu=document.getElementById("discoverCategoryOptions");
  const data=window.discoverCatalogData;
  if(!menu || !data)return;

  const q=String(query||"").trim().toLowerCase();

  const categories=(data.categories||[])
    .filter(category=>
      !q ||
      category.toLowerCase().includes(q) ||
      discoverCategoryTitle(category).toLowerCase().includes(q)
    )
    .sort((a,b)=>
      discoverCategoryTitle(a).localeCompare(
        discoverCategoryTitle(b),
        undefined,
        {sensitivity:"base"}
      )
    );

  menu.innerHTML=`
    <button class="discover-category-option ${!discoverCategory?"active":""}"
            onclick="chooseDiscoverCategory('')">
      <span data-i18n="Totes les categories">${esc(window.PCCI18n.t("Totes les categories"))}</span>
      <small>${data.count||0}</small>
    </button>

    ${categories.map(category=>{
      const count=data.apps.filter(app=>
        (app.categories||[]).includes(category)
      ).length;

      return `
        <button class="discover-category-option ${discoverCategory===category?"active":""}"
                onclick="chooseDiscoverCategory('${esc(category)}')">
          <span>${esc(discoverCategoryTitle(category))}</span>
          <small>${count}</small>
        </button>
      `;
    }).join("")}

    ${
      q && !categories.length
        ? `<div class="discover-category-empty">
             Cap categoria coincideix amb “${esc(query)}”.
           </div>`
        : ""
    }
  `;
}

function chooseDiscoverCategory(category){
  discoverCategory=category;
  discoverSearch="";

  const search=document.getElementById("discoverSearch");
  if(search)search.value="";

  const label=document.getElementById("discoverCategoryLabel");
  if(label)
    label.textContent=category
      ? discoverCategoryTitle(category)
      : window.PCCI18n.t("Totes les categories");

  toggleDiscoverCategories(false);
  selectedDiscoverApp=null;
  renderDiscoverList();
}

function discoverCard(app){
  return `
    <article class="discover-v2-card"
             onclick="selectDiscoverApp('${esc(app.id)}')">

      <div class="discover-v2-card-top">
        <img class="discover-v2-icon"
             src="${esc(app.icon||"/static/icons/app.svg")}"
             alt=""
             loading="lazy"
             onerror="this.src='/static/icons/app.svg'">

        <div class="discover-v2-card-heading">
          <div class="discover-v2-title">
            ${esc(app.title||app.name)}
          </div>

          <div class="discover-v2-version">
            ${esc(app.app_version||"—")}
          </div>
        </div>
      </div>

      <div class="discover-v2-description">
        ${esc(app.description||"Sense descripció disponible.")}
      </div>

      <div class="discover-v2-card-bottom">
        <div class="discover-v2-tags">
          ${(app.categories||[]).slice(0,2).map(category=>
            `<span>${esc(category)}</span>`
          ).join("")}
        </div>

        ${
          app.installed
            ? `<span class="discover-v2-installed" data-i18n="✓ Installed">✓ Installed</span>`
            : ""
        }
      </div>
    </article>
  `;
}

function discoverSection(title,apps,category=""){
  if(!apps.length)return "";

  return `
    <section class="discover-v2-section">
      <div class="discover-v2-section-head">
        <h2>${esc(title)}</h2>

        ${
          category
            ? `
              <button class="discover-v2-more"
                      onclick="showDiscoverCategory('${esc(category)}')">
                Veure totes
                <span>›</span>
              </button>
            `
            : ""
        }
      </div>

      <div class="discover-v2-grid">
        ${apps.slice(0,6).map(discoverCard).join("")}
      </div>
    </section>
  `;
}

function filterDiscoverApps(){
  discoverSearch=document.getElementById("discoverSearch")?.value||"";
  selectedDiscoverApp=null;
  renderDiscoverList();
}

function showDiscoverCategory(category){
  chooseDiscoverCategory(category);
}

function clearDiscoverFilters(){
  discoverSearch="";
  discoverCategory="";
  selectedDiscoverApp=null;

  const search=document.getElementById("discoverSearch");
  if(search)search.value="";

  const label=document.getElementById("discoverCategoryLabel");
  if(label)label.textContent=window.PCCI18n.t("Totes les categories");

  renderDiscoverList();
}

function showDiscoverDetailClose(){
  removeDiscoverDetailClose();

  const nav=
    document.querySelector("nav") ||
    document.querySelector(".nav") ||
    document.querySelector(".top-nav");

  if(!nav)return;

  const button=document.createElement("button");
  button.id="discoverDetailNavClose";
  button.className="discover-v9-nav-close";
  button.type="button";
  button.title=window.PCCI18n.t("Tancar detall");
  button.setAttribute("aria-label",window.PCCI18n.t("Tancar detall"));
  button.textContent="×";
  button.onclick=closeDiscoverDetail;

  nav.appendChild(button);
}

function removeDiscoverDetailClose(){
  document.getElementById("discoverDetailNavClose")?.remove();
}

function selectDiscoverApp(id){
  discoverDetailOrigin={type:"discover"};
  selectedDiscoverApp=id;
  discoverCarouselIndex=0;

  const workspace=document.getElementById("appsWorkspace");
  if(workspace)workspace.classList.add("discover-detail-mode");

  setHead("","",[]);
  renderDiscoverDetail();
  showDiscoverDetailClose();

  requestAnimationFrame(()=>{
    renderDiscoverCarousel();
    startDiscoverCarousel();
  });
}

function closeDiscoverDetail(){
  clearInterval(discoverCarouselTimer);
  discoverCarouselTimer=null;
  removeDiscoverDetailClose();

  const origin=discoverDetailOrigin||{type:"discover"};
  discoverDetailOrigin=null;
  selectedDiscoverApp=null;

  if(origin.type==="installed"){
    openInstalledApp(origin.ct,origin.name);
    return;
  }

  if(origin.type==="containers"){
    currentPage="containers";

    document.querySelectorAll("nav button").forEach(button=>{
      button.classList.toggle(
        "active",
        button.dataset.page==="containers"
      );
    });

    selectedResource=origin.resourceId||selectedResource;
    loadContainers();
    return;
  }

  const workspace=document.getElementById("appsWorkspace");
  if(workspace)workspace.classList.remove("discover-detail-mode");

  const data=window.discoverCatalogData;

  if(data){
    setHead(
      "Apps",
      "",
      [
        `${data.count||0} al catàleg`,
        `${data.installed_count||0} instal·lades`,
        `${(data.categories||[]).length} categories`
      ]
    );
    mountGlobalAppSearchInHead();
  }

  renderDiscoverList();
}

let discoverScreenshotIndex=0;
let discoverCarouselIndex=0;
let discoverCarouselTimer=null;

function renderDiscoverCarousel(){
  const app=window.discoverCatalogData?.apps?.find(
    x=>x.id===selectedDiscoverApp
  );

  const screenshots=app?.screenshots||[];
  if(!screenshots.length)return;

  const image=document.getElementById("discoverCarouselImage");
  const counter=document.getElementById("discoverCarouselCounter");

  if(image)image.src=screenshots[discoverCarouselIndex];

  if(counter){
    counter.textContent=
      `${discoverCarouselIndex+1} / ${screenshots.length}`;
  }
}

function startDiscoverCarousel(){
  clearInterval(discoverCarouselTimer);

  const app=window.discoverCatalogData?.apps?.find(
    x=>x.id===selectedDiscoverApp
  );

  const screenshots=app?.screenshots||[];
  if(screenshots.length<2)return;

  discoverCarouselTimer=setInterval(()=>{
    if(
      !selectedDiscoverApp ||
      !document.getElementById("discoverCarouselImage") ||
      !document.getElementById("discoverScreenshotLightbox")?.hidden
    ) return;

    discoverCarouselIndex=
      (discoverCarouselIndex+1) % screenshots.length;

    renderDiscoverCarousel();
  },4000);
}

function moveDiscoverCarousel(delta,event){
  if(event)event.stopPropagation();

  const app=window.discoverCatalogData?.apps?.find(
    x=>x.id===selectedDiscoverApp
  );

  const screenshots=app?.screenshots||[];
  if(!screenshots.length)return;

  discoverCarouselIndex=
    (discoverCarouselIndex+delta+screenshots.length) %
    screenshots.length;

  renderDiscoverCarousel();
  startDiscoverCarousel();
}

function openDiscoverScreenshot(index){
  clearInterval(discoverCarouselTimer);
  discoverCarouselTimer=null;

  const app=window.discoverCatalogData?.apps?.find(
    x=>x.id===selectedDiscoverApp
  );

  const screenshots=app?.screenshots||[];
  if(!screenshots.length)return;

  discoverScreenshotIndex=Math.max(
    0,
    Math.min(Number(index)||0,screenshots.length-1)
  );

  const lightbox=document.getElementById("discoverScreenshotLightbox");
  if(!lightbox)return;

  lightbox.hidden=false;
  document.body.classList.add("discover-lightbox-open");
  renderDiscoverLightbox();
}

function renderDiscoverLightbox(){
  const app=window.discoverCatalogData?.apps?.find(
    x=>x.id===selectedDiscoverApp
  );

  const screenshots=app?.screenshots||[];
  const image=document.getElementById("discoverScreenshotLightboxImage");
  const counter=document.getElementById("discoverScreenshotCounter");

  if(!image || !screenshots.length)return;

  image.src=screenshots[discoverScreenshotIndex];

  if(counter){
    counter.textContent=
      `${discoverScreenshotIndex+1} / ${screenshots.length}`;
  }
}

function moveDiscoverScreenshot(delta,event){
  if(event)event.stopPropagation();

  const app=window.discoverCatalogData?.apps?.find(
    x=>x.id===selectedDiscoverApp
  );

  const screenshots=app?.screenshots||[];
  if(!screenshots.length)return;

  discoverScreenshotIndex=
    (discoverScreenshotIndex+delta+screenshots.length) %
    screenshots.length;

  renderDiscoverLightbox();
}

function closeDiscoverScreenshot(){
  const lightbox=document.getElementById("discoverScreenshotLightbox");
  if(lightbox)lightbox.hidden=true;

  document.body.classList.remove("discover-lightbox-open");
  startDiscoverCarousel();
}

async function openDiscoverInstall(event){
  event?.preventDefault();
  event?.stopPropagation();

  const data=window.discoverCatalogData;
  const app=data?.apps?.find(x=>x.id===selectedDiscoverApp);
  if(!app)return;

  // A target choice belongs only to the current install wizard.  Every new
  // install starts from the server-side recommendation/default host.
  window.discoverInstallTargetVmid=null;
  window.discoverInstallPlan=null;
  window.discoverInstallSecretPolicy=null;

  const train=encodeURIComponent(app.train||"stable");
  const name=encodeURIComponent(app.catalog_name||app.name||"");

  showDiscoverInstallDialog(app,{
    loading:true
  });

  try{
    const response=await fetch(`/api/catalog/apps/${train}/${name}/install-plan`);
    const payload=await response.json();

    if(!response.ok || !payload.ok || !payload.plan){
      throw new Error(payload.error||`HTTP ${response.status}`);
    }

    window.discoverInstallPlan=payload.plan;
    window.discoverInstallTargetVmid=payload.plan?.recommended_target?.vmid ?? null;
    showDiscoverInstallDialog(app,{
      plan:payload.plan
    });
  }catch(error){
    showDiscoverInstallDialog(app,{
      error:error.message
    });
  }
}

async function closeDiscoverInstallDialog(){
  const dialog=document.getElementById("discoverInstallDialog");
  const completed=dialog?.dataset?.installCompleted==="1";
  const appId=selectedDiscoverApp;

  dialog?.remove();
  window.discoverInstallTargetVmid=null;
  window.discoverInstallPlan=null;
  window.discoverInstallSecretPolicy=null;

  if(!completed)return;

  closeDiscoverInstallConsole();

  if(
    appsView==="discover"
    && typeof loadDiscoverApps==="function"
  ){
    await Promise.resolve(loadDiscoverApps()).catch(()=>{});

    if(
      appId
      && window.discoverCatalogData?.apps?.some(
        app=>app.id===appId
      )
    ){
      selectDiscoverApp(appId);
    }
  }
}

function showDiscoverInstallDialog(app,state={}){
  // Re-rendering the current wizard must not run the close lifecycle: that
  // intentionally clears the user's temporary target selection.  Only replace
  // the dialog DOM here; closeDiscoverInstallDialog() remains the explicit
  // cancel/finish path.
  document.getElementById("discoverInstallDialog")?.remove();

  const overlay=document.createElement("div");
  overlay.id="discoverInstallDialog";
  overlay.className="discover-install-overlay";

  let content="";
  let footer="";

  if(state.loading){
    content=`
      <div class="discover-install-state">
        <strong data-i18n="Preparant instal·lació…">Preparant instal·lació…</strong>
        <span data-i18n="Analitzant requisits i hosts disponibles.">Analitzant requisits i hosts disponibles.</span>
      </div>
    `;
  }else if(state.error){
    content=`
      <div class="discover-install-state">
        <strong>No s'ha pogut preparar la instal·lació</strong>
        <span>${esc(pccDisplayMessage(state.error))}</span>
      </div>
    `;
  }else{
    const plan=state.plan;
    const candidates=plan?.placement_candidates||[];
    const preferred=[...candidates].sort((a,b)=>(b.score||0)-(a.score||0))[0];
    const dedicated=plan?.status==="DEDICATED_HOST_REQUIRED";
    const missing=preferred?.compatibility?.missing_platform_capabilities||[];
    const target=plan?.recommended_target;
    const reinstall=app.lifecycle_state==="preserved";
    const preservedTarget=(app.preserved_targets||[])[0]||null;

    if(reinstall && !window.discoverInstallSecretPolicy){
      window.discoverInstallSecretPolicy="reuse";
    }

    if(dedicated){
      content=`
        <div class="discover-install-state">
          <strong data-i18n="Cal un host dedicat">Cal un host dedicat</strong>
          <span>
            Aquesta aplicació necessita característiques que cap host compartit
            disponible ofereix actualment.
          </span>
        </div>

        ${preferred ? `
          <div class="discover-install-target">
            <div>
              <span data-i18n="Destí funcional preferit">Destí funcional preferit</span>
              <strong>CT${preferred.vmid} · ${esc(preferred.name||"")}</strong>
            </div>
            <div>
              <span data-i18n="Requisit que falta">Requisit que falta</span>
              <strong>${esc(missing.join(", ")||"—")}</strong>
            </div>
          </div>
        `:""}
      `;
    }else{
      const selectedTarget=!reinstall && window.discoverInstallTargetVmid!=null
        ? candidates.find(item=>Number(item.vmid)===Number(window.discoverInstallTargetVmid) && item.compatibility?.compatible)
        : null;
      const effectiveTarget=reinstall && preservedTarget
        ? preservedTarget
        : (selectedTarget||target);
      const compatibleTargets=candidates.filter(item=>item.compatibility?.compatible);

      content=`
        <div class="discover-install-state">
          <strong>${reinstall
            ? "Preparada per reinstal·lar"
            : "Preparada per instal·lar"}</strong>
          <span>${reinstall
            ? "URIester ha trobat dades conservades d'una instal·lació anterior."
            : "URIester ha seleccionat el destí més adequat."}</span>
        </div>

        ${effectiveTarget ? `
          <div class="discover-install-target">
            <div>
              <span>${reinstall
                ? "Destí de les dades conservades"
                : "Destí recomanat"}</span>
              <strong>CT${effectiveTarget.vmid} · ${esc(effectiveTarget.name||"")}</strong>
              ${!reinstall && compatibleTargets.length>1 ? `
                <button class="action-btn discover-change-target" type="button"
                        onclick="toggleDiscoverInstallTargets()">${esc(window.PCCI18n.t("Canviar destí"))}</button>
              `:""}
            </div>
          </div>
          ${!reinstall && compatibleTargets.length>1 ? `
            <div id="discoverInstallTargets" class="discover-install-target-options" hidden>
              ${compatibleTargets.map(item=>`
                <button type="button" class="discover-install-target-option ${Number(item.vmid)===Number(effectiveTarget.vmid)?"selected":""}"
                        onclick="selectDiscoverInstallTarget(${Number(item.vmid)})">
                  <span><strong>CT${item.vmid} · ${esc(item.name||"")}</strong>${Number(item.vmid)===Number(target?.vmid)?'<em data-i18n="Recomanat">Recomanat</em>':''}</span>
                  <small>${esc((item.reasons||[]).join(" · ")||"Host compatible")}</small>
                </button>
              `).join("")}
            </div>
          `:""}
        `:""}

        ${reinstall ? discoverInstallReinstallPolicyHtml() : ""}
      `;

      footer=`
        <div class="discover-install-footer">
          <button class="action-btn"
                  onclick="showDiscoverInstallConfiguration()">
            Següent →
          </button>
        </div>
      `;
    }
  }

  overlay.innerHTML=`
    <div class="discover-install-dialog" role="dialog" aria-modal="true">
      <div class="discover-install-header">
        <div class="discover-install-app">
          <img src="${esc(app.icon||"/static/icons/app.svg")}"
               onerror="this.src='/static/icons/app.svg'"
               alt="">
          <div>
            <strong>${app.lifecycle_state==="preserved"
              ? "Reinstal·lar"
              : "Instal·lar"} ${esc(app.title||app.name)}</strong>
            <span>${esc(app.human_version||app.app_version||"")}</span>
          </div>
        </div>

        <button class="discover-dialog-close"
                type="button"
                onclick="closeDiscoverInstallDialog()"
                aria-label="${esc(window.PCCI18n.t("Tancar"))}"
                title="${esc(window.PCCI18n.t("Tancar"))}">
          ×
        </button>
      </div>

      <div class="discover-install-body">
        ${content}
      </div>

      ${footer}
    </div>
  `;

  overlay.addEventListener("click",e=>{
    if(e.target===overlay)closeDiscoverInstallDialog();
  });

  document.body.appendChild(overlay);
}

function discoverInstallCleanDescription(value){
  return String(value||"")
    .replace(/<\/?br\s*\/?>/gi,"\n")
    .replace(/<[^>]+>/g,"")
    .trim();
}

function discoverInstallSecretInfo(field){
  const secrets=
    window.discoverInstallPlan?.resolved_defaults?.automatic?.secrets||[];

  return secrets.find(item=>item.path===field.path)||null;
}

function discoverInstallFieldMode(field){
  const group=String(field.group||"").toLowerCase();

  /*
   * Secrets obligatoris:
   * - executable=true: URIester els genera.
   * - executable=false: l'usuari els ha de proporcionar.
   */
  if(
    field.private &&
    field.required &&
    (field.default==="" || field.default==null)
  ){
    const secret=discoverInstallSecretInfo(field);
    return secret?.executable===true ? "AUTO" : "USER";
  }

  /*
   * Col·leccions buides amb un mínim > 0 necessiten
   * una decisió de l'usuari.
   */
  if(
    !field.private &&
    !field.hidden &&
    Number(field.min)>0 &&
    (
      field.default==null ||
      field.default==="" ||
      (Array.isArray(field.default) && field.default.length===0)
    )
  ){
    return "USER";
  }

  /*
   * Qualsevol camp funcional obligatori sense valor útil
   * ha d'aparèixer al flux principal.
   */
  if(
    field.required &&
    !field.private &&
    !field.hidden &&
    field.type!=="dict" &&
    (field.default==="" || field.default==null) &&
    !group.includes("network") &&
    !group.includes("storage") &&
    !group.includes("label") &&
    !group.includes("resource")
  ){
    return "USER";
  }

  /*
   * La resta ja té una decisió/default segur i queda
   * disponible només a Advanced.
   */
  return "ADVANCED";
}

function discoverInstallIsAdvanced(field){
  return discoverInstallFieldMode(field)==="ADVANCED";
}

function discoverInstallAutomaticFields(fields){
  return fields.filter(
    field=>discoverInstallFieldMode(field)==="AUTO"
  );
}

function discoverInstallUserFields(fields){
  return fields.filter(
    field=>discoverInstallFieldMode(field)==="USER"
  );
}

function discoverInstallAutomaticSummary(fields){
  const automatic=discoverInstallAutomaticFields(fields);

  if(!automatic.length)return "";

  return `
    <section class="discover-install-auto">
      <div class="discover-install-auto-title">
        URIester configurarà automàticament
      </div>
      <div class="discover-install-auto-items">
        ${automatic.map(field=>`
          <span>${esc(field.label||field.variable||field.path||"")}</span>
        `).join("")}
      </div>
    </section>
  `;
}

function discoverInstallField(field){
  if(field.hidden || field.type==="dict")return "";

  const path=esc(field.path||"");
  const label=esc(field.label||field.variable||field.path||"");
  const description=discoverInstallCleanDescription(field.description);
  const required=field.required ? `<span class="discover-install-required">*</span>` : "";

  const secretInfo=discoverInstallSecretInfo(field);

  if(
    field.private &&
    field.required &&
    (field.default==="" || field.default==null) &&
    secretInfo?.executable===true
  ){
    return `
      <div class="discover-install-field discover-install-secret"
           data-install-path="${path}">
        <div class="discover-install-field-label">
          ${label}${required}
        </div>
        <div class="discover-install-generated">
          URIester generarà aquest secret automàticament
        </div>
      </div>
    `;
  }

  let control="";

  if(Array.isArray(field.enum) && field.enum.length){
    const options=field.enum.map(option=>{
      const value=typeof option==="object" ? option.value : option;
      let text=typeof option==="object"
        ? (option.description ?? option.value)
        : option;

      if(value==="ix_volume"){
        text="Auto-gestionar el volum";
      }else if(value==="host_path"){
        text="Ruta existent (Host Path)";
      }

      const selected=String(value)===String(field.default??"")
        ? " selected"
        : "";
      return `<option value="${esc(value??"")}"${selected}>${esc(text??"")}</option>`;
    }).join("");

    control=`
      <select class="discover-install-input"
              data-install-value="${path}">
        ${options}
      </select>
    `;
  }else if(field.type==="boolean"){
    control=`
      <label class="discover-install-switch">
        <input type="checkbox"
               data-install-value="${path}"
               ${field.default ? "checked" : ""}>
        <span>${field.default ? "Activat" : "Desactivat"}</span>
      </label>
    `;
  }else if(field.type==="list"){
    control=`
      <textarea class="discover-install-input discover-install-list"
                data-install-value="${path}"
                placeholder="${esc(window.PCCI18n.t("Un valor per línia"))}">${esc(
                  Array.isArray(field.default)
                    ? field.default.join("\n")
                    : ""
                )}</textarea>
    `;
  }else{
    const inputType=field.private
      ? "password"
      : (field.type==="int" ? "number" : "text");

    const min=field.min!=null ? ` min="${esc(field.min)}"` : "";
    const max=field.max!=null ? ` max="${esc(field.max)}"` : "";
    const minLength=field.min_length!=null
      ? ` minlength="${esc(field.min_length)}"`
      : "";
    const maxLength=field.max_length!=null
      ? ` maxlength="${esc(field.max_length)}"`
      : "";

    control=`
      <input class="discover-install-input"
             type="${inputType}"
             data-install-value="${path}"
             value="${esc(field.default??"")}"
             ${field.required ? "required" : ""}${min}${max}${minLength}${maxLength}>
    `;
  }

  return `
    <div class="discover-install-field"
         data-install-path="${path}">
      <label class="discover-install-field-label">
        ${label}${required}
      </label>
      ${control}
      ${description ? `
        <div class="discover-install-field-help">
          ${esc(description)}
        </div>
      ` : ""}
    </div>
  `;
}

function discoverInstallGroupSections(fields){
  const groups=new Map();

  fields.forEach(field=>{
    if(field.hidden || field.type==="dict")return;

    const group=field.group||"Configuració";
    if(!groups.has(group))groups.set(group,[]);
    groups.get(group).push(field);
  });

  return [...groups.entries()].map(([group,items])=>`
    <section class="discover-install-config-group">
      <h4>${esc(group)}</h4>
      ${items.map(discoverInstallField).join("")}
    </section>
  `).join("");
}

function discoverInstallCurrentValue(path){
  const input=document.querySelector(
    `#discoverInstallDialog [data-install-value="${CSS.escape(path)}"]`
  );

  if(input){
    if(input.type==="checkbox")return input.checked;
    if(input.type==="number"){
      return input.value==="" ? null : Number(input.value);
    }
    if(input.tagName==="TEXTAREA"){
      return input.value
        .split("\n")
        .map(x=>x.trim())
        .filter(Boolean);
    }
    return input.value;
  }

  const fields=window.discoverInstallPlan?.requirements?.configuration||[];
  const field=fields.find(x=>x.path===path);
  return field?.default;
}

function discoverInstallConditionPath(ownerPath,reference){
  if(!reference)return reference;

  if(reference.includes("."))return reference;

  const parts=String(ownerPath||"").split(".");
  parts.pop();

  return parts.length
    ? `${parts.join(".")}.${reference}`
    : reference;
}

function discoverInstallCompare(actual,operator,expected){
  switch(operator){
    case "=":
    case "==":
      return String(actual)===String(expected);

    case "!=":
      return String(actual)!==String(expected);

    case ">":
      return Number(actual)>Number(expected);

    case ">=":
      return Number(actual)>=Number(expected);

    case "<":
      return Number(actual)<Number(expected);

    case "<=":
      return Number(actual)<=Number(expected);

    case "in":
      return Array.isArray(expected)
        ? expected.map(String).includes(String(actual))
        : false;

    case "nin":
    case "not in":
      return Array.isArray(expected)
        ? !expected.map(String).includes(String(actual))
        : true;

    default:
      return false;
  }
}

function discoverInstallShowIfMatches(field){
  const conditions=field?.show_if;

  if(!Array.isArray(conditions) || !conditions.length){
    return true;
  }

  return conditions.every(condition=>{
    if(!Array.isArray(condition) || condition.length<3){
      return true;
    }

    const [reference,operator,expected]=condition;
    const dependencyPath=discoverInstallConditionPath(
      field.path,
      reference
    );
    const actual=discoverInstallCurrentValue(dependencyPath);

    return discoverInstallCompare(
      actual,
      operator,
      expected
    );
  });
}

function discoverInstallFieldVisible(field,allFields){
  if(field.hidden)return false;

  const parts=String(field.path||"").split(".");

  for(let length=1;length<=parts.length;length++){
    const path=parts.slice(0,length).join(".");
    const current=allFields.find(x=>x.path===path);

    if(current && !discoverInstallShowIfMatches(current)){
      return false;
    }
  }

  return true;
}

function refreshDiscoverInstallVisibility(){
  const fields=window.discoverInstallPlan?.requirements?.configuration||[];

  document
    .querySelectorAll("#discoverInstallDialog [data-install-path]")
    .forEach(element=>{
      const path=element.dataset.installPath;
      const field=fields.find(x=>x.path===path);

      if(!field)return;

      element.hidden=!discoverInstallFieldVisible(field,fields);
    });

  document
    .querySelectorAll("#discoverInstallDialog .discover-install-config-group")
    .forEach(group=>{
      const fields=[...group.querySelectorAll("[data-install-path]")];

      if(!fields.length)return;

      const visible=fields.some(element=>!element.hidden);
      group.hidden=!visible;
    });
}

function discoverInstallEnableConditionalFields(){
  const dialog=document.getElementById("discoverInstallDialog");
  if(!dialog)return;

  dialog.addEventListener("change",event=>{
    if(event.target.matches("[data-install-value]")){
      refreshDiscoverInstallVisibility();
    }
  });

  refreshDiscoverInstallVisibility();
}

function discoverInstallEnableEnterNext(){
  const dialog=document.querySelector("#discoverInstallDialog .discover-install-dialog");
  if(!dialog)return;

  dialog.addEventListener("keydown",event=>{
    if(event.key!=="Enter")return;
    if(event.shiftKey || event.ctrlKey || event.altKey || event.metaKey)return;
    if(event.target?.tagName==="TEXTAREA")return;

    const button=dialog.querySelector(
      ".discover-install-footer button:last-child"
    );

    if(!button || button.disabled)return;

    event.preventDefault();
    button.click();
  });

  dialog.tabIndex=-1;

  const editable=dialog.querySelector(
    "input:not([type=hidden]), select, textarea"
  );

  if(!editable){
    setTimeout(()=>dialog.focus(),0);
  }
}

function discoverInstallReinstallPolicyHtml(){
  const current=window.discoverInstallSecretPolicy||"reuse";

  return `
    <section class="discover-install-config-group">
      <h4 data-i18n="Com vols fer la reinstal·lació?">Com vols fer la reinstal·lació?</h4>

      <label class="discover-install-switch">
        <input type="radio"
               name="discover-install-secret-policy"
               value="reuse"
               ${current==="reuse" ? "checked" : ""}
               onchange="window.discoverInstallSecretPolicy='reuse'">
        <span>
          <strong data-i18n="Reutilitzar configuració, credencials i secrets · Recomanat">Reutilitzar configuració, credencials i secrets · Recomanat</strong><br>
          Manté les dades i la configuració conservades.
        </span>
      </label>

      <label class="discover-install-switch">
        <input type="radio"
               name="discover-install-secret-policy"
               value="reset"
               ${current==="reset" ? "checked" : ""}
               onchange="window.discoverInstallSecretPolicy='reset'">
        <span>
          <strong data-i18n="Refer configuració, credencials i secrets">Refer configuració, credencials i secrets</strong><br>
          Manté les dades persistents, però torna a configurar l'accés
          i genera secrets nous.
        </span>
      </label>
    </section>
  `;
}

function toggleDiscoverInstallTargets(){
  const box=document.getElementById("discoverInstallTargets");
  if(box)box.hidden=!box.hidden;
}

function selectDiscoverInstallTarget(vmid){
  window.discoverInstallTargetVmid=Number(vmid);
  const data=window.discoverCatalogData;
  const app=data?.apps?.find(x=>x.id===selectedDiscoverApp);
  if(app && window.discoverInstallPlan){
    showDiscoverInstallDialog(app,{plan:window.discoverInstallPlan});
  }
}

function showDiscoverInstallConfiguration(){
  const data=window.discoverCatalogData;
  const app=data?.apps?.find(x=>x.id===selectedDiscoverApp);
  const plan=window.discoverInstallPlan;

  if(!app || !plan)return;

  const fields=plan?.requirements?.configuration||[];
  const savedConfigPaths=new Set(
    plan?.saved_config?.paths||[]
  );
  const reusePreserved=
    window.discoverInstallSecretPolicy==="reuse";

  const fieldIsPreserved=field=>
    reusePreserved &&
    savedConfigPaths.has(String(field.path||""));

  /*
   * El wizard principal només mostra decisions que l'usuari
   * necessita prendre i que són aplicables amb la configuració actual.
   * En una reinstal·lació amb reutilització, els camps conservats
   * queden resolts exclusivament al backend i no s'exposen al navegador.
   */
  const normal=fields.filter(
    field=>
      !fieldIsPreserved(field) &&
      discoverInstallFieldMode(field)==="USER" &&
      discoverInstallFieldVisible(field,fields)
  );

  const automatic=fields.filter(
    field=>
      discoverInstallFieldMode(field)==="AUTO" &&
      discoverInstallFieldVisible(field,fields)
  );

  /*
   * Advanced conserva les alternatives tècniques, però show_if
   * decidirà dinàmicament quines són aplicables.
   */
  const advanced=fields.filter(
    field=>discoverInstallFieldMode(field)==="ADVANCED"
  );

  // This is an in-wizard transition, not a close/cancel. Keep the current
  // plan, selected target and reinstall policy alive for the next step.
  document.getElementById("discoverInstallDialog")?.remove();

  const overlay=document.createElement("div");
  overlay.id="discoverInstallDialog";
  overlay.className="discover-install-overlay";

  overlay.innerHTML=`
    <div class="discover-install-dialog discover-install-dialog-config"
         role="dialog"
         aria-modal="true">

      <div class="discover-install-header">
        <div class="discover-install-app">
          <img src="${esc(app.icon||"/static/icons/app.svg")}"
               onerror="this.src='/static/icons/app.svg'"
               alt="">
          <div>
            <strong>Configurar ${esc(app.title||app.name)}</strong>
            <span data-i18n="Pas 2 · Configuració">Pas 2 · Configuració</span>
          </div>
        </div>

        <button class="discover-dialog-close"
                type="button"
                onclick="closeDiscoverInstallDialog()"
                aria-label="${esc(window.PCCI18n.t("Tancar"))}"
                title="${esc(window.PCCI18n.t("Tancar"))}">
          ×
        </button>
      </div>

      <div class="discover-install-body discover-install-config-body">
        ${normal.length ? discoverInstallGroupSections(normal) : `
          <div class="discover-install-state">
            <strong data-i18n="Sense decisions obligatòries">Sense decisions obligatòries</strong>
            <span data-i18n="URIester pot preparar aquesta aplicació amb els valors recomanats.">URIester pot preparar aquesta aplicació amb els valors recomanats.</span>
          </div>
        `}

        ${discoverInstallAutomaticSummary(automatic)}

        ${advanced.length ? `
          <details class="discover-install-advanced">
            <summary data-i18n="Opcions avançades">Opcions avançades</summary>
            <div class="discover-install-advanced-body">
              ${discoverInstallGroupSections(advanced)}
            </div>
          </details>
        ` : ""}
      </div>

      <div class="discover-install-footer">
        <button class="action-btn"
                onclick="showDiscoverInstallDialogFromPlan()">
          ← Enrere
        </button>
        <button class="action-btn"
                onclick="collectDiscoverInstallConfiguration()">
          Següent →
        </button>
      </div>
    </div>
  `;

  overlay.addEventListener("click",e=>{
    if(e.target===overlay)closeDiscoverInstallDialog();
  });

  document.body.appendChild(overlay);

  const savedValues=window.discoverInstallValues||{};

  document
    .querySelectorAll("#discoverInstallDialog [data-install-value]")
    .forEach(input=>{
      const path=input.dataset.installValue;

      if(!Object.prototype.hasOwnProperty.call(savedValues,path)){
        return;
      }

      const value=savedValues[path];

      if(input.type==="checkbox"){
        input.checked=Boolean(value);
      }else if(input.tagName==="TEXTAREA"){
        input.value=Array.isArray(value)
          ? value.join("\n")
          : (value??"");
      }else{
        input.value=value??"";
      }
    });

  discoverInstallEnableConditionalFields();
  discoverInstallEnableEnterNext();
}

async function showDiscoverInstallInlineError(message){
  const body=document.querySelector(
    "#discoverInstallDialog .discover-install-body"
  );

  if(!body)return;

  let box=document.getElementById("discoverInstallInlineError");

  if(!box){
    box=document.createElement("div");
    box.id="discoverInstallInlineError";
    box.className="discover-install-inline-error";
    body.prepend(box);
  }

  box.innerHTML=`
    <strong>No s'ha pogut preparar la revisió</strong>
    <span>${esc(message||"S'ha produït un error inesperat.")}</span>
  `;
}

async function collectDiscoverInstallConfiguration(){
  const values={};

  document
    .querySelectorAll("#discoverInstallDialog [data-install-value]")
    .forEach(input=>{
      const path=input.dataset.installValue;
      let value;

      if(input.type==="checkbox"){
        value=input.checked;
      }else if(input.type==="number"){
        value=input.value==="" ? null : Number(input.value);
      }else if(input.tagName==="TEXTAREA"){
        value=input.value
          .split("\n")
          .map(x=>x.trim())
          .filter(Boolean);
      }else{
        value=input.value;
      }

      values[path]=value;
    });

  window.discoverInstallValues=values;

  const data=window.discoverCatalogData;
  const app=data?.apps?.find(x=>x.id===selectedDiscoverApp);
  const plan=window.discoverInstallPlan;

  if(!app || !plan)return;

  const button=document.querySelector(
    "#discoverInstallDialog .discover-install-footer button:last-child"
  );

  if(button){
    button.disabled=true;
    button.textContent=window.PCCI18n.t("Preparant revisió…");
  }

  let response;
  let result;

  try{
    response=await fetch(
      `/api/catalog/apps/${encodeURIComponent(app.train)}/${encodeURIComponent(app.catalog_name)}/install-resolve`,
      {
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({
          overrides:values,
          secret_policy:window.discoverInstallSecretPolicy||"reuse",
          target_vmid:window.discoverInstallTargetVmid
        })
      }
    );

    result=await response.json();
  }catch(error){
    if(button){
      button.disabled=false;
      button.textContent=window.PCCI18n.t("Següent →");
    }

    showDiscoverInstallInlineError(
      window.PCCI18n.t("No s'ha pogut preparar la revisió: {error}",{error:error.message})
    );
    return;
  }

  if(!response.ok || !result?.ok){
    if(button){
      button.disabled=false;
      button.textContent=window.PCCI18n.t("Següent →");
    }

    showDiscoverInstallInlineError(
      result?.error || "No s'ha pogut preparar la revisió."
    );
    return;
  }

  window.discoverInstallResolved=result.resolved;

  const resolved=result.resolved||{};
  const validation=resolved.validation||{valid:true,missing:[]};

  if(!validation.valid){
    const missing=(validation.missing||[])
      .map(item=>item.label||item.path)
      .join(", ");

    if(button){
      button.disabled=false;
      button.textContent=window.PCCI18n.t("Següent →");
    }

    showDiscoverInstallInlineError(
      missing
        ? `Completa els camps obligatoris: ${missing}.`
        : "Falten camps obligatoris."
    );
    return;
  }

  const automatic=resolved.automatic||{};
  const storage=automatic.managed_storage||[];
  const secrets=automatic.secrets||[];
  const effective=resolved.values||{};
  const resources=effective.resources?.limits||{};
  const review=resolved.review||{};
  const userRequired=review.user_required||[];
  const access=review.access||[];
  const target=result.plan?.recommended_target||plan.recommended_target;

  const targetName=target
    ? `CT${target.vmid} · ${target.name||target.role||"destí"}`
    : "Sense destí resolt";

  const storageHtml=storage.length
    ? storage.map(item=>`
        <div class="discover-install-review-row">
          <span>${esc(item.storage_path||"Volum")}</span>
          <strong>${esc(item.host_path||"")}</strong>
        </div>
      `).join("")
    : `
        <div class="discover-install-review-empty">
          No hi ha volums auto-gestionats.
        </div>
      `;

  const secretsHtml=secrets.length
    ? secrets.map(item=>`
        <span class="discover-install-auto-chip">
          ${esc(item.label||item.path)}
        </span>
      `).join("")
    : `<span data-i18n="Cap secret automàtic.">Cap secret automàtic.</span>`;

  const resourceParts=[];
  if(resources.cpus!=null)resourceParts.push(`${resources.cpus} CPU`);
  if(resources.memory!=null)resourceParts.push(`${resources.memory} MB RAM`);

  const userRequiredHtml=userRequired.length
    ? userRequired.map(item=>`
        <div class="discover-install-review-row">
          <span>${esc(item.label||item.path)}</span>
          <strong>${esc(String(item.value??""))}</strong>
        </div>
      `).join("")
    : `
        <div class="discover-install-review-empty">
          Sense camps obligatoris introduïts manualment.
        </div>
      `;

  const accessHtml=access.length
    ? access.map(item=>`
        <div class="discover-install-review-row">
          <span>${esc(item.label||item.path)}</span>
          <strong>${esc(String(item.value??""))}</strong>
        </div>
      `).join("")
    : `
        <div class="discover-install-review-empty">
          Sense paràmetres d'accés específics.
        </div>
      `;

  // Moving from configuration to review must preserve the wizard state too.
  document.getElementById("discoverInstallDialog")?.remove();

  const overlay=document.createElement("div");
  overlay.id="discoverInstallDialog";
  overlay.className="discover-install-overlay";

  overlay.innerHTML=`
    <div class="discover-install-dialog" role="dialog" aria-modal="true">
      <div class="discover-install-header">
        <div class="discover-install-app">
          <img src="${esc(app.icon||"/static/icons/app.svg")}"
               onerror="this.src='/static/icons/app.svg'"
               alt="">
          <div>
            <strong>Revisar ${esc(app.title||app.name)}</strong>
            <span data-i18n="Pas 2 · Resum">Pas 2 · Resum</span>
          </div>
        </div>
        <button class="discover-dialog-close"
                type="button"
                onclick="closeDiscoverInstallDialog()"
                aria-label="${esc(window.PCCI18n.t("Tancar"))}"
                title="${esc(window.PCCI18n.t("Tancar"))}">×</button>
      </div>

      <div class="discover-install-body">
        <div class="discover-install-state">
          <strong data-i18n="Configuració preparada">Configuració preparada</strong>
          <span>
            URIester ha resolt la configuració efectiva abans de la instal·lació.
          </span>
        </div>

        <div class="discover-install-review-section">
          <strong data-i18n="Destí">Destí</strong>
          <div class="discover-install-review-row">
            <span data-i18n="Host proposat">Host proposat</span>
            <strong>${esc(targetName)}</strong>
          </div>
        </div>

        <div class="discover-install-review-section">
          <strong data-i18n="Configuració">Configuració</strong>
          ${userRequiredHtml}
        </div>

        <div class="discover-install-review-section">
          <strong data-i18n="Accés">Accés</strong>
          ${accessHtml}
        </div>

        <div class="discover-install-review-section">
          <strong data-i18n="Emmagatzematge gestionat">Emmagatzematge gestionat</strong>
          ${storageHtml}
        </div>

        <div class="discover-install-review-section">
          <strong data-i18n="Recursos">Recursos</strong>
          <div class="discover-install-review-row">
            <span data-i18n="Configuració">Configuració</span>
            <strong>${esc(resourceParts.join(" · ")||"Defaults de l'aplicació")}</strong>
          </div>
        </div>

        <div class="discover-install-review-section">
          <strong data-i18n="Secrets que es generaran">Secrets que es generaran</strong>
          <div class="discover-install-auto">
            ${secretsHtml}
          </div>
        </div>
      </div>

      <div class="discover-install-footer">
        <button class="action-btn"
                onclick="showDiscoverInstallConfiguration()">
          ← Enrere
        </button>
        <button class="action-btn"
                onclick="startDiscoverInstall()">
          Instal·lar
        </button>
      </div>
    </div>
  `;

  overlay.addEventListener("click",e=>{
    if(e.target===overlay)closeDiscoverInstallDialog();
  });

  document.body.appendChild(overlay);
  discoverInstallEnableEnterNext();
}

async function startDiscoverInstall(){
  const data=window.discoverCatalogData;
  const app=data?.apps?.find(x=>x.id===selectedDiscoverApp);
  const values=window.discoverInstallValues||{};

  if(!app)return;

  const button=document.querySelector(
    "#discoverInstallDialog .discover-install-footer button:last-child"
  );

  if(button){
    button.disabled=true;
    button.textContent=window.PCCI18n.t("Preparant…");
  }

  try{
    const response=await fetch(
      `/api/catalog/apps/${encodeURIComponent(app.train)}/${encodeURIComponent(app.catalog_name)}/install-session`,
      {
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({
          overrides:values,
          secret_policy:window.discoverInstallSecretPolicy||"reuse",
          target_vmid:window.discoverInstallTargetVmid
        })
      }
    );

    const result=await response.json();

    if(!response.ok || !result?.ok){
      throw new Error(result?.error||"No s'ha pogut crear la sessió.");
    }

    window.discoverInstallSessionId=result.session_id;
    showDiscoverInstallProgress(result.session);
  }catch(error){
    if(button){
      button.disabled=false;
      button.textContent=window.PCCI18n.t("Instal·lar");
    }

    showDiscoverInstallInlineError(error.message);
  }
}

function discoverInstallStatusLabel(status){
  return {
    pending:"Pendent",
    running:"En curs",
    cancelling:"Cancel·lant…",
    cancelled:"Cancel·lat",
    completed:"Completat",
    failed:"Error"
  }[status]||status||"Pendent";
}

function discoverInstallFormatElapsed(seconds){
  const value=Math.max(0,Math.floor(Number(seconds)||0));
  const hours=Math.floor(value/3600);
  const minutes=Math.floor((value%3600)/60);
  const secs=String(value%60).padStart(2,"0");

  if(hours){
    return `${hours}:${String(minutes).padStart(2,"0")}:${secs}`;
  }

  return `${minutes}:${secs}`;
}

function discoverInstallTotalElapsed(session){
  const started=Number(session?.created_at||0);
  if(!started)return 0;

  const ended=Number(
    session?.completed_at
    || session?.cancelled_at
    || 0
  );

  const now=ended || Math.floor(Date.now()/1000);
  return Math.max(0,now-started);
}

function ensureDiscoverInstallConsole(){
  let panel=document.getElementById("discoverInstallConsole");
  if(panel)return panel;

  panel=document.createElement("section");
  panel.id="discoverInstallConsole";
  panel.className="discover-install-console";
  panel.hidden=true;

  panel.innerHTML=`
    <div class="discover-install-console-header">
      <div>
        <strong>${esc(window.PCCI18n.t("Consola d'instal·lació"))}</strong>
        <span data-install-console-state>${esc(window.PCCI18n.t("Esperant activitat…"))}</span>
      </div>

      <div class="discover-install-console-actions">
        <label>
          <input type="checkbox"
                 data-install-console-autoscroll
                 checked>
          ${esc(window.PCCI18n.t("Auto-scroll"))}
        </label>

        <button class="action-btn"
                type="button"
                onclick="toggleDiscoverInstallConsoleMinimized()"
                aria-label="${esc(window.PCCI18n.t("Minimitzar consola"))}">
          —
        </button>

        <button class="action-btn"
                type="button"
                onclick="closeDiscoverInstallConsole()"
                aria-label="${esc(window.PCCI18n.t("Tancar consola"))}">
          ×
        </button>
      </div>
    </div>

    <div class="discover-install-console-body"
         data-install-console-body></div>
  `;

  document.body.appendChild(panel);
  return panel;
}

function openDiscoverInstallConsole(){
  const panel=ensureDiscoverInstallConsole();
  panel.hidden=false;
  panel.classList.remove("is-minimized");
}

function closeDiscoverInstallConsole(){
  const panel=document.getElementById("discoverInstallConsole");
  if(panel)panel.hidden=true;
}

function toggleDiscoverInstallConsoleMinimized(){
  const panel=document.getElementById("discoverInstallConsole");
  if(!panel)return;

  panel.classList.toggle("is-minimized");
}

function updateDiscoverInstallConsole(session){
  const panel=ensureDiscoverInstallConsole();
  const body=panel.querySelector("[data-install-console-body]");
  const state=panel.querySelector("[data-install-console-state]");

  if(!body)return;

  const lines=session?.console||[];
  const previousCount=Number(body.dataset.lineCount||0);

  /*
   * Si el backend ha retallat el buffer o hem canviat de sessió,
   * reconstruïm el contingut.
   */
  const sessionId=String(session?.id||"");

  if(
    body.dataset.sessionId!==sessionId
    || previousCount>lines.length
  ){
    body.textContent="";
    body.dataset.lineCount="0";
    body.dataset.sessionId=sessionId;
  }

  let count=Number(body.dataset.lineCount||0);

  for(;count<lines.length;count++){
    const item=lines[count]||{};
    const line=document.createElement("div");

    line.className=
      `discover-install-console-line is-${item.kind||"output"}`;

    const stamp=document.createElement("span");
    stamp.className="discover-install-console-time";

    if(item.ts){
      stamp.textContent=new Date(
        Number(item.ts)*1000
      ).toLocaleTimeString([],{
        hour:"2-digit",
        minute:"2-digit",
        second:"2-digit"
      });
    }

    const text=document.createElement("span");
    text.className="discover-install-console-text";
    text.textContent=String(item.text||"");

    line.append(stamp,text);
    body.appendChild(line);
  }

  body.dataset.lineCount=String(lines.length);

  if(state){
    state.textContent=discoverInstallStatusLabel(
      session?.status
    );
  }

  const autoscroll=panel.querySelector(
    "[data-install-console-autoscroll]"
  );

  if(autoscroll?.checked){
    body.scrollTop=body.scrollHeight;
  }
}

async function cancelDiscoverInstall(){
  const sessionId=window.discoverInstallSessionId;
  if(!sessionId)return;

  const button=document.querySelector(
    "#discoverInstallDialog [data-install-cancel]"
  );

  if(button){
    button.disabled=true;
    button.textContent=window.PCCI18n.t("Cancel·lant…");
  }

  try{
    const response=await fetch(
      `/api/install/session/${encodeURIComponent(sessionId)}/cancel`,
      {method:"POST"}
    );

    const result=await response.json();

    if(!response.ok || !result?.ok){
      throw new Error(
        result?.error||"No s'ha pogut cancel·lar la instal·lació."
      );
    }

    updateDiscoverInstallProgress(result.session);
    updateDiscoverInstallConsole(result.session);
  }catch(error){
    if(button){
      button.disabled=false;
      button.textContent=window.PCCI18n.t("Cancel·lar");
    }

    const detail=document.querySelector(
      "#discoverInstallDialog [data-install-progress-detail]"
    );

    if(detail){
      detail.textContent=
        window.PCCI18n.t("No s'ha pogut sol·licitar la cancel·lació: {error}",{error:error.message});
    }
  }
}

function updateDiscoverInstallProgress(session){
  if(!session)return;

  const dialog=document.getElementById("discoverInstallDialog");

  updateDiscoverInstallConsole(session);

  if(!dialog)return;

  (session.progress||[]).forEach(item=>{
    const row=dialog.querySelector(
      `[data-install-progress="${CSS.escape(String(item.id))}"]`
    );
    if(!row)return;

    const state=row.querySelector("strong");

    if(state){
      state.textContent=discoverInstallStatusLabel(item.status);
      state.dataset.status=item.status||"pending";
    }
  });

  const heading=dialog.querySelector(
    "[data-install-progress-heading]"
  );
  const detail=dialog.querySelector(
    "[data-install-progress-detail]"
  );
  const timer=dialog.querySelector(
    "[data-install-total-time]"
  );
  const cancelButton=dialog.querySelector(
    "[data-install-cancel]"
  );
  const closeButton=dialog.querySelector(
    "[data-install-close]"
  );

  if(timer){
    timer.textContent=
      window.PCCI18n.t("Temps total · {elapsed}",{elapsed:discoverInstallFormatElapsed(discoverInstallTotalElapsed(session))});
  }

  const terminal=[
    "completed",
    "failed",
    "cancelled"
  ].includes(session.status);

  if(cancelButton){
    cancelButton.hidden=terminal;

    if(session.status==="cancelling"){
      cancelButton.hidden=false;
      cancelButton.disabled=true;
      cancelButton.textContent=window.PCCI18n.t("Cancel·lant…");
    }else if(!terminal){
      cancelButton.disabled=false;
      cancelButton.textContent=window.PCCI18n.t("Cancel·lar");
    }
  }

  if(closeButton){
    closeButton.hidden=!terminal;
  }

  if(session.status==="completed"){
    dialog.dataset.installCompleted="1";
    if(heading)heading.textContent=window.PCCI18n.t("Instal·lació completada");
    if(detail){
      detail.textContent=
        window.PCCI18n.t("L'aplicació s'ha desplegat i validat correctament.");
    }
    return;
  }

  if(session.status==="failed"){
    if(heading)heading.textContent=window.PCCI18n.t("La instal·lació ha fallat");
    if(detail){
      detail.textContent=
        window.PCCI18n.t("La instal·lació no s'ha pogut completar. Consulta la consola per al detall tècnic.");
    }
    return;
  }

  if(session.status==="cancelling"){
    if(heading)heading.textContent=window.PCCI18n.t("Cancel·lant instal·lació");
    if(detail){
      detail.textContent=
        window.PCCI18n.t("URIester està interrompent l'operació i executant el rollback segur.");
    }
    return;
  }

  if(session.status==="cancelled"){
    dialog.dataset.installCompleted="1";
    if(heading)heading.textContent=window.PCCI18n.t("Instal·lació cancel·lada");
    if(detail){
      detail.textContent=
        window.PCCI18n.t("La instal·lació s'ha cancel·lat i s'han revertit els canvis realitzats.");
    }
    return;
  }

  const current=(session.progress||[]).find(
    item=>item.status==="running"
  );

  if(current){
    if(heading)heading.textContent=current.label;

    if(detail){
      detail.textContent=
        current.detail
        || "URIester està executant aquesta fase.";
    }
  }
}

async function pollDiscoverInstallProgress(sessionId){
  if(!sessionId)return;

  try{
    const response=await fetch(
      `/api/install/session/${encodeURIComponent(sessionId)}`,
      {cache:"no-store"}
    );
    const result=await response.json();

    if(!response.ok || !result?.ok){
      throw new Error(
        result?.error||"No s'ha pogut consultar la instal·lació."
      );
    }

    const session=result.session;
    updateDiscoverInstallProgress(session);

    if(session.status==="completed"){
      window.discoverInstallValues={};

      /*
       * El backend ja ha refrescat l'inventari abans de completar
       * la sessió. No renderitzem Installed mentre som a Discover:
       * switchAppsView("installed") carregarà Apps quan calgui.
       */
      return;
    }

    if(
      session.status==="failed"
      || session.status==="cancelled"
    ){
      return;
    }

    window.setTimeout(
      ()=>pollDiscoverInstallProgress(sessionId),
      500
    );
  }catch(error){
    const detail=document.querySelector(
      "#discoverInstallDialog [data-install-progress-detail]"
    );

    if(detail){
      detail.textContent=
        window.PCCI18n.t("No s'ha pogut actualitzar el progrés: {error}",{error:error.message});
    }

    window.setTimeout(
      ()=>pollDiscoverInstallProgress(sessionId),
      1500
    );
  }
}

function showDiscoverInstallProgress(session){
  const data=window.discoverCatalogData;
  const app=data?.apps?.find(x=>x.id===selectedDiscoverApp);

  if(!app || !session)return;

  closeDiscoverInstallDialog();

  const overlay=document.createElement("div");
  overlay.id="discoverInstallDialog";
  overlay.className="discover-install-overlay";

  const rows=(session.progress||[]).map(item=>`
    <div class="discover-install-review-row"
         data-install-progress="${esc(item.id)}">
      <span>${esc(item.label)}</span>
      <strong data-status="${esc(item.status||"pending")}">
        ${esc(discoverInstallStatusLabel(item.status))}
      </strong>
    </div>
  `).join("");

  overlay.innerHTML=`
    <div class="discover-install-dialog"
         role="dialog"
         aria-modal="true">

      <div class="discover-install-header">
        <div class="discover-install-app">
          <img src="${esc(app.icon||"/static/icons/app.svg")}"
               onerror="this.src='/static/icons/app.svg'"
               alt="">
          <div>
            <strong>Instal·lant ${esc(app.title||app.name)}</strong>
            <span data-install-total-time>
              Temps total · 0:00
            </span>
          </div>
        </div>
      </div>

      <div class="discover-install-body">
        <div class="discover-install-state">
          <strong data-install-progress-heading>
            Preparant la instal·lació
          </strong>
          <span data-install-progress-detail>
            URIester està preparant el desplegament.
          </span>
        </div>

        <div class="discover-install-review-section">
          ${rows}
        </div>
      </div>

      <div class="discover-install-footer">
        <button class="action-btn"
                type="button"
                onclick="openDiscoverInstallConsole()">
          Consola
        </button>

        <button class="action-btn"
                type="button"
                data-install-cancel
                onclick="cancelDiscoverInstall()">
          Cancel·lar
        </button>

        <button class="action-btn"
                type="button"
                data-install-close
                hidden
                onclick="closeDiscoverInstallDialog()">
          Tancar
        </button>
      </div>
    </div>
  `;

  document.body.appendChild(overlay);

  window.discoverInstallSessionId=
    session.id||window.discoverInstallSessionId;

  /*
   * La consola és independent del wizard i queda disponible encara
   * que el modal de progrés es tanqui.
   */
  openDiscoverInstallConsole();
  updateDiscoverInstallProgress(session);

  const sessionId=
    session.id||window.discoverInstallSessionId;

  if(
    sessionId
    && !["completed","failed","cancelled"].includes(session.status)
  ){
    pollDiscoverInstallProgress(sessionId);
  }
}

function showDiscoverInstallDialogFromPlan(){
  const data=window.discoverCatalogData;
  const app=data?.apps?.find(x=>x.id===selectedDiscoverApp);
  const plan=window.discoverInstallPlan;

  if(!app || !plan)return;

  showDiscoverInstallDialog(app,{plan});
}

function renderDiscoverDetail(){
  const workspace=document.getElementById("discoverContent");
  const data=window.discoverCatalogData;
  if(!workspace || !data)return;

  const app=data.apps.find(x=>x.id===selectedDiscoverApp);
  if(!app)return;

  const categories=app.categories||[];
  const tags=app.tags||[];
  const installations=app.installations||[];
  const capabilities=app.capabilities||[];
  const contexts=app.run_as_context||[];
  const screenshots=app.screenshots||[];
  const maintainers=app.maintainers||[];
  const installFeature=data.features?.install_placement;
  const installAvailable=!installFeature || installFeature.available;
  const resources=[
    app.home,
    ...(app.sources||[])
  ].filter(Boolean).filter((x,i,a)=>a.indexOf(x)===i);

  workspace.innerHTML=`
    <div class="discover-v7-detail">

      <header class="discover-v7-hero discover-v8-hero">

        <div class="discover-v7-identity">
          <img class="discover-v7-icon"
               src="${esc(app.icon||"/static/icons/app.svg")}"
               alt=""
               onerror="this.src='/static/icons/app.svg'">

          <div>
            <h2>${esc(app.title||app.name)}</h2>

            <div class="discover-v7-meta">
              ${categories.map(x=>esc(discoverCategoryTitle(x))).join(" · ")||"Application"}
              ${app.train?` · ${esc(app.train)}`:""}
            </div>

            <div class="discover-v7-version">
              ${esc(app.app_version||"—")}
            </div>
          </div>
        </div>

        <div class="discover-v7-description">
          ${esc(app.description||"Sense descripció disponible.")}
        </div>

        <div class="discover-v8-head-actions">

          <section class="discover-v7-card discover-v8-installation">
            <div class="discover-v7-card-title" data-i18n="Installation">Installation</div>

            ${
              installations.length
                ? installations.map(x=>`
                    <div class="discover-v7-installed">
                      <span class="state-dot ok"></span>
                      <div style="flex:1">
                        <strong>CT${x.ct} · ${esc(x.host||"")}</strong>
                        <span data-i18n="Instal·lada">Instal·lada</span>
                      </div>
                      ${
                        getAppConfig(Number(x.ct),app.name).url
                          ? `<button class="action-btn"
                                     onclick="openApp(${Number(x.ct)},'${esc(app.name)}')">
                               <span class="action-icon">↗</span>
                               Obrir
                             </button>`
                          : `<button class="action-btn disabled"
                                     title="${esc(window.PCCI18n.t("Aquesta aplicació no té una interfície web configurada"))}"
                                     disabled>
                               <span class="action-icon">↗</span>
                               Obrir
                             </button>`
                      }
                      ${
                        window.appUpdateAssessments?.[
                          `${Number(x.ct)}:${app.name}`
                        ]?.update_available
                          ? `
                            <button class="action-btn update-action-btn"
                                    onclick="openDiscoverAppUpdate(${Number(x.ct)},'${esc(app.name)}')">
                              <span class="action-icon">↑</span>
                              Actualitzar
                            </button>
                          `
                          : ""
                      }
                      <button class="action-btn danger"
                              onclick="openAppUninstall(${Number(x.ct)},'${esc(app.name)}')">
                        <span class="action-icon">×</span>
                        Desinstal·lar
                      </button>
                    </div>
                  `).join("")
                : `
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px">
                      <div class="discover-v7-muted">
                        ${app.lifecycle_state==="preserved"
                          ? "Dades conservades"
                          : "No instal·lada"}
                      </div>
                      <button class="action-btn"
                              ${installAvailable
                                ? "onclick=\"openDiscoverInstall(event)\""
                                : "disabled"}
                              title="${installAvailable
                                ? ""
                                : esc(statusMessage(installFeature,"Docker hosts"))}">
                        ${app.lifecycle_state==="preserved"
                          ? "↻ Reinstal·lar"
                          : "＋ Instal·lar"}
                      </button>
                    </div>
                    ${installAvailable ? "" : `
                      <div class="discover-v7-muted" style="margin-top:8px">
                        ${esc(statusMessage(installFeature,"Docker hosts"))}
                      </div>
                    `}
                  `
            }
          </section>



        </div>

      </header>

      <div class="discover-v7-layout">

        <aside class="discover-v7-left">

          ${
            capabilities.length
              ? `
                <section class="discover-v7-card">
                  <div class="discover-v7-card-title">
                    Security & permissions
                  </div>

                  <div class="discover-v7-capabilities">
                    ${capabilities.map(x=>`
                      <div class="discover-v7-capability">
                        <strong>${esc(x.name||"")}</strong>
                        <span>${esc(x.description||"")}</span>
                      </div>
                    `).join("")}
                  </div>
                </section>
              `
              : ""
          }

          ${
            contexts.length
              ? `
                <section class="discover-v7-card">
                  <div class="discover-v7-card-title">
                    Runtime
                  </div>

                  ${contexts.map(x=>`
                    <div class="discover-v7-runtime">
                      <strong>
                        UID ${esc(x.uid??"—")} · GID ${esc(x.gid??"—")}
                      </strong>
                      <span>${esc(x.description||"")}</span>
                    </div>
                  `).join("")}
                </section>
              `
              : ""
          }

        </aside>

        <main class="discover-v7-center">

          ${
            screenshots.length
              ? `
                <section class="discover-v5-carousel discover-v7-carousel">

                  <button class="discover-v5-image discover-v7-image"
                          onclick="openDiscoverScreenshot(discoverCarouselIndex)"
                          title="${esc(window.PCCI18n.t("Clica per ampliar"))}">

                    <img id="discoverCarouselImage"
                         src="${esc(screenshots[0])}"
                         alt="">
                  </button>

                  ${
                    screenshots.length>1
                      ? `
                        <div class="discover-v5-controls discover-v7-controls">

                          <button onclick="moveDiscoverCarousel(-1,event)"
                                  aria-label="${esc(window.PCCI18n.t("Captura anterior"))}">
                            ‹
                          </button>

                          <span id="discoverCarouselCounter">
                            1 / ${screenshots.length}
                          </span>

                          <button onclick="moveDiscoverCarousel(1,event)"
                                  aria-label="${esc(window.PCCI18n.t("Captura següent"))}">
                            ›
                          </button>

                        </div>
                      `
                      : ""
                  }

                </section>
              `
              : `
                <div class="discover-v7-no-preview">
                  Sense captures disponibles
                </div>
              `
          }

        </main>

        <aside class="discover-v7-right">

          <section class="discover-v7-card">
            <div class="discover-v7-card-title" data-i18n="Application">Application</div>

            <div class="discover-v7-fact">
              <span data-i18n="Versió">Versió</span>
              <strong>${esc(app.app_version||"—")}</strong>
            </div>

            <div class="discover-v7-fact">
              <span data-i18n="Package">Package</span>
              <strong>${esc(app.catalog_version||"—")}</strong>
            </div>

            <div class="discover-v7-fact">
              <span data-i18n="Train">Train</span>
              <strong>${esc(app.train||"—")}</strong>
            </div>

            <div class="discover-v7-fact">
              <span data-i18n="Actualitzat">Actualitzat</span>
              <strong>${esc(app.last_update||"—")}</strong>
            </div>

            <div class="discover-v7-fact">
              <span data-i18n="Health">Health</span>
              <strong class="${app.healthy===false?"warn":"ok"}">
                ${app.healthy===false?"Review":"Healthy"}
              </strong>
            </div>
          </section>

          ${
            tags.length
              ? `
                <section class="discover-v7-card">
                  <div class="discover-v7-card-title" data-i18n="Tags">Tags</div>

                  <div class="discover-v7-tags">
                    ${tags.map(x=>`
                      <span>${esc(x)}</span>
                    `).join("")}
                  </div>
                </section>
              `
              : ""
          }

          ${
            maintainers.length || resources.length
              ? `
                <section class="discover-v7-card">
                  <div class="discover-v7-card-title" data-i18n="Catalog">Catalog</div>

                  ${
                    maintainers.map(x=>`
                      <div class="discover-v7-maintainer">
                        <strong>${esc(x.name||"—")}</strong>
                        ${x.email?`<span>${esc(x.email)}</span>`:""}
                      </div>
                    `).join("")
                  }

                  ${
                    resources.length
                      ? `
                        <div class="discover-v7-resources">
                          ${resources.map(source=>`
                            <div title="${esc(source)}">
                              ${esc(source)}
                            </div>
                          `).join("")}
                        </div>
                      `
                      : ""
                  }
                </section>
              `
              : ""
          }

        </aside>

      </div>

      ${
        screenshots.length
          ? `
            <div id="discoverScreenshotLightbox"
                 class="discover-v3-lightbox"
                 hidden
                 onclick="closeDiscoverScreenshot()">

              <button class="discover-v3-lightbox-close"
                      onclick="closeDiscoverScreenshot();event.stopPropagation()"
                      aria-label="${esc(window.PCCI18n.t("Tancar"))}">
                ×
              </button>

              ${
                screenshots.length>1
                  ? `
                    <button class="discover-v4-lightbox-nav previous"
                            onclick="moveDiscoverScreenshot(-1,event)"
                            aria-label="${esc(window.PCCI18n.t("Anterior"))}">
                      ‹
                    </button>

                    <button class="discover-v4-lightbox-nav next"
                            onclick="moveDiscoverScreenshot(1,event)"
                            aria-label="${esc(window.PCCI18n.t("Següent"))}">
                      ›
                    </button>
                  `
                  : ""
              }

              <img id="discoverScreenshotLightboxImage"
                   alt=""
                   onclick="event.stopPropagation()">

              <div id="discoverScreenshotCounter"
                   class="discover-v4-lightbox-counter"
                   onclick="event.stopPropagation()"></div>

            </div>
          `
          : ""
      }

    </div>
  `;

  installations.forEach(x=>{
    const key=`${Number(x.ct)}:${app.name}`;

    if(!(key in (window.appUpdateAssessments||{}))){
      loadDiscoverUpdateAssessment(
        Number(x.ct),
        app.name
      );
    }
  });
}

function renderDiscoverList(){
  const data=window.discoverCatalogData;
  const workspace=document.getElementById("discoverContent");
  if(!data || !workspace)return;

  if(selectedDiscoverApp){
    renderDiscoverDetail();
    return;
  }

  const filtered=discoverFilteredApps();
  const q=discoverSearch.trim();

  const count=document.getElementById("discoverCount");
  if(count)
    count.textContent=window.PCCI18n.t(filtered.length===1?"{count} app":"{count} apps",{count:filtered.length});

  if(q || discoverCategory){
    const title=q
      ? `Resultats per “${esc(q)}”`
      : esc(discoverCategory);

    workspace.innerHTML=`
      <section class="discover-v2-section discover-v2-results">
        <div class="discover-v2-section-head">
          <h2>${title}</h2>

          <button class="discover-v2-more"
                  onclick="clearDiscoverFilters()">
            Veure Discover
          </button>
        </div>

        ${
          filtered.length
            ? `<div class="discover-v2-grid">
                 ${filtered.map(discoverCard).join("")}
               </div>`
            : `<div class="discover-empty">
                 No s'han trobat aplicacions amb aquests filtres.
               </div>`
        }
      </section>
    `;
    return;
  }

  const recent=discoverSortNew(data.apps).slice(0,6);

  const categories=[...(data.categories||[])].sort((a,b)=>
    discoverCategoryTitle(a).localeCompare(
      discoverCategoryTitle(b),
      undefined,
      {sensitivity:"base"}
    )
  );

  workspace.innerHTML=`
    ${discoverSection("New & Updated",recent)}

    ${categories.map(category=>{
      const apps=discoverSortRecent(
        data.apps.filter(app=>
          (app.categories||[]).includes(category)
        )
      );

      if(!apps.length)return "";

      return discoverSection(
        discoverCategoryTitle(category),
        apps,
        category
      );
    }).join("")}
  `;
}

async function loadDiscoverApps(targetAppId=null){
  setHead("Apps","",["Discover"]);
  mountGlobalAppSearchInHead();

  document.getElementById("content").innerHTML=`
    <div id="appsWorkspace">
        <div class="apps-view-tabs">
        <button class="apps-view-tab"
                onclick="switchAppsView('installed')">
          Installed
        </button>

        <button class="apps-view-tab active"
                onclick="switchAppsView('discover')">
          Discover
        </button>
      </div>

      <div class="discover-toolbar">
        <div class="discover-category-picker">
          <button id="discoverCategoryButton"
                  class="discover-category-button"
                  onclick="toggleDiscoverCategories()">
            <span id="discoverCategoryLabel">
              ${discoverCategory
                ? esc(discoverCategoryTitle(discoverCategory))
                : esc(window.PCCI18n.t("Totes les categories"))}
            </span>
            <span class="discover-category-chevron">⌄</span>
          </button>

          <div id="discoverCategoryMenu"
               class="discover-category-menu"
               hidden>
            <div class="discover-category-search-wrap">
              <input id="discoverCategorySearch"
                     type="search"
                     placeholder="${esc(window.PCCI18n.t("Cerca categoria..."))}"
                     oninput="renderDiscoverCategoryOptions(this.value)">
            </div>
            <div id="discoverCategoryOptions"
                 class="discover-category-options"></div>
          </div>
        </div>

        <div id="discoverCount"
             class="discover-count"></div>
      </div>

      <div id="discoverContent"
           class="discover-v2-content">
        <div class="discover-loading">
          Carregant catàleg...
        </div>
      </div>
    </div>
  `;

  try{
    const [response]=await Promise.all([
      fetch("/api/catalog/apps",{cache:"no-store"}),
      fetchAppsData()
    ]);

    const data=await response.json();

    if(!response.ok || !data.ok)
      throw new Error(data.error||`HTTP ${response.status}`);

    window.discoverCatalogData=data;
    buildGlobalAppSearchIndex();

    renderDiscoverCategoryOptions("");

    setHead(
      "Apps",
      "",
      [
        `${data.count||0} al catàleg`,
        `${data.installed_count||0} instal·lades`,
        `${(data.categories||[]).length} categories`
      ]
    );

    selectedDiscoverApp=
      targetAppId &&
      data.apps.some(x=>x.id===targetAppId)
        ? targetAppId
        : null;

    renderDiscoverList();

    if(selectedDiscoverApp){
      showDiscoverDetailClose();

      requestAnimationFrame(()=>{
        renderDiscoverCarousel();
        startDiscoverCarousel();
      });
    }

  }catch(error){
    console.error("Discover catalog failed:",error);

    const workspace=document.getElementById("discoverContent");

    if(workspace){
      workspace.innerHTML=`
        <div class="discover-empty">
          ${esc(pccDisplayMessage("No s'ha pogut carregar el catàleg:"))} ${esc(pccDisplayMessage(error.message))}
        </div>`;
    }
  }
}

let appsReadGeneration=0;
function invalidateAppsRead(){
  appsReadGeneration++;
  for(const url of ["/api/apps","/api/overview","/api/containers"]){
    pageReadCache.delete(url);
    pageReadPending.delete(url);
  }
}

async function fetchAppsData(){
  const generation=appsReadGeneration;
  const r=await pageRead("/api/apps",{cache:"no-store"});
  if(!r.ok)throw new Error("Apps API");

  const raw=await r.json();
  if(generation!==appsReadGeneration)return fetchAppsData();
  const data=Array.isArray(raw)
    ? {apps:raw,hosts:{},last_refresh:null}
    : raw;

  data.apps=data.apps||[];
  data.hosts=data.hosts||{};
  data.providers=data.providers||{};
  data.features=data.features||{};
  window.currentAppsData=data;

  return data;
}


async function loadApps(){
  loadAppHostFilters();
  await loadIconIndex();
  try{await ensureDiscoverCatalog();}catch(error){console.warn("Discovery catalog unavailable",error);}

  const data=await fetchAppsData();
  if(currentPage!=="apps")return;
  const appsFeature=data.features?.apps||data.providers?.docker;

  window.appUpdateAssessments=window.appUpdateAssessments||{};

  if(!appsFeature?.available){
    setHead(
      "Apps",
      "Aplicacions gestionades per Proxmox Control Center",
      [overviewStatusLabel(appsFeature?.technical_state||appsFeature?.status)]
    );
    document.getElementById("content").innerHTML=featureState(
      "Apps no està disponible",
      "Apps necessita un Managed App Host.",
      "PCC prepararà explícitament Docker, Compose, accés restringit, permisos i emmagatzematge. No convertirà automàticament cap CT o VM descoberta; els hosts limited, readonly o protegits mai seran candidats.",
      "apps",
      "Preparar Apps →"
    );
    bindSystemSetupLinks();
    return;
  }

  const healthSummary=data.apps.reduce((acc,app)=>{
    const status=getAppHealth(app).status;
    acc[status]=(acc[status]||0)+1;
    return acc;
  },{});

  const healthy=healthSummary.healthy||0;
  const running=healthSummary.running||0;
  const starting=healthSummary.starting||0;
  const degraded=healthSummary.degraded||0;
  const unhealthy=healthSummary.unhealthy||0;
  const problems=healthSummary.problem||0;
  const stopped=healthSummary.stopped||0;

  const offline=Object.values(data.hosts).filter(h=>!h.online).length;

  setHead(
    "Apps",
    "",
    [
      `${data.apps.length} apps`,
      healthy?`${healthy} healthy`:null,
      running?`${running} running`:null,
      degraded?`${degraded} degraded`:null,
      unhealthy?`${unhealthy} unhealthy`:null,
      starting?`${starting} starting`:null,
      problems?`${problems} problem`:null,
      stopped?`${stopped} stopped`:null,
      offline?window.PCCI18n.t("{count} hosts offline",{count:offline}):window.PCCI18n.t("Tots els hosts online")
    ].filter(Boolean)
  );

  mountGlobalAppSearchInHead();

  const installedWorkspace=document.getElementById("hostHealth");

  if(!installedWorkspace){
    document.getElementById("content").innerHTML=`
      <div id="appsWorkspace">
        <div class="apps-tabs-row">
          <div class="apps-view-tabs">
            <button class="apps-view-tab active"
                    onclick="switchAppsView('installed')">
              ${esc(window.PCCI18n.t("Installed"))}
            </button>
            <button class="apps-view-tab"
                    onclick="switchAppsView('discover')">
              ${esc(window.PCCI18n.t("Discover"))}
            </button>
          </div>

          <div class="apps-host-actions">
            <button class="action-btn managed-host-cta" data-open-managed-host-workspace data-i18n="Gestionar hosts">Gestionar hosts</button>
            <div id="hostHealth" class="host-health"></div>
          </div>
        </div>

        <div class="apps-layout">
          <div class="table-wrap">
            <table class="app-table">
              <thead>
                <tr>
                  <th style="width:22%" data-i18n="Application">Application</th>
                  <th style="width:11%" data-i18n="Status">Status</th>
                  <th style="width:13%" data-i18n="Version">Version</th>
                  <th style="width:14%" data-i18n="Host">Host</th>
                  <th style="width:8%">CPU</th>
                  <th style="width:10%">RAM</th>
                  <th style="width:10%" data-i18n="Updates">Updates</th>
                </tr>
              </thead>
              <tbody id="appsBody"></tbody>
            </table>
          </div>
          <aside id="appDetail" class="detail-panel"></aside>
        </div>
      </div>`;
  }

  renderAppHostFilters();

  bindSystemSetupLinks();
  renderAppsTable();

  if(!selectedApp && data.apps.length){
    selectedApp=`${data.apps[0].ct}:${data.apps[0].name}`;
    renderAppsTable();
  }

  // La taula ja és visible. Detectem updates en segon pla,
  // en paral·lel, sense bloquejar Apps.
  loadAllAppUpdateAssessments();
}


let proxySearch="";
let proxyFilter="all";

function proxyDomainUrl(domain){
  if(!domain) return "#";
  if(/^https?:\/\//i.test(domain)) return domain;
  return `https://${domain}`;
}

function proxyTargetUrl(proxy){
  return `${proxy.scheme||"http"}://${proxy.host}:${proxy.port}`;
}

function proxyDuplicateDomains(hosts){
  const count={};

  hosts.forEach(p=>{
    (p.domains||[]).forEach(d=>{
      const key=String(d).toLowerCase();
      count[key]=(count[key]||0)+1;
    });
  });

  return new Set(
    Object.entries(count)
      .filter(([,n])=>n>1)
      .map(([d])=>d)
  );
}

function appEndpointMap(appData){
  const map=new Map();

  const hostIPs={
    110:"192.168.0.215",
    111:"192.168.0.216",
    112:"192.168.0.217",
    113:"192.168.0.218"
  };

  for(const app of appData.apps||[]){
    const ip=hostIPs[app.ct];
    if(!ip) continue;

    for(const component of app.components||[]){
      const ports=component.ports||"";

      const re=/(?:0\.0\.0\.0:|\[::\]:|:::)(\d+)->/g;
      let m;

      while((m=re.exec(ports))!==null){
        map.set(`${ip}:${m[1]}`,app);
      }
    }
  }

  return map;
}


function healthState(result,type){
  if(!result)
    return {cls:"unknown",symbol:"·",text:window.PCCI18n.t("Encara no comprovat")};

  if(type==="domain" && result.health==="Crític")return {cls:"broken",symbol:"×",text:result.status?`HTTP ${result.status}`:window.PCCI18n.t("HTTP sense resposta")};
  if(type==="domain" && result.status>=100){
    if(result.status>=400)
      return {
        cls:"warning",
        symbol:"!",
        text:`${(result.scheme||"http").toUpperCase()} · HTTP ${result.status} · ${result.ms} ms`
      };

    return {
      cls:"healthy",
      symbol:"●",
      text:`${(result.scheme||"http").toUpperCase()} · HTTP ${result.status} · ${result.ms} ms`
    };
  }

  if(result.ok)
    return {
      cls:"healthy",
      symbol:"●",
      text:`${window.PCCI18n.t("Disponible")} · ${result.ms} ms`
    };

  return {
    cls:"broken",
    symbol:"×",
    text:`${window.PCCI18n.t("No respon")}${result.ms!==undefined?` · ${result.ms} ms`:""}`
  };
}

function healthIndicator(result,type){
  const h=healthState(result,type);

  return `<span class="endpoint-health ${h.cls}"
                title="${esc(h.text)}">${h.symbol}</span>`;
}


async function updateProxyHealth(){
  try{
    const r=await fetch("/api/proxy-health",{cache:"no-store"});
    const data=await r.json();

    if(
      !data.ok ||
      data.status==="not_configured" ||
      data.status==="unavailable" ||
      currentPage!=="proxy"
    )
      return;

    document.querySelectorAll("[data-health-domain]").forEach(el=>{
      const key=el.dataset.healthDomain;
      const result=data.checks?.domains?.[key];
      const h=healthState(result,"domain");

      el.className=`endpoint-health ${h.cls}`;
      el.textContent=h.symbol;
      el.title=h.text;
    });

    document.querySelectorAll("[data-health-target]").forEach(el=>{
      const key=el.dataset.healthTarget;
      const result=data.checks?.targets?.[key];
      const h=healthState(result,"target");

      el.className=`endpoint-health ${h.cls}`;
      el.textContent=h.symbol;
      el.title=h.text;
    });

  }catch(e){
    console.warn("Proxy health:",e);
  }
}

function mountProxyControlsInHead(){
  document.getElementById("proxyHeadControls")?.remove();

  const summary=document.getElementById("summary");
  if(!summary)return;

  const container=document.createElement("div");
  container.id="proxyHeadControls";
  container.className="proxy-head-controls";

  container.innerHTML=`
    <input id="proxySearch"
           class="proxy-search"
           type="search"
           placeholder="${esc(window.PCCI18n.t("Cerca domini, IP o aplicació..."))}"
           value="${esc(proxySearch)}">

    <div class="proxy-filters">
      <button class="${proxyFilter==="all"?"active":""}"
              data-proxy-filter="all">${esc(window.PCCI18n.t("Tots"))}</button>
      <button class="${proxyFilter==="active"?"active":""}"
              data-proxy-filter="active">${esc(window.PCCI18n.t("Actius"))}</button>
      <button class="${proxyFilter==="inactive"?"active":""}"
              data-proxy-filter="inactive">${esc(window.PCCI18n.t("Inactius"))}</button>
    </div>
  `;

  summary.parentNode.insertBefore(container,summary);
}

async function loadProxy(){
  const previousProxyCard=document.querySelector(".proxy-card");
  const previousScrollTop=previousProxyCard?.scrollTop||0;
  const previousScrollLeft=previousProxyCard?.scrollLeft||0;

  setHead(
    window.PCCI18n.t("Proxy / Dominis"),
    ""
  );

  mountProxyControlsInHead();

  const [proxyResponse,appsResponse]=await Promise.all([
    pageRead("/api/proxy-hosts",{cache:"no-store"}),
    pageRead("/api/apps",{cache:"no-store"})
  ]);

  const proxies=await proxyResponse.json();
  const apps=await appsResponse.json();

  if(currentPage!=="proxy")return;
  if(
    proxies.status==="not_configured" ||
    proxies.status==="unavailable" ||
    proxies.available===false
  ){
    document.getElementById("summary").innerHTML=[
      `0 ${window.PCCI18n.t("proxies")}`,
      statusMessage(proxies,"Nginx Proxy Manager")
    ].map(x=>`<div class="badge">${esc(x)}</div>`).join("");

    document.getElementById("content").innerHTML=featureState(
      window.PCCI18n.t("Proxy / Dominis no està disponible"),
      statusMessage(proxies,"Nginx Proxy Manager"),
      window.PCCI18n.t("Aquesta pantalla depèn de la base de dades SQLite de Nginx Proxy Manager. La resta de l'aplicació continua disponible."),
      "proxy"
    );
    bindSystemSetupLinks();

    return;
  }

  if(!proxies.ok)
    throw new Error(proxies.error||window.PCCI18n.t("No s'ha pogut consultar NPM"));

  const endpointMap=appEndpointMap(apps);
  const duplicates=proxyDuplicateDomains(proxies.hosts);

  let rows=[];

  for(const proxy of proxies.hosts){
    for(const domain of proxy.domains||[]){
      const app=endpointMap.get(`${proxy.host}:${proxy.port}`);
      const duplicate=duplicates.has(String(domain).toLowerCase());

      rows.push({
        ...proxy,
        domain,
        app,
        duplicate
      });
    }
  }

  const q=proxySearch.trim().toLowerCase();

  rows=rows.filter(row=>{
    if(proxyFilter==="active" && !row.enabled) return false;
    if(proxyFilter==="inactive" && row.enabled) return false;

    if(!q) return true;

    return [
      row.domain,
      row.host,
      row.port,
      row.app?.name,
      row.app?.host
    ].some(v=>String(v||"").toLowerCase().includes(q));
  });

  rows.sort((a,b)=>
    String(a.domain).localeCompare(
      String(b.domain),
      undefined,
      {sensitivity:"base",numeric:true}
    )
  );

  const duplicateCount=duplicates.size;

  document.getElementById("summary").innerHTML=[
    `${proxies.count} ${window.PCCI18n.t("proxies")}`,
    `${proxies.active} ${window.PCCI18n.t("actius")}`,
    duplicateCount ? `${duplicateCount} ${window.PCCI18n.t("duplicats")}` : window.PCCI18n.t("Sense duplicats")
  ].map(x=>`<div class="badge">${esc(x)}</div>`).join("");

  document.getElementById("content").innerHTML=`
    <div class="proxy-workspace">
    <div class="card proxy-card">
      <table class="proxy-table">
        <thead>
          <tr>
            <th>${esc(window.PCCI18n.t("Domini"))}</th>
            <th>${esc(window.PCCI18n.t("Destí"))}</th>
            <th>${esc(window.PCCI18n.t("App"))}</th>
            <th>${esc(window.PCCI18n.t("Estat"))}</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map(row=>`
            <tr class="${row.enabled?"":"proxy-disabled"}">
              <td>
                <span class="endpoint-health unknown"
                      data-health-domain="${esc(row.domain)}"
                      title="${esc(window.PCCI18n.t("Comprovant..."))}">·</span>
                <a class="proxy-link"
                   href="${esc(proxyDomainUrl(row.domain))}"
                   target="_blank"
                   rel="noopener noreferrer">
                  ${esc(row.domain)} ↗
                </a>
                ${row.duplicate
                  ? `<span class="proxy-warning">${esc(window.PCCI18n.t("⚠ Duplicat"))}</span>`
                  : ""}
              </td>

              <td>
                <span class="endpoint-health unknown"
                      data-health-target="${esc(row.host)}:${esc(row.port)}"
                      title="${esc(window.PCCI18n.t("Comprovant..."))}">·</span>
                <a class="proxy-target"
                   href="${esc(proxyTargetUrl(row))}"
                   target="_blank"
                   rel="noopener noreferrer">
                  ${esc(row.host)}:${esc(row.port)} ↗
                </a>
              </td>

              <td>
                ${row.app
                  ? `<span class="proxy-app">${esc(row.app.name)}</span>
                     <span class="proxy-app-host">CT${row.app.ct}</span>`
                  : `<span class="muted">—</span>`}
              </td>

              <td>
                <span class="proxy-state ${row.enabled?"ok":"off"}">
                  <span class="state-dot ${row.enabled?"ok":""}"></span>
                  ${row.enabled?window.PCCI18n.t("Actiu"):window.PCCI18n.t("Inactiu")}
                </span>
              </td>
            </tr>
          `).join("") ||
          `<tr><td colspan="4" class="muted">${esc(window.PCCI18n.t("Sense resultats."))}</td></tr>`}
        </tbody>
      </table>
    </div>
    </div>
  `;

  const newProxyCard=document.querySelector(".proxy-card");
  if(newProxyCard){
    newProxyCard.scrollTop=previousScrollTop;
    newProxyCard.scrollLeft=previousScrollLeft;
  }

  document.getElementById("proxySearch")
    ?.addEventListener("input",e=>{
      proxySearch=e.target.value;

      clearTimeout(window.proxySearchTimer);
      window.proxySearchTimer=setTimeout(async()=>{
        await loadProxy();

        const search=document.getElementById("proxySearch");
        if(search){
          search.focus();
          search.setSelectionRange(search.value.length,search.value.length);
        }
      },300);
    });

  updateProxyHealth();

  document.querySelectorAll("[data-proxy-filter]")
    .forEach(button=>{
      button.addEventListener("click",()=>{
        proxyFilter=button.dataset.proxyFilter;
        loadProxy();
      });
    });
}

function placeholder(title,text){
  setHead(title,text);
  document.getElementById("content").innerHTML=
    `<div class="card empty" data-i18n="Aquesta vista serà la següent fase del Control Center.">Aquesta vista serà la següent fase del Control Center.</div>`;
}

async function loadFeatureState(){
  const response=await pageRead("/api/features",{cache:"no-store"});
  if(!response.ok)throw new Error("Features API");
  featureStateCache=await response.json();
  applyFeatureNavigation(featureStateCache.features||{});
  return featureStateCache;
}

function applyFeatureNavigation(features){
  const pageToFeature={
    overview:"overview",
    containers:"containers",
    apps:"apps",
    network:"network",
    proxy:"proxy",
    disks:"disks",
    backups:"backups",
    projects:"projects",
    "dev-projects":"projects"
  };

  document.querySelectorAll("nav button[data-page]").forEach(button=>{
    const feature=features[pageToFeature[button.dataset.page]];
    const visible=!feature || feature.navigation_visible;
    button.hidden=!visible;
    button.classList.toggle("feature-disabled",!visible);
  });

  if(
    currentPage!=="settings" &&
    document.querySelector(`nav button[data-page="${currentPage}"]`)?.hidden
  ){
    currentPage="overview";
  }

  document.querySelectorAll("nav button[data-page]")
    .forEach(button=>button.classList.toggle(
      "active",
      button.dataset.page===currentPage
    ));
}

function featureLabel(id){
  return {
    overview:"Overview",
    containers:"Containers",
    apps:"Apps",
    network:"Xarxa",
    proxy:"Proxy / Dominis",
    disks:"Discos",
    backups:"Backups",
    projects:"Projectes"
  }[id]||id;
}

function overviewStatusLabel(status){
  return {
    available:"Operatiu",
    partially_available:"Parcial",
    not_configured:"Configuració pendent",
    unavailable:"No disponible",
    unsupported:"No suportat",
    disabled:"Desactivat"
  }[status]||status||"—";
}

function overviewBadge(status){
  return `<span class="overview-badge ${esc(status||"")}">
    ${esc(window.PCCI18n.t(overviewStatusLabel(status)))}
  </span>`;
}

function overviewMetricValue(widget){
  if(widget.value===null || widget.value===undefined)return "—";
  if(widget.id==="cpu" && typeof widget.value==="number")
    return `${(widget.value*100).toFixed(1)}%`;
  if(widget.id==="memory" && widget.total)
    return `${bytes(widget.value)} / ${bytes(widget.total)}`;
  return String(widget.value);
}

function cloneOverviewModel(model){
  return JSON.parse(JSON.stringify(model||{}));
}

function overviewActiveModel(){
  return overviewCustomize && overviewDraft ? overviewDraft : overviewCache;
}

function overviewMarkDraftDirty(){
  if(overviewCustomize)overviewDraftDirty=true;
}

function overviewApplyDraftLayout(model){
  if(!model)return model;
  (model.zones||[]).forEach(zone=>{
    const units=overviewZoneUnits(zone);
    const previous=zone.layout||{};
    zone.layout={
      x:Number(zone.x ?? previous.x ?? 0),
      y:Number(zone.y ?? previous.y ?? 0),
      w:units.w,
      h:units.h,
      cluster_id:previous.cluster_id||null
    };
  });
  return model;
}

const overviewColorSelection=new Set();
// Capture before drag handlers; programmable iframe bodies are inert in design mode.
document.addEventListener("pointerdown",event=>{
  if(!overviewCustomize||!event.ctrlKey||event.button!==0)return;
  const zone=event.target.closest(".overview-zone[data-zone]");
  if(!zone||!zone.closest(".connectable-overview.customizing"))return;
  event.preventDefault();event.stopImmediatePropagation();
  const id=zone.dataset.zone;
  if(overviewColorSelection.has(id))overviewColorSelection.delete(id);else overviewColorSelection.add(id);
  overviewPaintColorSelection();
},true);
document.addEventListener("click",event=>{
  if(overviewCustomize&&event.ctrlKey&&event.target.closest(".connectable-overview.customizing .overview-zone")){event.preventDefault();event.stopImmediatePropagation();}
},true);
function overviewSelectedConnection(){
  if(!overviewCustomize||overviewColorSelection.size!==2||overviewDraft?.renderer==="none")return null;
  const [a,b]=overviewColorSelection;
  const zones=[a,b].map(id=>document.querySelector(`.overview-zone[data-zone="${CSS.escape(id)}"]`));
  if(zones.some(z=>!z))return null;
  const [ar,br]=zones.map(z=>overviewClientRect(z.getBoundingClientRect()));
  const connections=overviewDraft.connections||[];
  if(connections.some(c=>(c.zone_a===a&&c.zone_b===b)||(c.zone_a===b&&c.zone_b===a)))return null;
  const ports=overviewConnectionPorts(connections);
  let best=null;
  for(const side of ["right","left","bottom","top"]){
    const opposite=oppositeOverviewSide(side);
    if(ports.has(a+":"+side)||ports.has(b+":"+opposite))continue;
    if(side==="right"&&br.x<ar.x+ar.w-0.01||side==="left"&&br.x+br.w>ar.x+0.01||side==="bottom"&&br.y<ar.y+ar.h-0.01||side==="top"&&br.y+br.h>ar.y+0.01)continue;
    if(overviewEdgeProximity(br,ar,side)===null)continue;
    const p=overviewSidePoint(ar,side),q=overviewSidePoint(br,opposite);
    const distance=Math.hypot(p.x-q.x,p.y-q.y);
    if(!best||distance<best.distance)best={distance,connection:{zone_a:a,side_a:side,zone_b:b,side_b:opposite}};
  }
  return best?.connection||null;
}
function overviewPaintColorSelection(){
  document.querySelectorAll(".overview-zone").forEach(el=>{const selected=overviewCustomize&&overviewColorSelection.has(el.dataset.zone);el.style.outline=selected?"2px solid #60a5fa":"";el.style.outlineOffset=selected?"-2px":"";el.setAttribute("data-color-selected",String(selected));});
  const connection=overviewSelectedConnection();
  document.querySelectorAll("[data-zone-connect-selected]").forEach(button=>{const show=!!connection&&overviewColorSelection.has(button.dataset.zoneConnectSelected);button.hidden=!show;button.style.display=show?"":"none";});
}
window.addEventListener("keydown",event=>{if(event.key==="Escape"&&overviewCustomize&&!document.querySelector("dialog[open]")&&overviewColorSelection.size){overviewColorSelection.clear();overviewPaintColorSelection();}});
function overviewStartDesignMode(){
  overviewColorSelection.clear();
  overviewDraft=overviewApplyDraftLayout(cloneOverviewModel(overviewCache));
  overviewDraftDirty=false;
  overviewCustomize=true;
  renderOverview();
}

function overviewCancelDesignMode(){
  overviewColorSelection.clear();
  cancelOverviewDrag();
  cancelOverviewResize();
  overviewDraft=null;
  overviewDraftDirty=false;
  overviewCustomize=false;
  renderOverview();
}

async function overviewSaveDesignMode(){
  if(!overviewDraft)return;
  await saveOverviewModel(overviewDraft);
  overviewColorSelection.clear();
  overviewDraft=null;
  overviewDraftDirty=false;
  overviewCustomize=false;
  renderOverview();
  refreshOverviewDiskWidgets();
  refreshOverviewModuleWidgets();
}

let overviewModuleBusy=false;
let overviewThroughputLast=0;
async function refreshOverviewModuleWidgets(samples=false){
  if(overviewModuleBusy)return;
  overviewModuleBusy=true;
  try{await refreshOverviewModuleWidgetsImpl(samples);}finally{overviewModuleBusy=false;}
}
async function refreshOverviewModuleWidgetsImpl(samples=false){
  const model=overviewCache;
  if(!samples&&!model?.zones?.some(z=>z.visible!==false&&["overview.attention","backups.coverage","projects.pending","network.interfaces","proxy.domains","overview.infrastructure","overview.resources","overview.capacity","overview.ssl","overview.zfs","overview.io","overview.traffic","overview.internet","overview.deployments"].includes(z.config?.widget?.provider)))return;
  try{const response=await fetch("/api/overview/widgets/modules"+(samples?"?samples=true":""),{cache:"no-store"});const data=await response.json();if(!response.ok||!data.ok||model!==overviewCache)return;const projectRows=await window.readOverviewProjectActions?.();const deploymentRows=await window.readOverviewDeploymentRows?.();if(deploymentRows){data.samples["overview.deployments"]=deploymentRows;for(const zone of model.zones){const widget=zone.config?.widget;if(widget?.provider==="overview.deployments"){const selection=widget.selection||[];data.zones[zone.id]=deploymentRows.filter(r=>(!selection.length||selection.includes(r.id))&&(!widget.only_problems||r.status!=="OK"));}}}if(model!==overviewCache)return;if(projectRows){data.samples["projects.pending"]=projectRows;for(const zone of model.zones){const p=zone.config?.widget?.provider;if(p==="projects.pending"){const selection=zone.config.widget.selection||[];data.zones[zone.id]=projectRows.filter(r=>!selection.length||selection.includes(r.id));}if(p==="overview.attention"&&data.zones[zone.id])data.zones[zone.id]=data.zones[zone.id].filter(r=>r.source!=="projects.pending").concat(projectRows.map(r=>({...r,id:"projects.pending/"+r.id,source:"projects.pending"})));}}for(const zone of model.zones)if(data.zones[zone.id])zone.widgets=data.zones[zone.id];model.widget_samples={...model.widget_samples,...data.samples};if(!overviewCustomize&&currentPage==="overview")updateOverviewLive();}catch(e){console.warn("Overview modules",e);}
}

async function overviewConfirmDiscardChanges(){
  if(!overviewCustomize || !overviewDraftDirty)return true;
  const confirmed=await showConfirm({
    title:window.PCCI18n.t("Descartar canvis d'Overview?"),
    text:window.PCCI18n.t("Tens canvis de disseny sense desar. Pots tornar i desar-los, o descartar-los."),
    target:"Overview",
    icon:"↩",
    confirmText:"Descartar"
  });
  if(confirmed==="confirm"){
    overviewCancelDesignMode();
    return true;
  }
  return false;
}

const OVERVIEW_VIEWPORT = {
  unitX: 176,
  unitY: 154,
  gap: 18,
  width: 1600,
  height: 900
};

function overviewCanvasMargin(){
  const value=Number(overviewActiveModel()?.canvas_margin ?? 32);
  return Number.isFinite(value) ? Math.max(0,Math.min(96,value)) : 32;
}

function overviewVisibleLayout(zones){
  const visible = (zones||[])
    .filter(zone=>zone.visible!==false && zone.layout)
    .map(zone=>({...zone, layout:{...zone.layout}}));

  if(!visible.length)return [];

  return visible.map(zone=>{
    const layout=zone.layout;
    const px=Number(layout.x||0)*OVERVIEW_VIEWPORT.unitX;
    const py=Number(layout.y||0)*OVERVIEW_VIEWPORT.unitY;
    const pw=Number(layout.w||1)*OVERVIEW_VIEWPORT.unitX
      -OVERVIEW_VIEWPORT.gap;
    const ph=Number(layout.h||1)*OVERVIEW_VIEWPORT.unitY
      -OVERVIEW_VIEWPORT.gap;

    return {
      ...zone,
      viewport:{px,py,pw,ph}
    };
  });
}

function overviewWidgetTitle(widget){
  const official=overviewCache?.widget_catalog?.find(w=>w.id===widget?.id&&w.provider===widget.provider);
  return official&&widget.title===official.title?window.PCCI18n.t(official.title):widget?.title;
}

// Known official script upgrades must retain the user's title, settings and layout.
// Reverse only presentation wrappers to match the previous canonical source.
function overviewLegacyWidgetSource(script){
  return String(script||"").replace(/pcc\.t\(('(?:[^'\\]|\\.)*')\)/g,"$1")
    .replace("pcc.t('Latència {value} ms',{value:Number(r.ping_ms).toFixed(1)})","'Latència '+Number(r.ping_ms).toFixed(1)+' ms'")
    .replace("date.toLocaleString(pcc.locale)","date.toLocaleString('ca-ES')")
    .replaceAll("pcc.t(r.value)","r.value")
    .replaceAll("pcc.display(r.value)","r.value")
    .replaceAll("pcc.t(v||'No verificat')","v||'No verificat'")
    .replace("pcc.t(rows[0]?.value||'Sense dades')","rows[0]?.value||'Sense dades'")
    .replace("r.label+' '+pcc.t('historial real')","r.label+' historial real'")
    .replace("r.label+' '+'historial real'","r.label+' historial real'")
    .replace("pcc.t('{count} discos',{count:r.member_count})+' · '+r.health","r.member_count+' discos · '+r.health")
    .replace("pcc.t('{percent}% ocupat',{percent:r.usage_percent})","r.usage_percent+'% ocupat'")
    .replace("'Ús compartit'+' · '+r.pool","'Ús compartit · '+r.pool");
}
function overviewWidgetDefinition(zone){
  const widget=zone?.config?.widget;
  if(!widget)return widget;
  const official=overviewCache?.widget_catalog?.find(w=>w.id===widget.id);
  if(official?.js&&widget.id===widget.provider&&widget.js===overviewLegacyWidgetSource(official.js))return {...widget,js:official.js};
  if(official?.html&&widget.id===widget.provider&&((widget.provider==="overview.resources"&&(widget.js?.includes("const sorted=[...valid]")||widget.js?.includes("const history=new Map();function render(rows)")||widget.js?.includes("const a=document.createElement(\'article\'),h=document.createElement(\'header\')")))||(widget.provider==="overview.deployments"&&widget.js?.includes("td.className=/^(Validat|Al dia)"))||(widget.provider==="overview.infrastructure"&&widget.js?.includes("Serveis disponibles"))))return {...widget,html:official.html,css:official.css,js:official.js};
  if(official?.html&&widget.id===widget.provider&&["overview.io","overview.traffic"].includes(widget.provider)&&widget.js?.includes("const points=new Map()")&&widget.js?.includes("Suma dels elements seleccionats"))return {...widget,html:official.html,css:official.css,js:official.js};
  if(widget.id==="disks.temperature"&&official?.html&&widget.js?.includes("Ús compartit")&&!widget.js.includes("member_count")&&widget.js.includes("const disk=document.createElement('div')"))return {...widget,html:official.html,css:official.css,js:official.js};
  if(official?.html && widget.id===widget.provider && widget.js?.includes("const a=document.createElement(\'article\'),h=document.createElement(\'header\')") && widget.css?.startsWith("main{display:grid;gap:6px;padding:4px}article{min-width:0}") && widget.html==="<main></main>")return {...widget,html:official.html,css:official.css,js:official.js};
  if(official?.html&&widget.id===widget.provider&&widget.provider==="overview.capacity"&&widget.js===official.js&&widget.css?.startsWith("main{display:grid;gap:6px;padding:4px}"))return {...widget,css:official.css};
  return typeof widget.html!=="string"&&official?.html?{...official,...widget}:widget;
}
function overviewBackupAge(timestamp){const seconds=Math.max(0,Date.now()/1000-timestamp);return seconds<3600?window.PCCI18n.t("Fa {count} min",{count:Math.floor(seconds/60)}):seconds<86400?window.PCCI18n.t("Fa {count} h",{count:Math.floor(seconds/3600)}):window.PCCI18n.t("Fa {count} d",{count:Math.floor(seconds/86400)});}
function overviewWidgetContent(zone){
  if(typeof overviewWidgetDefinition(zone)?.html==="string")return `<iframe class="pcc-programmable-widget" data-programmable-widget="${esc(zone.id)}" sandbox="allow-scripts" title="${esc(overviewWidgetTitle(zone.config.widget))}" style="border:0;width:100%;height:100%;min-height:0;display:block;pointer-events:${overviewCustomize?"none":"auto"}"></iframe>`;
  const rows=zone.widgets||[];
  const provider=zone.config?.widget?.provider;
  if(provider==="projects.pending")return rows.map(r=>`<div class="overview-widget"><span>${esc(["pending","unknown","empty"].includes(r.id)?window.PCCI18n.t(r.label):r.label)}</span><strong>${esc(overviewWidgetValueText(provider,r.value,window.PCCI18n.t))}</strong></div>`).join("")||'<span class="ow-good" data-i18n="Cap acció pendent">Cap acció pendent</span>';
  if(["proxy.domains","backups.coverage"].includes(provider)){if(rows.some(r=>r.id==="pending"))return '<span class="overview-muted" data-i18n="Consultant dades…">Consultant dades…</span>';return rows.map(r=>`<div class="ow-detail-row"><i class="ow-dot ${r.status==="OK"?"good":r.status==="Crític"?"bad":"warn"}"></i><span>${esc(r.label)}</span><strong>${esc(provider==="backups.coverage"?(r.latest?overviewBackupAge(r.latest):window.PCCI18n.t("Sense còpia verificada"))+(r.status==="Desconegut"?" · "+window.PCCI18n.t("No verificat"):r.status==="Avís"?" · "+window.PCCI18n.t("En termini"):""):r.summary||r.value)}</strong></div>`).join("")||'<span class="ow-good">'+(provider==="proxy.domains"?window.PCCI18n.t("Cap domini amb incidències detectades"):window.PCCI18n.t("Cap backup planificat detectat"))+'</span>';}
  if(provider==="overview.attention"){if(rows.some(r=>r.id==="pending"))return '<span class="overview-muted" data-i18n="Consultant incidències…">Consultant incidències…</span>';return rows.map(r=>`<div class="overview-widget"><span>${esc(r.label)}<small style="display:block;opacity:.65">${esc(r.source.split(".")[0])}</small></span><strong class="${r.status==="Crític"?"ow-bad":"ow-warn"}">${esc(overviewWidgetValueText(r.source||provider,r.summary,window.PCCI18n.t))}</strong></div>`).join("")||'<span class="ow-good" data-i18n="Cap incidència detectada">Cap incidència detectada</span>';}
  const valid=rows.filter(r=>!["pending","unknown","empty"].includes(r.id));
  const healthy=r=>r.value==="En execució"||String(r.value).startsWith("OK ·");
  const problems=valid.filter(r=>!healthy(r));
  const tone=r=>healthy(r)?"good":/Crític|Aturada|No saludable/.test(r.value)?"bad":"warn";
  if(!["apps.status","containers.pressure","disks.temperature","disks.health"].includes(provider)||!valid.length)
    return rows.map(r=>`<div class="overview-widget"><span>${esc(["pending","unknown","empty"].includes(r.id)?window.PCCI18n.t(r.label):r.label)}</span><strong>${esc(overviewWidgetValueText(provider,overviewMetricValue(r),window.PCCI18n.t))}</strong></div>`).join("");
  const detail=valid.map(r=>`<div class="ow-detail-row"><i class="ow-dot ${tone(r)}"></i><span>${esc(r.label)}</span><strong>${esc(overviewWidgetValueText(provider,r.value,window.PCCI18n.t))}</strong></div>`).join("");
  return `<div class="ow-summary"><div><strong>${valid.length}</strong><small title="${esc(window.PCCI18n.t("Monitoritzats"))}">${esc(window.PCCI18n.t(zone.config.widget.only_problems?"Resultats":"Total"))}</small></div><div class="ow-good"><strong>${valid.length-problems.length}</strong><small data-i18n="Correctes">Correctes</small></div><div class="${problems.length?"ow-warn":""}"><strong>${problems.length}</strong><small data-i18n="Revisar">Revisar</small></div></div>
    <div class="ow-track"><i style="width:${100*(valid.length-problems.length)/valid.length}%"></i></div>
    <div class="ow-issues">${problems.slice(0,2).map(r=>`<div class="ow-detail-row"><i class="ow-dot ${tone(r)}"></i><span>${esc(r.label)}</span><strong>${esc(overviewWidgetValueText(provider,r.summary||r.value,window.PCCI18n.t))}</strong></div>`).join("")||'<span class="ow-good" data-i18n="Cap incidència detectada">Cap incidència detectada</span>'}</div>
    <button class="mini-btn ow-detail-button" data-widget-detail="${esc(zone.id)}">${esc(window.PCCI18n.t("Veure detall · {count}",{count:valid.length}))}</button>
    <template data-widget-detail-content="${esc(zone.id)}">${detail}</template>`;
}

function overviewZoneHtml(zone,journey){
  const layout=zone.layout||{x:0,y:0,w:2,h:1};
  const viewport=zone.viewport||{
    px:Number(layout.x||0)*OVERVIEW_VIEWPORT.unitX,
    py:Number(layout.y||0)*OVERVIEW_VIEWPORT.unitY,
    pw:Number(layout.w||1)*OVERVIEW_VIEWPORT.unitX
      -OVERVIEW_VIEWPORT.gap,
    ph:Number(layout.h||1)*OVERVIEW_VIEWPORT.unitY
      -OVERVIEW_VIEWPORT.gap
  };
  const feature=zone.feature||{};
  const status=feature.enabled===false
    ? "disabled"
    : feature.technical_state||feature.status;
  const widgets=zone.widgets||[];
  const setupItem=(journey?.items||[]).find(item=>item.id===zone.feature_id);
  const setupLabel=setupItem?.action_label||`Configurar ${zone.label||featureLabel(zone.feature_id)}`;

  return `
    <article class="overview-zone ${esc(zone.size)} ${zone.type==="widget"?"ow-card":""}"
             data-zone="${esc(zone.id)}"
             data-feature="${esc(zone.feature_id)}"
             data-outside-margin="${overviewRectViolatesCanvasMargin(layout) ? "true" : "false"}"
             style="--px:${viewport.px}px;--py:${viewport.py}px;--pw:${viewport.pw}px;--ph:${viewport.ph}px;--zone-accent:${/^#[0-9a-f]{6}$/i.test(zone.config?.accent||"")?zone.config.accent:"transparent"}">
      ${overviewActiveModel()?.renderer==="none"?"":`<i class="zone-connector top" data-side="top"></i>
      <i class="zone-connector right" data-side="right"></i>
      <i class="zone-connector bottom" data-side="bottom"></i>
      <i class="zone-connector left" data-side="left"></i>`}

      <header class="overview-zone-head" ${zone.type==="widget"?'style="box-sizing:border-box;height:30px;min-height:30px;max-height:30px;flex:0 0 30px;padding:4px 8px;background:transparent;gap:6px;align-items:center"':""}>
        <div style="min-width:0">
          <h2 ${zone.type==="widget"?'data-i18n-preserve':""} ${zone.type==="widget"?'style="font-size:14px;line-height:18px;margin:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"':""} title="${esc(overviewWidgetTitle(zone.config?.widget)||zone.label||featureLabel(zone.feature_id))}">${esc(overviewWidgetTitle(zone.config?.widget)||zone.label||featureLabel(zone.feature_id))}</h2>
          ${zone.type==="widget"?"":`<span>${esc(featureLabel(zone.feature_id))}</span>`}
        </div>
        ${zone.type==="widget"?`<span style="flex:none;font-size:12px;color:${widgets.some(r=>r.status==="Crític")?"#f87171":widgets.some(r=>r.status==="Avís"||r.status==="Desconegut")?"#f4c56a":widgets.length&&widgets.every(r=>r.status==="OK"||r.status==="En execució")?"#65d6a0":"#94a3b8"}" title="${esc(pccDisplayMessage(status||"Desconegut"))}">●</span>`:overviewBadge(status)}
      </header>

      <div class="overview-zone-body">
        ${
          zone.type==="widget" ? overviewWidgetContent(zone) : widgets.length
            ? widgets.map(widget=>`
                <div class="overview-widget">
                  <span>${esc(widget.label)}</span>
                  <strong>${esc(overviewMetricValue(widget))}</strong>
                </div>
              `).join("")
            : `<div class="overview-muted" data-i18n="Sense widgets disponibles.">Sense widgets disponibles.</div>`
        }
      </div>

      ${
        status==="not_configured" && setupItem?.action
          ? `<button class="action-btn overview-configure"
                     data-open-system-setup="${esc(zone.feature_id)}">
               ${esc(setupLabel)} →
             </button>`
          : ""
      }

      <div class="overview-zone-actions">
        ${zone.type==="widget" ? `<button class="mini-btn" data-widget-edit="${esc(zone.id)}" data-i18n="Configurar / exportar">Configurar / exportar</button>` : ""}
        <button class="mini-btn" data-zone-layout="${esc(zone.id)}">${Number(layout.w.toFixed(2))}×${Number(layout.h.toFixed(2))}</button>
        <button class="mini-btn" data-zone-color="${esc(zone.id)}" data-i18n="Color">Color</button>
        <button class="mini-btn" data-zone-connect-selected="${esc(zone.id)}" hidden style="display:none" data-i18n="Connectar">Connectar</button>
        <button class="mini-btn" data-zone-disconnect="${esc(zone.id)}" data-i18n="Desconnectar">Desconnectar</button>
        <button class="mini-btn" data-zone-remove="${esc(zone.id)}" data-i18n="Treure">Treure</button>
      </div>
      <i class="overview-resize-handle n" data-resize-zone="${esc(zone.id)}" data-resize-edge="n"></i>
      <i class="overview-resize-handle e" data-resize-zone="${esc(zone.id)}" data-resize-edge="e"></i>
      <i class="overview-resize-handle s" data-resize-zone="${esc(zone.id)}" data-resize-edge="s"></i>
      <i class="overview-resize-handle w" data-resize-zone="${esc(zone.id)}" data-resize-edge="w"></i>
      <i class="overview-resize-handle ne" data-resize-zone="${esc(zone.id)}" data-resize-edge="ne"></i>
      <i class="overview-resize-handle nw" data-resize-zone="${esc(zone.id)}" data-resize-edge="nw"></i>
      <i class="overview-resize-handle se" data-resize-zone="${esc(zone.id)}" data-resize-edge="se"></i>
      <i class="overview-resize-handle sw" data-resize-zone="${esc(zone.id)}" data-resize-edge="sw"></i>
    </article>`;
}

function overviewAvailableZones(data){
  const visible=new Set((data?.zones||[])
    .filter(zone=>zone.visible!==false && zone.type!=="widget")
    .map(zone=>zone.feature_id));
  const states=data?.feature_states||overviewCache?.feature_states||{};
  return Object.entries(states)
    .filter(([featureId,state])=>
      featureId!=="overview"
      && !visible.has(featureId)
      && state?.enabled
    )
    .map(([featureId,state])=>({
      feature_id:featureId,
      label:featureLabel(featureId),
      state,
      default_zone:{
        id:`zone-${featureId}`,
        type:"feature",
        feature_id:featureId,
        section_id:"main",
        size:"medium",
        visible:true,
        config:{}
      }
    }));
}

function overviewCanvasLocalPoint(clientRect){
  const canvas=document.getElementById("overviewCanvas");
  if(!canvas)return {x:0,y:0};
  const canvasRect=canvas.getBoundingClientRect();
  return {
    x:clientRect.left+clientRect.width/2-canvasRect.left+canvas.scrollLeft,
    y:clientRect.top+clientRect.height/2-canvasRect.top+canvas.scrollTop
  };
}

function overviewCanvasLocalRect(clientRect){
  const canvas=document.getElementById("overviewCanvas");
  if(!canvas)return {x:clientRect.x,y:clientRect.y,w:clientRect.w,h:clientRect.h};
  const canvasRect=canvas.getBoundingClientRect();
  return {
    x:clientRect.x-canvasRect.left+canvas.scrollLeft,
    y:clientRect.y-canvasRect.top+canvas.scrollTop,
    w:clientRect.w,
    h:clientRect.h
  };
}

function overviewConnectorPoint(zoneId,side,tempRects={}){
  if(overviewDrag?.zoneId===zoneId && overviewDrag.ghost){
    const connector=overviewDrag.ghost.querySelector(`.zone-connector.${side}`);
    if(connector)return overviewCanvasLocalPoint(connector.getBoundingClientRect());
  }
  const temp=tempRects[zoneId];
  if(temp)return overviewSidePoint(temp,side);
  const zone=document.querySelector(`[data-zone="${CSS.escape(zoneId)}"]`);
  const connector=zone?.querySelector(`.zone-connector.${side}`);
  if(connector)return overviewCanvasLocalPoint(connector.getBoundingClientRect());
  if(zone)return overviewSidePoint(overviewClientRect(zone.getBoundingClientRect()),side,true);
  return null;
}

function overviewConnectionPathFromPoints(p1,p2){
  const horizontal=Math.abs(p1.x-p2.x)>=Math.abs(p1.y-p2.y);
  if(horizontal){
    const mx=(p1.x+p2.x)/2;
    return `M ${p1.x} ${p1.y} C ${mx} ${p1.y}, ${mx} ${p2.y}, ${p2.x} ${p2.y}`;
  }
  const my=(p1.y+p2.y)/2;
  return `M ${p1.x} ${p1.y} C ${p1.x} ${my}, ${p2.x} ${my}, ${p2.x} ${p2.y}`;
}

function overviewConnectionPath(connection,tempRects={}){
  const p1=overviewConnectorPoint(connection.zone_a,connection.side_a,tempRects);
  const p2=overviewConnectorPoint(connection.zone_b,connection.side_b,tempRects);
  if(!p1 || !p2)return "";
  return overviewConnectionPathFromPoints(p1,p2);
}

function overviewDraftConnections(){
  const connections=[...(overviewActiveModel()?.connections||[])];
  if(!overviewDrag?.zoneId)return connections;
  return connections.filter(connection=>{
    if(connection.zone_a!==overviewDrag.zoneId && connection.zone_b!==overviewDrag.zoneId)
      return true;
    if(!overviewDrag.target?.valid)return false;
    return overviewConnectionExists([connection],{
      zone_a:overviewDrag.target.zone,
      side_a:overviewDrag.target.side,
      zone_b:overviewDrag.zoneId,
      side_b:overviewDrag.target.sourceSide
    });
  });
}

function overviewRenderConnections(preview=null){
  const svg=document.querySelector(".overview-connections");
  if(!svg)return;
  if(overviewActiveModel()?.renderer==="none"){svg.innerHTML="";return;}
  const canvas=document.getElementById("overviewCanvas");
  if(canvas){const width=Math.max(canvas.clientWidth,...(overviewActiveModel()?.zones||[]).filter(z=>z.visible!==false).map(z=>overviewViewportForRect(overviewLogicalRect(z)).px+overviewViewportForRect(overviewLogicalRect(z)).pw+overviewCanvasMargin()));const height=Math.max(canvas.clientHeight,OVERVIEW_VIEWPORT.height,...(overviewActiveModel()?.zones||[]).filter(z=>z.visible!==false).map(z=>overviewViewportForRect(overviewLogicalRect(z)).py+overviewViewportForRect(overviewLogicalRect(z)).ph+overviewCanvasMargin()));svg.setAttribute("viewBox",`0 0 ${width} ${height}`);svg.style.width=width+"px";svg.style.height=height+"px";}
  const tempRects=overviewDrag?.tempRects||{};
  const draftConnections=overviewDraftConnections();
  const paths=(draftConnections||[]).map(connection=>{
    const d=overviewConnectionPath(connection,tempRects);
    return d ? `<path class="overview-connection-line" d="${d}"/>` : "";
  });
  if(preview){
    const d=overviewConnectionPath(preview,tempRects);
    if(d)paths.push(`<path class="overview-connection-line preview" d="${d}"/>`);
  }
  svg.innerHTML=paths.join("");
}

function overviewScheduleConnectionRender(preview=null){
  requestAnimationFrame(()=>{
    overviewRenderConnections(preview);
    requestAnimationFrame(()=>overviewRenderConnections(preview));
  });
}

function overviewSidePoint(rect,side,client=false){
  const x=Number(rect.x ?? rect.px ?? 0);
  const y=Number(rect.y ?? rect.py ?? 0);
  const w=Number(rect.w ?? rect.pw ?? 0);
  const h=Number(rect.h ?? rect.ph ?? 0);
  const point = side==="top" ? {x:x+w/2,y}
    : side==="bottom" ? {x:x+w/2,y:y+h}
    : side==="left" ? {x,y:y+h/2}
    : {x:x+w,y:y+h/2};
  if(!client)return point;
  const canvas=document.getElementById("overviewCanvas");
  if(!canvas)return point;
  const canvasRect=canvas.getBoundingClientRect();
  return {
    x:point.x-canvasRect.left+canvas.scrollLeft,
    y:point.y-canvasRect.top+canvas.scrollTop
  };
}

function overviewModelFromDom(){
  const source=overviewActiveModel();
  if(!source)return null;
  return {
    schema_version:source.schema_version,
    renderer:source.renderer,
    positioning:source.positioning||"free",
    canvas_margin:Number(source.canvas_margin ?? 32),
    sections:source.sections,
    zones:source.zones.map(zone=>({
      id:zone.id,
      type:zone.type,
      feature_id:zone.feature_id,
      section_id:zone.section_id,
      size:zone.size,
      visible:zone.visible,
      config:zone.config||{},
      ...(zone.x!==undefined && zone.x!==null ? {x:zone.x} : {}),
      ...(zone.y!==undefined && zone.y!==null ? {y:zone.y} : {}),
      ...(zone.w!==undefined && zone.w!==null ? {w:zone.w} : {}),
      ...(zone.h!==undefined && zone.h!==null ? {h:zone.h} : {})
    })),
    connections:source.connections
  };
}

async function saveOverviewModel(model){
  const response=await fetch("/api/overview",{
    method:"PUT",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify(model)
  });
  const data=await response.json();
  if(!response.ok || !data.ok)
    throw new Error(data.error||"Overview API");
  overviewCache=data;
  return data;
}

async function loadOverview(){
  await loadFeatureState();
  const response=await pageRead("/api/overview",{cache:"no-store"});
  if(!response.ok)throw new Error("Overview API");
  if(currentPage!=="overview")return;
  const previous=overviewCache;
  overviewCache=await response.json();
  for(const zone of overviewCache.zones||[]){if((zone.config?.widget?.provider?.startsWith("disks.")||["overview.attention","backups.coverage","projects.pending","network.interfaces","proxy.domains","overview.infrastructure","overview.resources","overview.capacity","overview.ssl","overview.zfs","overview.io","overview.traffic","overview.internet","overview.deployments"].includes(zone.config?.widget?.provider))){const old=previous?.zones?.find(z=>z.id===zone.id);if(old&&JSON.stringify(old.config)===JSON.stringify(zone.config))zone.widgets=old.widgets;}}
  onboardingJourneyCache=overviewCache.onboarding||onboardingJourneyCache;
  updateSystemSetupIndicator(onboardingJourneyCache);
  if(!overviewCustomize&&!updateOverviewLive())renderOverview();
  refreshOverviewDiskWidgets();
  refreshOverviewModuleWidgets();
}

function updateOverviewLive(){
  if(currentPage!=="overview"||overviewCustomize||!document.getElementById("overviewCanvas"))return false;
  const zones=overviewVisibleLayout(overviewCache?.zones||[]);
  const nodes=[...document.querySelectorAll("#overviewCanvas .overview-zone[data-zone]")];
  if(nodes.length!==zones.length||zones.some(z=>!nodes.some(n=>n.dataset.zone===z.id)))return false;
  for(const zone of zones){
    const node=nodes.find(n=>n.dataset.zone===zone.id);
    const tmp=document.createElement("template");tmp.innerHTML=overviewZoneHtml(zone,overviewCache.onboarding).trim();
    const fresh=tmp.content.firstElementChild;
    for(const selector of [".overview-zone-head",".overview-zone-body"]){
      const target=node.querySelector(selector),next=fresh.querySelector(selector);
      if(!target||!next)continue;
      if(target.querySelector("[data-programmable-widget]")&&next.querySelector("[data-programmable-widget]"))continue;
      if(target.innerHTML!==next.innerHTML){const scroll=target.scrollTop;target.innerHTML=next.innerHTML;target.scrollTop=scroll;}
    }
  }
  mountProgrammableWidgets();wireOverviewWidgetEditor();return true;
}

async function refreshOverviewDiskWidgets(){
  const model=overviewCache;
  if(!model?.zones?.some(z=>z.type==="widget"&&z.visible!==false&&z.config?.widget?.provider?.startsWith("disks.")))return;
  try{
    const response=await fetch("/api/overview/widgets/disks",{cache:"no-store"});
    const data=await response.json();
    if(!response.ok||!data.ok||overviewCache!==model)return;
    for(const zone of model.zones)if(data.zones[zone.id])zone.widgets=data.zones[zone.id];
    if(!overviewCustomize&&currentPage==="overview")updateOverviewLive();
  }catch(error){console.warn("Overview disks",error);}
}

function renderOverview(){
  const data=overviewActiveModel();
  const zones=data?.zones||[];
  const renderer=data?.renderer||"physical";
  const positioning=data?.positioning||"free";
  const visibleZones=overviewVisibleLayout(zones);
  const journey=data?.onboarding;

  setHead(
    "Overview",
    "Zones connectables amb widgets interns i integracions opcionals.",
    [
      renderer==="none" ? "Sense enllaços" :
      renderer==="physical" ? "Physical connectors" :
      renderer==="magnetic" ? "Magnetic connectors" :
      "Technical dock",
      positioning==="free" ? "Posicionament lliure" : "Posicionament sticky",
      overviewCustomize ? "Personalitzant" : "Mode normal"
    ]
  );

  document.getElementById("content").innerHTML=`
    ${journey?.prominent?systemSetupHtml(journey,{embedded:true}):""}
    <section class="connectable-overview ${esc(renderer)} ${overviewCustomize?"customizing":"operational"} ${journey?.prominent?"guidance-prominent":""}">
      <div class="overview-workbench">
        ${overviewCustomize ? `<aside class="zone-library" id="overviewZoneLibrary" ${overviewLibraryOpen?"":"hidden"}>
          <h2 data-i18n="Amplia el teu Control Center">Amplia el teu Control Center</h2>
          <p data-i18n="Arrossega una Zone opcional cap al sistema. Afegir-la no configura automàticament cap provider.">Arrossega una Zone opcional cap al sistema. Afegir-la no configura automàticament cap provider.</p>
          <div class="zone-library-list">
            <h3 data-i18n="Widgets">Widgets</h3>
            ${(overviewCache?.widget_catalog||[]).map(widget=>`<button class="zone-library-item" data-widget-add="${esc(widget.id)}">${esc(window.PCCI18n.t(widget.title))}</button>`).join("")}
            <button class="action-btn" id="overviewWidgetImport" data-i18n="Importar / crear widget">Importar / crear widget</button><button class="action-btn" id="overviewWidgetExample" data-i18n="Exportar exemple SDK">Exportar exemple SDK</button><button class="action-btn" id="overviewCapabilityExplorer" data-i18n="Explorar dades / SDK">Explorar dades / SDK</button>
            <h3 data-i18n="Zones">Zones</h3>
            ${
              overviewAvailableZones(data).length
                ? overviewAvailableZones(data).map(item=>`
                    <button class="zone-library-item"
                            data-add-zone="${esc(item.feature_id)}"
                            draggable="false">
                      <strong>${esc(item.label)}</strong>
                      <span>${esc(overviewStatusLabel(item.state?.technical_state))}</span>
                    </button>
                  `).join("")
                : `<div class="overview-muted">No hi ha Zones pendents d'afegir.</div>`
            }
          </div>
        </aside>` : ""}

        <div class="overview-canvas-wrap">
          <div id="overviewCanvas"
               class="overview-canvas"
               data-renderer="${esc(renderer)}">
            <svg class="overview-connections"
                 viewBox="0 0 1600 900"
                 preserveAspectRatio="none"
                 aria-hidden="true"></svg>
            <div id="overviewSnap" class="overview-snap"></div>
            <div class="overview-zones">
              ${visibleZones.map(zone=>overviewZoneHtml(zone,journey)).join("")}
            </div>
          </div>
        </div>
      </div>
    </section>`;

  if(!onboardingActive)document.getElementById("summary").insertAdjacentHTML("beforeend",`<div class="overview-controls" style="display:flex;align-items:center;gap:6px;margin:0;flex-wrap:wrap">
        
        ${overviewCustomize ? `
          <button class="action-btn" id="overviewLibraryToggle" aria-expanded="${overviewLibraryOpen}" data-i18n="Biblioteca">Biblioteca</button>
          <label>
            Estil
            <select id="overviewRenderer">
              <option value="none" ${renderer==="none"?"selected":""} data-i18n="Sense enllaços">Sense enllaços</option>
              <option value="physical" ${renderer==="physical"?"selected":""} data-i18n="Physical">Physical</option>
              <option value="magnetic" ${renderer==="magnetic"?"selected":""} data-i18n="Magnetic">Magnetic</option>
              <option value="technical" ${renderer==="technical"?"selected":""} data-i18n="Technical">Technical</option>
            </select>
          </label>
          <label>
            Posicionament
            <select id="overviewPositioning">
              <option value="free" ${positioning==="free"?"selected":""} data-i18n="Lliure">Lliure</option>
              <option value="sticky" ${positioning==="sticky"?"selected":""} data-i18n="Sticky">Sticky</option>
            </select>
          </label>
          <label>
            Marge del llenç
            <input id="overviewCanvasMargin"
                   type="number"
                   min="0"
                   max="96"
                   step="1"
                   list="overviewCanvasMarginPresets"
                   value="${esc(data.canvas_margin ?? 32)}">
            <datalist id="overviewCanvasMarginPresets">
              <option value="0"></option>
              <option value="8"></option>
              <option value="16"></option>
              <option value="24"></option>
              <option value="32"></option>
            </datalist>
          </label>
        ` : ""}
      ${overviewCustomize ? `<button class="action-btn" id="overviewCancel" data-i18n="Cancel·lar">Cancel·lar</button>` : ""}
        <button class="action-btn primary" id="overviewCustomize" ${journey?.prominent?"hidden":""}>
          ${overviewCustomize?"Desar":"Personalitzar Overview"}
        </button>
      </div>`);
  bindSystemSetupInteractions(()=>renderOverview());
  bindSystemSetupLinks();
  document.getElementById("overviewCustomize")?.addEventListener("click",async ()=>{
    if(overviewCustomize)await overviewSaveDesignMode();
    else overviewStartDesignMode();
  });
  document.getElementById("overviewCancel")?.addEventListener("click",overviewCancelDesignMode);
  document.getElementById("overviewRenderer")?.addEventListener("change",event=>{
    overviewDraft.renderer=event.target.value;
    overviewMarkDraftDirty();
    renderOverview();
  });
  document.getElementById("overviewPositioning")?.addEventListener("change",event=>{
    overviewDraft.positioning=event.target.value;
    overviewMarkDraftDirty();
    renderOverview();
  });
  document.getElementById("overviewCanvasMargin")?.addEventListener("change",event=>{
    overviewDraft.canvas_margin=Math.max(0,Math.min(96,Number(event.target.value||0)));
    overviewMarkDraftDirty();
    renderOverview();
  });

  document.getElementById("overviewLibraryToggle")?.addEventListener("click",()=>{overviewLibraryOpen=!overviewLibraryOpen;document.getElementById("overviewZoneLibrary").hidden=!overviewLibraryOpen;document.getElementById("overviewLibraryToggle").setAttribute("aria-expanded",String(overviewLibraryOpen));});
  wireOverviewInteractions();
  wireOverviewWidgetEditor();
  mountProgrammableWidgets();
  overviewScheduleConnectionRender();
}


document.addEventListener("change",event=>{
  if(!event.target.matches("[data-pcc-locale]"))return;
  queueMicrotask(()=>{
    if(currentPage==="overview")renderOverview();
    else if(currentPage==="settings"){
      // Re-render the read-only settings panels immediately, but never discard
      // unsaved credentials, prepared SSH commands or an active dialog.
      const ssh=document.getElementById("sshWizard");
      if(!document.getElementById("setupAutomaticUrl")&&!document.getElementById("setupProxmoxUrl")&&(!ssh||ssh.hidden)&&!document.querySelector("dialog[open]"))renderSettings();
    }
  });
});
window.addEventListener("message",event=>{
  if(overviewCustomize||event.data?.type!=="pcc-widget-navigate")return;
  const frame=Array.from(document.querySelectorAll("[data-programmable-widget]")).find(f=>f.contentWindow===event.source);
  const zone=overviewActiveModel()?.zones?.find(z=>z.id===frame?.dataset.programmableWidget);
  const row=zone?.widgets?.find(r=>r.id===event.data.id);
  if(zone?.config?.widget?.provider==="apps.status"&&row?.ct!=null)openInstalledApp(row.ct,row.name);
});
// Widget values are presentation only: retain raw rows, selection IDs, status
// comparisons and user-defined names. This helper also runs inside the iframe.
function overviewWidgetValueText(provider,value,t){
  if(typeof value!=="string")return value;
  if(/^Pendent (?:d['’]|de )integració$/i.test(value.trim()))return t("Pendent d’integració");
  const sslDays=provider==="overview.ssl"&&value.match(/^(\d+) dies$/);
  if(sslDays){const count=Number(sslDays[1]);return t(count===1?"{count} dia":"{count} dies",{count});}
  const latency=provider==="overview.internet"&&value.match(/^Latència ([\d.,]+) ms$/);
  if(latency)return t("Latència {value} ms",{value:latency[1]});
  const states=["OK","Crític","Avís","Desconegut","En execució","Aturada","Parcial","No saludable"];
  const parts=value.split(" · ");
  if(parts.length>1&&states.includes(parts[0])){
    return parts.map((part,index)=>{
      if(index===0||["Sense dades","Font no disponible"].includes(part))return t(part);
      const metric=part.match(/^(Disc|Lliure|Serveis aprox\.) (.+)$/);
      return metric?t(metric[1])+" "+metric[2]:part;
    }).join(" · ");
  }
  return t(value);
}

// Compatibility for persisted official templates that predate the widget SDK
// translations. Only visit their known presentation nodes; never translate
// app, project, domain, disk or interface names, or rewrite saved widget code.
function localizeOfficialWidgetDom(root,provider,t,valueText){
  const rates=provider==="overview.io"||provider==="overview.traffic";
  const rateLabels=["Lectura","Escriptura","↓ Recepció","↑ Enviament","Recepció","Enviament","Suma dels elements seleccionats","Historial disponible · fins a 30 min","Sense dades"];
  const appStates=["En execució","Aturada","Parcial","No saludable","Desconegut"];
  const genericStates=["Crític","Avís","Desconegut","No disponibles","Sense dades","Sense coincidències","Pendent d’integració","Últim test","Sense resultat complet","Fonts de monitorització disponibles","Serveis disponibles","Pools ONLINE"];
  const selector=rates?"main .pair *,main > span,main > small,main > div,main span,main small":
    provider==="apps.status"?"main button small,main article small,main .status,main":
    provider==="overview.ssl"?"main header span,main .good,main .warn,main .bad,main .unknown":
    provider==="overview.internet"?"main small,main .muted,main article div":
    provider==="disks.temperature"?"main small,main .disk b":
    "main .good,main .warn,main .bad,main .unknown,main .muted";
  for(const node of root.querySelectorAll(selector)){
    if(node.children.length||node.closest(".detail")&&rates)continue;
    const raw=node.textContent, key=raw.trim();
    let translated=key;
    if(/^Pendent (?:d['’]|de )integració$/i.test(key)){
      translated=t("Pendent d’integració");
    }else if(rates){
      if(rateLabels.includes(key))translated=t(key);
    }else if(provider==="apps.status"){
      const bullet=key.match(/^●\s*(.+)$/);
      if(bullet&&appStates.includes(bullet[1]))translated="● "+t(bullet[1]);
      else if(appStates.includes(key)||key==="Selecciona fins a 3 aplicacions a Configurar.")translated=t(key);
    }else if(provider==="overview.ssl"){
      if(/^\d+ dies$/.test(key)||["Caducat","Sense certificat","Caducitat no verificada",...genericStates].includes(key))translated=valueText(provider,key,t);
    }else if(provider==="overview.internet"){
      if(/^Latència [\d.,]+ ms$/.test(key)||["↓ Descàrrega","↑ Pujada",...genericStates].includes(key))translated=valueText(provider,key,t);
    }else if(provider==="disks.temperature"){
      const usage=key.match(/^([\d.,]+)% ocupat( · RAW)?$/);
      const shared=key.match(/^Ús compartit · (.+)$/);
      const members=key.match(/^(.+ · )(\d+) discos( · .+)$/);
      if(usage)translated=t("{percent}% ocupat",{percent:usage[1]})+(usage[2]||"");
      else if(shared)translated=t("Ús compartit")+" · "+shared[1];
      else if(members)translated=members[1]+t("{count} discos",{count:Number(members[2])})+members[3];
      else if(key==="Ocupació no disponible")translated=t(key);
    }else if(genericStates.includes(key)||/^(Crític|Avís|Desconegut) · /.test(key)){
      translated=valueText(provider,key,t);
    }
    if(translated!==key)node.textContent=raw.replace(key,()=>translated);
  }
}

function mountProgrammableWidgets(){
  const model=overviewActiveModel();
  document.querySelectorAll("[data-programmable-widget]").forEach(frame=>{
    const zone=model.zones.find(z=>z.id===frame.dataset.programmableWidget);
    if(!zone)return;
    const widget=overviewWidgetDefinition(zone);
    const encode=value=>JSON.stringify(value).replace(/</g,"\\u003c");
    const officialPresentation=widget.id===widget.provider&&widget.html==="<main></main>"&&(overviewCache?.widget_catalog||[]).some(w=>w.id===widget.id&&w.provider===widget.provider);
    const payload={locale:window.PCCI18n.locale,messages:window.PCCI18n.catalogs[window.PCCI18n.locale],rows:zone.widgets||[],settings:{selection:widget.selection,warning:widget.warning,critical:widget.critical},provider:widget.provider,officialPresentation};
    const signature=JSON.stringify([widget.html,widget.css,widget.js,widget.provider,payload.settings,payload.locale,officialPresentation]);
    const snapshot=JSON.stringify(payload.rows);
    if(frame._pccSignature===signature){
      if(frame._pccSnapshot!==snapshot){frame._pccSnapshot=snapshot;frame.contentWindow.postMessage({type:"pcc-widget-data",rows:payload.rows},"*");}
      return;
    }
    frame._pccSignature=signature;frame._pccSnapshot=snapshot;
    frame.onload=()=>{const current=overviewActiveModel()?.zones?.find(z=>z.id===frame.dataset.programmableWidget);if(current)frame.contentWindow.postMessage({type:"pcc-widget-data",rows:current.widgets||[]},"*");};
    const bootstrap="const data="+encode(payload)+";const listeners=new Set();window.pcc=Object.freeze({data:()=>Promise.resolve(data.rows),subscribe:fn=>{listeners.add(fn);return ()=>listeners.delete(fn)},settings:()=>data.settings,locale:data.locale,t:(key,params)=>{const value=Object.hasOwn(data.messages,key)?data.messages[key]:key;return params?value.replace(/\\{(\\w+)\\}/g,(m,k)=>Object.hasOwn(params,k)?String(params[k]):m):value},display:value=>("+overviewWidgetValueText.toString()+")(data.provider,value,window.pcc.t),provider:data.provider,navigate:id=>parent.postMessage({type:'pcc-widget-navigate',id},'*')});window.addEventListener('message',e=>{if(e.source!==parent||e.data?.type!=='pcc-widget-data'||!Array.isArray(e.data.rows)||JSON.stringify(data.rows)===JSON.stringify(e.data.rows))return;data.rows=e.data.rows;for(const fn of listeners)try{fn(data.rows)}catch(err){console.error(err)}});";
    const presentation=officialPresentation?"\n("+function(localize,valueText){
      const root=document;
      const sdk=pcc;
      const update=()=>{if(root.body?.isConnected)localize(root,sdk.provider,sdk.t,valueText);};
      const observer=new MutationObserver(update);
      observer.observe(root.body,{subtree:true,childList:true,characterData:true});
      window.addEventListener("pagehide",()=>observer.disconnect(),{once:true});
      update();
    }.toString()+")("+localizeOfficialWidgetDom.toString()+","+overviewWidgetValueText.toString()+");":"";
    const script=bootstrap+presentation+"\n"+(widget.js||"");
    frame.srcdoc='<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:; connect-src \'none\'; form-action \'none\'; base-uri \'none\'"><style>html,body{margin:0;min-width:0;min-height:0}body{color:#e5edf8;font:13px system-ui}html{scrollbar-width:thin;scrollbar-color:#40536a transparent;color-scheme:dark}*,*::before,*::after{box-sizing:border-box}'+(widget.css||"").replace(/<\/style/gi,"<\\/style")+'</style>'+widget.html+'<script>'+script.replace(/<\/script/gi,"<\\/script")+'</script>';
  });
}

function overviewWidgetInstanceId(){
  const bytes=new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return "widget-"+Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("");
}

function wireOverviewWidgetEditor(){
  document.querySelectorAll("[data-widget-detail]").forEach(button=>button.onclick=()=>{
    const zone=overviewActiveModel()?.zones?.find(z=>z.id===button.dataset.widgetDetail);
    const template=document.querySelector(`[data-widget-detail-content="${CSS.escape(button.dataset.widgetDetail)}"]`);
    if(!zone||!template)return;
    const dialog=document.createElement("dialog");dialog.className="ow-detail-dialog";
    const title=document.createElement("h2");title.textContent=overviewWidgetTitle(zone.config.widget);title.setAttribute('data-i18n-preserve','');dialog.append(title);
    const body=document.createElement("div");body.className="ow-detail-list";body.append(template.content.cloneNode(true));dialog.append(body);
    const close=document.createElement("button");close.className="action-btn";close.textContent=window.PCCI18n.t("Tancar");close.onclick=()=>dialog.close();dialog.append(close);
    document.body.append(dialog);dialog.addEventListener("close",()=>dialog.remove(),{once:true});dialog.showModal();
  });
  if(!overviewCustomize)return;
  const catalog=overviewCache?.widget_catalog||[];
  async function edit(initial,zoneId){
    const dialog=document.createElement("dialog");
    dialog.style.cssText="max-width:min(680px,90vw);width:100%;padding:20px;background:#111b2b;color:#e5edf8;border:1px solid #35465e;border-radius:12px;color-scheme:dark";
    dialog.innerHTML='<h2 data-i18n="Definició del widget">Definició del widget</h2><p data-i18n="Modifica o importa el JSON. Els canvis es desen amb l’Overview.">Modifica o importa el JSON. Els canvis es desen amb l’Overview.</p><textarea data-i18n-title="JSON del widget" rows="14" style="width:100%;box-sizing:border-box;background:#0d1421;color:#e5edf8;border:1px solid #35465e;padding:10px"></textarea><p role="alert"></p><button class="action-btn" data-save data-i18n="Aplicar">Aplicar</button> <button class="action-btn" data-export data-i18n="Exportar JSON">Exportar JSON</button> <button class="action-btn" data-cancel data-i18n="Cancel·lar">Cancel·lar</button>';
    const input=dialog.querySelector("textarea"), error=dialog.querySelector("[role=alert]");
    input.setAttribute("aria-label",window.PCCI18n.t("JSON del widget"));
    input.value=initial?JSON.stringify(initial,null,2):"";
    const file=document.createElement("input");file.type="file";file.accept=".json,.pccwidget,application/json";file.setAttribute("aria-label",window.PCCI18n.t("Importar fitxer de widget"));
    file.onchange=async()=>{try{const selected=file.files[0];if(!selected)return;if(selected.size>65536)throw Error("Fitxer massa gran");const value=JSON.parse(await selected.text());if(!value.provider||!value.id)throw Error("Cal un fitxer de widget, no el kit SDK");input.value=JSON.stringify(value,null,2);error.textContent="";}catch(e){error.textContent=pccDisplayMessage(e.message);}};
    input.before(file);
    const refreshLabel=document.createElement("label");
    refreshLabel.style.cssText="display:flex;align-items:center;gap:8px;margin:10px 0";
    refreshLabel.textContent=window.PCCI18n.t("Refresc (segons)");
    const refreshInput=document.createElement("input");refreshInput.type="number";refreshInput.step="1";refreshInput.max="3600";refreshInput.style.width="90px";
    function syncRefresh(){try{const w=JSON.parse(input.value);refreshInput.min=["overview.resources","overview.traffic","network.interfaces"].includes(w.provider)?"1":["overview.traffic","overview.io","overview.resources","network.interfaces","overview.internet"].includes(w.provider)?"5":"30";refreshInput.value=w.refresh_seconds??60;}catch(e){}}
    refreshInput.oninput=()=>{try{const w=JSON.parse(input.value);w.refresh_seconds=Number(refreshInput.value);input.value=JSON.stringify(w,null,2);error.textContent="";}catch(e){error.textContent=pccDisplayMessage(e.message);}};
    input.addEventListener("input",syncRefresh);file.addEventListener("change",()=>{const f=file.files[0];if(f)f.text().then(()=>setTimeout(syncRefresh,0));});
    refreshLabel.append(refreshInput);input.before(refreshLabel);syncRefresh();

    const sslPicker=document.createElement("fieldset");
    sslPicker.style.cssText="margin:8px 0;display:grid;gap:5px";
    sslPicker.innerHTML='<legend data-i18n="Filtre de certificats SSL">Filtre de certificats SSL</legend><label>'+esc(window.PCCI18n.t("Caducitat propera: menys de"))+' <input type="number" min="1" max="3650" step="1" style="width:70px" data-ssl-days> '+esc(window.PCCI18n.t("dies"))+'</label>';
    const sslOptions=[["expired","Caducats"],["expiring","A punt de caducar"],["missing","Sense certificat"],["unknown","Caducitat no verificada"],["valid","Vigents"]];
    for(const [key,label] of sslOptions){const line=document.createElement("label"),cb=document.createElement("input");cb.type="checkbox";cb.dataset.sslFilter=key;line.append(cb,document.createTextNode(" "+window.PCCI18n.t(label)));sslPicker.append(line);}
    function syncSSL(){try{const w=JSON.parse(input.value);sslPicker.hidden=w.provider!=="overview.ssl";sslPicker.style.display=sslPicker.hidden?"none":"grid";sslPicker.querySelector("[data-ssl-days]").value=w.ssl_days??30;for(const cb of sslPicker.querySelectorAll("[data-ssl-filter]"))cb.checked=(w.ssl_filters??sslOptions.map(o=>o[0])).includes(cb.dataset.sslFilter);}catch(e){}}
    sslPicker.onchange=()=>{try{const w=JSON.parse(input.value);w.ssl_days=Number(sslPicker.querySelector("[data-ssl-days]").value);w.ssl_filters=Array.from(sslPicker.querySelectorAll("[data-ssl-filter]:checked"),cb=>cb.dataset.sslFilter);input.value=JSON.stringify(w,null,2);error.textContent="";}catch(e){error.textContent=pccDisplayMessage(e.message);}};
    input.before(sslPicker);input.addEventListener("input",syncSSL);file.addEventListener("change",()=>{const f=file.files[0];if(f)f.text().then(()=>setTimeout(syncSSL,0));});syncSSL();
    if(initial?.id==="apps.status"){
      const picker=document.createElement("fieldset");picker.innerHTML="<legend data-i18n=\"Aplicacions a seguir (màxim 3)\">Aplicacions a seguir (màxim 3)</legend>";
      picker.style.cssText="max-height:180px;overflow:auto;margin:8px 0";
      const chosen=new Set(initial.selection||[]);
      for(const option of overviewCache?.widget_app_options||[]){
        const label=document.createElement("label");label.style.display="block";
        const cb=document.createElement("input");cb.type="checkbox";cb.checked=chosen.has(option.id)||chosen.has(option.label);
        if(cb.checked){chosen.delete(option.label);chosen.add(option.id);}
        cb.onchange=()=>{if(cb.checked&&chosen.size>=3){cb.checked=false;return;}if(cb.checked)chosen.add(option.id);else chosen.delete(option.id);try{const w=JSON.parse(input.value);w.selection=[...chosen];input.value=JSON.stringify(w,null,2);}catch(e){error.textContent=pccDisplayMessage(e.message);}};
        label.append(cb,document.createTextNode(" "+option.label+" · "+option.id.split("/")[0]));picker.append(label);
      }
      input.before(picker);
    }
    document.body.append(dialog);
    dialog.addEventListener("close",()=>dialog.remove(),{once:true});
    dialog.querySelector("[data-cancel]").onclick=()=>dialog.close();
    async function validate(){
      const response=await fetch("/api/overview/widgets/validate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(JSON.parse(input.value))});
      const result=await response.json();
      if(!response.ok||!result.ok)throw Error(result.error||"Widget invàlid");
      return result.widget;
    }
    dialog.querySelector("[data-export]").onclick=async()=>{
      try{
        const widget=await validate();
        const url=URL.createObjectURL(new Blob([JSON.stringify(widget,null,2)],{type:"application/json"}));
        const link=document.createElement("a");link.href=url;link.download=widget.id+".json";link.click();URL.revokeObjectURL(url);
      }catch(e){error.textContent=pccDisplayMessage(e.message);}
    };
    dialog.querySelector("[data-save]").onclick=async()=>{
      try{
        const widget=await validate();
        const feature=({"overview.capacity":"disks","overview.zfs":"disks","overview.io":"disks","overview.ssl":"proxy","overview.traffic":"network","overview.internet":"network","overview.deployments":"projects"}[widget.provider] || widget.provider.split(".")[0]);
        const zones=overviewDraft.zones;
        const existing=zones.find(z=>z.id===zoneId);
        if(existing){
          existing.config={widget};existing.feature_id=feature;existing.label=widget.title;
        }else{
          const rects=zones.filter(z=>z.visible!==false).map(overviewLogicalRect);
          let rect=null;
          for(let y=0;y<5&&!rect;y++)for(let x=0;x<8&&!rect;x++){
            const candidate={x,y,w:2,h:1};
            if(overviewWithinCanvasBounds(candidate)&&!overviewRectViolatesCanvasMargin(candidate)&&!rects.some(r=>overviewRectsOverlap(r,candidate)))rect=candidate;
          }
          if(!rect)throw Error("No hi ha espai lliure al llenç. Mou o redimensiona les zones.");
          zones.push({id:overviewWidgetInstanceId(),type:"widget",feature_id:feature,section_id:"main",size:"medium",visible:true,config:{widget},...rect,label:widget.title,feature:overviewCache.feature_states?.[feature],widgets:[]});
        }
        overviewApplyDraftLayout(overviewDraft);overviewMarkDraftDirty();dialog.close();renderOverview();
      }catch(e){error.textContent=pccDisplayMessage(e.message);}
    };
    dialog.showModal();
  }
  document.querySelectorAll("[data-widget-add]").forEach(b=>{
    b.addEventListener("pointerdown",event=>startOverviewDrag(event,b.dataset.widgetAdd,true));
    b.onclick=event=>{if(event.detail===0)edit(catalog.find(w=>w.id===b.dataset.widgetAdd));};
  });
  document.querySelectorAll("[data-widget-edit]").forEach(b=>b.onclick=()=>edit(overviewWidgetDefinition(overviewDraft.zones.find(z=>z.id===b.dataset.widgetEdit)),b.dataset.widgetEdit));
  const example={schema_version:1,id:"custom.apps",title:"Apps · Widget extern",provider:"apps.status",selection:[],html:"<main id='items'></main>",css:"main{display:grid;gap:8px}article{padding:8px;background:#243348;border-radius:6px}",js:"pcc.data().then(rows=>{for(const row of rows.slice(0,3)){const el=document.createElement('article');el.textContent=row.label+' · '+row.value;document.querySelector('#items').append(el)}})"};
  document.getElementById("overviewWidgetImport")?.addEventListener("click",()=>edit(example));
  document.getElementById("overviewCapabilityExplorer")?.addEventListener("click",()=>{
    const dialog=document.createElement("dialog");dialog.className="ow-detail-dialog";
    dialog.style.cssText="background:#111b2b;color:#e5edf8;border:1px solid #34465c;width:min(760px,90vw);max-height:85vh;overflow:auto";
    const title=document.createElement("h2");title.textContent=window.PCCI18n.t("Capacitats dels widgets");dialog.append(title);
    const description=document.createElement("p");description.textContent=window.PCCI18n.t("Selecciona un proveïdor. Les dades reals corresponen als widgets presents a l’Overview; afegeix-ne un i desa per consultar-ne les dades.");dialog.append(description);
    const catalog=overviewCache?.widget_catalog||[];
    const select=document.createElement("select");
    for(const w of catalog){const option=document.createElement("option");option.value=w.provider;option.textContent=w.provider+" · "+window.PCCI18n.t(w.title);select.append(option)}
    dialog.append(select);
    const pre=document.createElement("pre");pre.style.cssText="white-space:pre-wrap;overflow-wrap:anywhere;max-height:45vh;overflow:auto";dialog.append(pre);
    const snapshot=()=>{const zones=overviewCache?.zones||[];return catalog.map(w=>({provider:w.provider,definition:w,samples:[...(overviewCache?.widget_samples?.[w.provider]?[{selection:[],rows:overviewCache.widget_samples[w.provider]}]:[]),...zones.filter(z=>z.config?.widget?.provider===w.provider).map(z=>({selection:z.config.widget.selection||[],rows:z.widgets||[]}))]}))};
    const show=()=>{const item=snapshot().find(x=>x.provider===select.value);pre.textContent=JSON.stringify(item||{},null,2)};
    select.onchange=show;show();
    const refresh=document.createElement("button");refresh.className="action-btn";refresh.textContent=window.PCCI18n.t("Consultar dades dels mòduls");refresh.onclick=async()=>{refresh.disabled=true;try{await refreshOverviewModuleWidgets(true);show();}finally{refresh.disabled=false;}};dialog.append(refresh);
    const download=document.createElement("button");download.className="action-btn";download.textContent=window.PCCI18n.t("Exportar kit SDK per a IA");
    download.onclick=()=>{
      const kit={sdk_version:1,instructions:"Create a single portable JSON widget using schema_version, id, title, provider, selection, html, css, js. Import it in PCC Overview. Use native HTML/CSS/JS. pcc.data() returns a Promise of provider rows; pcc.subscribe(callback) receives changed snapshots; pcc.settings() returns selection and thresholds; pcc.provider identifies the provider; pcc.navigate(id) opens a matching installed app. No external network or direct server access. Render text using textContent. Missing values are unknown, not zero. Samples may be filtered or absent; do not assume unavailable providers are implemented. Output only the widget definition, not the SDK kit.",example,capabilities:snapshot()};
      const url=URL.createObjectURL(new Blob([JSON.stringify(kit,null,2)],{type:"application/json"}));const link=document.createElement("a");link.href=url;link.download="pcc-widget-sdk.json";link.click();URL.revokeObjectURL(url);
    };dialog.append(download);
    const close=document.createElement("button");close.className="action-btn";close.textContent=window.PCCI18n.t("Tancar");close.onclick=()=>dialog.close();dialog.append(close);dialog.addEventListener("close",()=>dialog.remove());document.body.append(dialog);dialog.showModal();
  });
  document.getElementById("overviewWidgetExample")?.addEventListener("click",()=>{
    const url=URL.createObjectURL(new Blob([JSON.stringify(example,null,2)],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download="pcc-widget-example.json";link.click();URL.revokeObjectURL(url);
  });
}

let overviewLibraryOpen=false;
function wireOverviewInteractions(){
  document.querySelectorAll("[data-zone-layout]").forEach(button=>button.onclick=()=>{
    const zone=overviewActiveModel().zones.find(z=>z.id===button.dataset.zoneLayout);
    if(!zone||!overviewCustomize)return;
    const rect=overviewLogicalRect(zone);
    const dialog=document.createElement("dialog");dialog.className="ow-detail-dialog";
    dialog.innerHTML='<h2 data-i18n="Dimensions">Dimensions</h2><form><label>'+esc(window.PCCI18n.t("Amplada"))+' <input name="w" type="number" min="1" max="12" step="any" required></label> × <label>'+esc(window.PCCI18n.t("Alçada"))+' <input name="h" type="number" min="1" max="12" step="any" required></label><p class="overview-muted" role="alert"></p><button class="action-btn primary" type="submit" data-i18n="Aplicar">Aplicar</button> <button class="action-btn" type="button" data-i18n="Cancel·lar">Cancel·lar</button></form>';
    const form=dialog.querySelector("form");form.elements.w.value=rect.w;form.elements.h.value=rect.h;
    form.querySelector('[type="button"]').onclick=()=>dialog.close();
    form.onsubmit=e=>{e.preventDefault();const w=Number(form.elements.w.value),h=Number(form.elements.h.value);const next={...rect,w,h};if((w!==rect.w||h!==rect.h)&&!overviewCanPlaceRect(next,zone.id)){form.querySelector('[role="alert"]').textContent=window.PCCI18n.t("No hi ha prou espai en aquesta posició. Mou el widget o tria una mida menor.");return;}const model=overviewModelFromDom();const target=model.zones.find(z=>z.id===zone.id);Object.assign(target,next);overviewDraft=overviewApplyDraftLayout(model);overviewMarkDraftDirty();dialog.close();renderOverview();};
    dialog.addEventListener("close",()=>dialog.remove());document.body.append(dialog);dialog.showModal();
  });
  document.querySelectorAll("[data-zone-color]").forEach(button=>button.onclick=()=>{
    const zone=overviewActiveModel().zones.find(z=>z.id===button.dataset.zoneColor);
    if(!zone||!overviewCustomize)return;
    const dialog=document.createElement("dialog");dialog.className="ow-detail-dialog";
    dialog.innerHTML='<h2 data-i18n="Color del widget">Color del widget</h2><form><p><label>Color <input name="accent" type="color"></label> <label><input name="neutral" type="checkbox"> Sense accent</label></p><button class="action-btn primary" type="submit" data-i18n="Aplicar">Aplicar</button> <button class="action-btn" type="button" data-i18n="Cancel·lar">Cancel·lar</button></form>';
    const form=dialog.querySelector("form");
    const ids=new Set(overviewColorSelection.has(zone.id)?overviewColorSelection:[zone.id]);
    if(ids.size>1)dialog.querySelector("h2").textContent=window.PCCI18n.t("Color de {count} widgets",{count:ids.size});
    form.elements.accent.value=zone.config?.accent||"#60a5fa";
    form.elements.neutral.checked=!zone.config?.accent;
    form.elements.accent.oninput=()=>{form.elements.neutral.checked=false;};
    form.querySelector('[type="button"]').onclick=()=>dialog.close();
    form.onsubmit=e=>{e.preventDefault();for(const target of overviewDraft.zones){if(!ids.has(target.id))continue;target.config={...target.config};if(form.elements.neutral.checked)delete target.config.accent;else target.config.accent=form.elements.accent.value;}overviewMarkDraftDirty();dialog.close();renderOverview();};
    dialog.addEventListener("close",()=>dialog.remove());document.body.append(dialog);dialog.showModal();
  });
  document.querySelectorAll("[data-zone-connect-selected]").forEach(button=>button.onclick=event=>{event.stopPropagation();const connection=overviewSelectedConnection();if(!connection)return;overviewDraft.connections=[...(overviewDraft.connections||[]),connection];overviewMarkDraftDirty();overviewPaintColorSelection();overviewScheduleConnectionRender();});
  document.querySelectorAll("[data-zone-disconnect]").forEach(button=>{
    button.onclick=event=>{
      event.stopPropagation();
      const model=overviewModelFromDom();
      const zoneId=button.dataset.zoneDisconnect;
      model.connections=model.connections.filter(connection=>
        connection.zone_a!==zoneId && connection.zone_b!==zoneId
      );
      overviewDraft=overviewApplyDraftLayout(model);
      overviewMarkDraftDirty();
      renderOverview();
    };
  });

  document.querySelectorAll("[data-zone-remove]").forEach(button=>{
    button.onclick=event=>{
      event.stopPropagation();
      const zoneId=button.dataset.zoneRemove;
      overviewColorSelection.delete(zoneId);
      
      const model=overviewModelFromDom();
      model.zones=model.zones.filter(zone=>zone.id!==zoneId);
      model.connections=model.connections.filter(connection=>
        connection.zone_a!==zoneId && connection.zone_b!==zoneId
      );
      overviewDraft=overviewApplyDraftLayout(model);
      overviewMarkDraftDirty();
      renderOverview();
    };
  });

  if(!overviewCustomize)return;

  overviewPaintColorSelection();
  document.querySelectorAll(".overview-zone").forEach(zone=>{
    zone.addEventListener("pointerdown",event=>{
      if(event.target.closest("button"))return;
      if(event.target.closest(".overview-resize-handle"))return;
      startOverviewDrag(event,zone.dataset.zone,false);
    });
  });

  document.querySelectorAll("[data-resize-zone]").forEach(handle=>{
    handle.addEventListener("pointerdown",event=>{
      startOverviewResize(event,handle.dataset.resizeZone,handle.dataset.resizeEdge);
    });
  });

  document.querySelectorAll("[data-add-zone]").forEach(zone=>{
    zone.addEventListener("pointerdown",event=>{
      startOverviewDrag(event,zone.dataset.addZone,true);
    });
  });
}

function overviewSizeUnits(size){
  return {
    compact:{w:1,h:1},
    medium:{w:2,h:1},
    large:{w:2,h:2}
  }[size||"medium"]||{w:2,h:1};
}

function overviewZoneUnits(zone){
  const units=overviewSizeUnits(zone?.size);
  return {
    w:Number(zone?.w ?? zone?.layout?.w ?? units.w),
    h:Number(zone?.h ?? zone?.layout?.h ?? units.h)
  };
}

function overviewLogicalRect(zone){
  const layout=zone?.layout||{};
  const units=overviewZoneUnits(zone);
  return {
    x:Number(layout.x ?? 0),
    y:Number(layout.y ?? 0),
    w:Number(layout.w ?? units.w),
    h:Number(layout.h ?? units.h)
  };
}

function overviewRectsOverlap(left,right){
  // Compare rendered rectangles, not the invisible trailing grid gutter.
  const a=overviewViewportForRect(left),b=overviewViewportForRect(right);
  const epsilon=0.01;
  return a.px < b.px+b.pw-epsilon && a.px+a.pw > b.px+epsilon
    && a.py < b.py+b.ph-epsilon && a.py+a.ph > b.py+epsilon;
}

function overviewCandidateRect(targetZone,targetSide,draggedSize){
  const target=overviewLogicalRect(targetZone);
  const size=draggedSize||{w:2,h:1};
  const offsetX=overviewRoundLogical((target.w-size.w)/2);
  const offsetY=overviewRoundLogical((target.h-size.h)/2);

  if(targetSide==="right")
    return {x:target.x+target.w,y:target.y+offsetY,w:size.w,h:size.h};
  if(targetSide==="left")
    return {x:target.x-size.w,y:target.y+offsetY,w:size.w,h:size.h};
  if(targetSide==="bottom")
    return {x:target.x+offsetX,y:target.y+target.h,w:size.w,h:size.h};
  return {x:target.x+offsetX,y:target.y-size.h,w:size.w,h:size.h};
}

function overviewConnectionPorts(connections,ignoredZoneIds=[]){
  const ignored=new Set(Array.isArray(ignoredZoneIds)?ignoredZoneIds:[ignoredZoneIds]);
  const ports=new Set();
  (connections||[]).forEach(connection=>{
    if(
      ignored.size
      && (ignored.has(connection.zone_a) || ignored.has(connection.zone_b))
    )return;
    ports.add(`${connection.zone_a}:${connection.side_a}`);
    ports.add(`${connection.zone_b}:${connection.side_b}`);
  });
  return ports;
}

function overviewCanPlaceRect(rect,zoneIds=[]){
  const ignored=new Set(Array.isArray(zoneIds)?zoneIds:[zoneIds]);
  if(!overviewWithinCanvasBounds(rect))return false;
  return !(overviewActiveModel()?.zones||[]).some(zone=>{
    if(zone.visible===false || ignored.has(zone.id) || !zone.layout)return false;
    return overviewRectsOverlap(rect,overviewLogicalRect(zone));
  });
}

function overviewWithinCanvasBounds(rect){
  const margin=overviewCanvasMargin();
  const canvas=document.getElementById("overviewCanvas");
  const width=canvas?.clientWidth||OVERVIEW_VIEWPORT.width;
  const height=Math.max(canvas?.clientHeight||0,canvas?.scrollHeight||0,OVERVIEW_VIEWPORT.height);
  const viewport=overviewViewportForRect(rect);
  return viewport.px>=margin-0.01
    && viewport.py>=margin-0.01
    && viewport.px+viewport.pw<=width-margin+0.01
    && viewport.py+viewport.ph<=height-margin+0.01;
}

function overviewRectViolatesCanvasMargin(rect){
  return !overviewWithinCanvasBounds({
    x:Number(rect?.x ?? 0),
    y:Number(rect?.y ?? 0),
    w:Number(rect?.w ?? 1),
    h:Number(rect?.h ?? 1)
  });
}

function overviewViewportForRect(rect){
  return {
    px:rect.x*OVERVIEW_VIEWPORT.unitX,
    py:rect.y*OVERVIEW_VIEWPORT.unitY,
    pw:rect.w*OVERVIEW_VIEWPORT.unitX-OVERVIEW_VIEWPORT.gap,
    ph:rect.h*OVERVIEW_VIEWPORT.unitY-OVERVIEW_VIEWPORT.gap
  };
}

function overviewLayoutOrigin(){
  return {x:0,y:0};
}

function overviewRoundLogical(value){
  return Math.round(Number(value||0)*4)/4;
}

function overviewLogicalRectFromCanvasRect(rect){
  const origin=overviewLayoutOrigin();
  return {
    x:overviewRoundLogical(
      origin.x+rect.x/OVERVIEW_VIEWPORT.unitX
    ),
    y:overviewRoundLogical(
      origin.y+rect.y/OVERVIEW_VIEWPORT.unitY
    ),
    w:overviewRoundLogical(
      (rect.w+OVERVIEW_VIEWPORT.gap)/OVERVIEW_VIEWPORT.unitX
    ),
    h:overviewRoundLogical(
      (rect.h+OVERVIEW_VIEWPORT.gap)/OVERVIEW_VIEWPORT.unitY
    )
  };
}

function overviewCurrentDragRect(){
  if(!overviewDrag?.ghost)return null;
  const rect=overviewCanvasLocalRect(
    overviewClientRect(overviewDrag.ghost.getBoundingClientRect())
  );
  const free=(overviewActiveModel()?.positioning||"free")==="free";
  const logical=free?{x:rect.x/OVERVIEW_VIEWPORT.unitX,y:rect.y/OVERVIEW_VIEWPORT.unitY}:overviewLogicalRectFromCanvasRect(rect);
  const size=overviewZoneUnits(overviewDrag.zone);
  const canvas=document.getElementById("overviewCanvas");
  const margin=overviewCanvasMargin();
  const minX=margin/OVERVIEW_VIEWPORT.unitX,minY=margin/OVERVIEW_VIEWPORT.unitY;
  const maxX=((canvas?.clientWidth||OVERVIEW_VIEWPORT.width)-margin+OVERVIEW_VIEWPORT.gap)/OVERVIEW_VIEWPORT.unitX-size.w;
  const candidate={x:Math.max(minX,Math.min(logical.x,maxX)),y:Math.max(minY,logical.y),w:size.w,h:size.h};
  if(!free)return candidate;
  const xs=[candidate.x],ys=[candidate.y];
  for(const zone of overviewActiveModel()?.zones||[]){
    if(zone.id===overviewDrag.zoneId||zone.visible===false||!zone.layout)continue;
    const r=overviewLogicalRect(zone);
    for(const x of [r.x,r.x+r.w,r.x-size.w])if(Math.abs(x-candidate.x)*OVERVIEW_VIEWPORT.unitX<=48)xs.push(x);
    for(const y of [r.y,r.y+r.h,r.y-size.h])if(Math.abs(y-candidate.y)*OVERVIEW_VIEWPORT.unitY<=48)ys.push(y);
  }
  const options=[];
  for(const x of xs)for(const y of ys){const next={...candidate,x,y};if(overviewCanPlaceRect(next,overviewDrag.zoneId))options.push(next);}
  options.sort((a,b)=>Math.hypot((a.x-logical.x)*OVERVIEW_VIEWPORT.unitX,(a.y-logical.y)*OVERVIEW_VIEWPORT.unitY)-Math.hypot((b.x-logical.x)*OVERVIEW_VIEWPORT.unitX,(b.y-logical.y)*OVERVIEW_VIEWPORT.unitY));
  return options[0]||candidate;
}

function overviewFinalDropRect(drag){
  if(!drag)return null;
  if((overviewActiveModel()?.positioning||"free")==="sticky" && drag.target?.valid)
    return drag.target.candidate;
  return drag.currentRect||overviewCurrentDragRect();
}

function overviewConnectionExists(connections,connection){
  return (connections||[]).some(item=>
    (
      item.zone_a===connection.zone_a
      && item.side_a===connection.side_a
      && item.zone_b===connection.zone_b
      && item.side_b===connection.side_b
    )
    || (
      item.zone_a===connection.zone_b
      && item.side_a===connection.side_b
      && item.zone_b===connection.zone_a
      && item.side_b===connection.side_a
    )
  );
}

function overviewZoneDraft(id,fromLibrary){
  if(!fromLibrary)
    return overviewActiveModel()?.zones?.find(zone=>zone.id===id)||null;
  const widget=(overviewCache?.widget_catalog||[]).find(w=>w.id===id);
  if(widget)return {id:overviewWidgetInstanceId(),type:"widget",feature_id:({"overview.capacity":"disks","overview.zfs":"disks","overview.io":"disks","overview.ssl":"proxy","overview.traffic":"network","overview.internet":"network","overview.deployments":"projects"}[widget.provider] || widget.provider.split(".")[0]),section_id:"main",size:"medium",visible:true,config:{widget},label:widget.title,widgets:[]};
  return {
    id:`zone-${id}`,
    type:"feature",
    feature_id:id,
    section_id:"main",
    size:"medium",
    visible:true,
    config:{},
    label:featureLabel(id),
    feature:{technical_state:"not_configured"},
    widgets:[]
  };
}

function overviewBounds(rects){
  const left=Math.min(...rects.map(rect=>rect.x));
  const top=Math.min(...rects.map(rect=>rect.y));
  const right=Math.max(...rects.map(rect=>rect.x+rect.w));
  const bottom=Math.max(...rects.map(rect=>rect.y+rect.h));
  return {x:left,y:top,w:right-left,h:bottom-top};
}

function overviewRectGap(a1,a2,b1,b2){
  if(a2 < b1)return b1-a2;
  if(b2 < a1)return a1-b2;
  return 0;
}

function overviewShiftRect(rect,dx,dy){
  return {x:rect.x+dx,y:rect.y+dy,w:rect.w,h:rect.h};
}

function overviewClientRect(rect){
  return {x:rect.left,y:rect.top,w:rect.width,h:rect.height};
}

function overviewCreateGhost(event,drag){
  const source=event.currentTarget;
  const draft=overviewZoneDraft(drag.id,drag.fromLibrary);
  if(!draft)return;

  const sourceRect=overviewClientRect(source.getBoundingClientRect());
  const logicalRect=drag.fromLibrary
    ? {x:0,y:0,...overviewZoneUnits(draft)}
    : overviewLogicalRect(draft);

  drag.zoneId=draft.id;
  drag.zone=draft;
  drag.sourceEl=source;
  drag.sourceRect=sourceRect;
  drag.logicalRect=logicalRect;
  drag.startX=event.clientX;
  drag.startY=event.clientY;
  drag.currentX=event.clientX;
  drag.currentY=event.clientY;
  drag.offsetX=event.clientX-sourceRect.x;
  drag.offsetY=event.clientY-sourceRect.y;
  drag.tempRects={};

  const ghost=document.createElement("article");
  ghost.className=`overview-zone overview-drag-ghost ${esc(draft.size||"medium")}`;
  ghost.dataset.dragGhost="true";
  ghost.dataset.ghostZone=draft.id;
  ghost.style.width=`${sourceRect.w}px`;
  ghost.style.minHeight=`${sourceRect.h}px`;
  ghost.innerHTML=drag.fromLibrary ? `
    <i class="zone-connector top" data-side="top"></i>
    <i class="zone-connector right" data-side="right"></i>
    <i class="zone-connector bottom" data-side="bottom"></i>
    <i class="zone-connector left" data-side="left"></i>
    <header class="overview-zone-head">
      <div>
        <h2>${esc(draft.label||featureLabel(drag.id))}</h2>
        <span data-i18n="Feature → Zone → Widgets">Feature → Zone → Widgets</span>
      </div>
      ${overviewBadge("not_configured")}
    </header>
    <div class="overview-zone-body">
      <div class="overview-muted" data-i18n="Configuració pendent.">Configuració pendent.</div>
    </div>` : source.innerHTML;

  document.body.appendChild(ghost);
  drag.ghost=ghost;
  source.classList.add("drag-source");
  overviewMoveGhost(event.clientX,event.clientY);
}

function overviewMoveGhost(clientX,clientY){
  if(!overviewDrag?.ghost)return;
  overviewDrag.currentX=clientX;
  overviewDrag.currentY=clientY;
  const left=clientX-overviewDrag.offsetX;
  const top=clientY-overviewDrag.offsetY;
  overviewDrag.ghost.style.left=`${left}px`;
  overviewDrag.ghost.style.top=`${top}px`;
  overviewDrag.tempRects={
    [overviewDrag.zoneId]:overviewCanvasLocalRect({
      x:left,
      y:top,
      w:overviewDrag.sourceRect.w,
      h:overviewDrag.sourceRect.h
    })
  };
  overviewDrag.currentRect=overviewCurrentDragRect();
}

function overviewClearDragVisuals(){
  document.querySelectorAll(".overview-zone")
    .forEach(zone=>zone.classList.remove("snap-target"));
  document.querySelectorAll(".zone-connector")
    .forEach(connector=>connector.classList.remove("hot","source-hot"));
  const snap=document.getElementById("overviewSnap");
  if(snap){
    snap.className="overview-snap";
    snap.removeAttribute("style");
    snap.textContent="";
  }
}

function overviewShowSnapPreview(target,rect,valid){
  const snap=document.getElementById("overviewSnap");
  if(!snap)return;
  const viewport=overviewViewportForRect(rect);
  snap.className=`overview-snap visible ${valid?"":"invalid"}`;
  snap.style.left=`${viewport.px}px`;
  snap.style.top=`${viewport.py}px`;
  snap.style.width=`${viewport.pw}px`;
  snap.style.height=`${viewport.ph}px`;
  snap.textContent=window.PCCI18n.t(valid?(target?"Snap":"Lliure"):"Ocupat");
  if(!target)return;

  const el=document.querySelector(`[data-zone="${CSS.escape(target.zone)}"]`);
  el?.classList.add("snap-target");
  el?.querySelector(`.zone-connector.${target.side}`)?.classList.add("hot");
  overviewDrag?.ghost
    ?.querySelector(`.zone-connector.${target.sourceSide}`)
    ?.classList.add("source-hot");
}

function overviewLibraryDropActive(){
  if(!overviewDrag?.ghost || overviewDrag.fromLibrary)return false;
  const library=document.getElementById("overviewZoneLibrary");
  if(!library)return false;
  const ghost=overviewDrag.ghost.getBoundingClientRect();
  const target=library.getBoundingClientRect();
  const centerX=ghost.left+ghost.width/2;
  const centerY=ghost.top+ghost.height/2;
  return centerX>=target.left
    && centerX<=target.right
    && centerY>=target.top
    && centerY<=target.bottom;
}

function overviewMarkLibraryDrop(active){
  const library=document.getElementById("overviewZoneLibrary");
  library?.classList.toggle("drop-target",!!active);
}

function overviewEdgeProximity(dragRect,targetRect,side){
  const threshold=Math.max(
    132,
    Math.min(240,Math.max(dragRect.w,dragRect.h,targetRect.w,targetRect.h)*0.85),
  );
  let edgeDistance=0;
  let orthogonalGap=0;
  if(side==="right"){
    edgeDistance=Math.abs(dragRect.x-(targetRect.x+targetRect.w));
    orthogonalGap=overviewRectGap(
      dragRect.y,dragRect.y+dragRect.h,targetRect.y,targetRect.y+targetRect.h,
    );
  }else if(side==="left"){
    edgeDistance=Math.abs((dragRect.x+dragRect.w)-targetRect.x);
    orthogonalGap=overviewRectGap(
      dragRect.y,dragRect.y+dragRect.h,targetRect.y,targetRect.y+targetRect.h,
    );
  }else if(side==="bottom"){
    edgeDistance=Math.abs(dragRect.y-(targetRect.y+targetRect.h));
    orthogonalGap=overviewRectGap(
      dragRect.x,dragRect.x+dragRect.w,targetRect.x,targetRect.x+targetRect.w,
    );
  }else{
    edgeDistance=Math.abs((dragRect.y+dragRect.h)-targetRect.y);
    orthogonalGap=overviewRectGap(
      dragRect.x,dragRect.x+dragRect.w,targetRect.x,targetRect.x+targetRect.w,
    );
  }
  const score=edgeDistance+orthogonalGap*0.45;
  return score<=threshold ? score : null;
}

function overviewEvaluateSnap(){
  if(!overviewDrag?.ghost)return null;
  const dragRect=overviewClientRect(overviewDrag.ghost.getBoundingClientRect());
  let best=null;

  (overviewActiveModel()?.zones||[]).forEach(targetZone=>{
    if(targetZone.visible===false || targetZone.id===overviewDrag.zoneId || !targetZone.layout)return;
    const targetEl=document.querySelector(`[data-zone="${CSS.escape(targetZone.id)}"]`);
    if(!targetEl)return;
    const targetRect=overviewClientRect(targetEl.getBoundingClientRect());
    ["right","left","bottom","top"].forEach(side=>{
      const score=overviewEdgeProximity(dragRect,targetRect,side);
      if(score===null)return;
      if(!best || score<best.distance){
        best={
          zone:targetZone.id,
          side,
          sourceZone:overviewDrag.zoneId,
          sourceSide:oppositeOverviewSide(side),
          distance:score
        };
      }
    });
  });

  if(!best)return null;
  const activeConnections=overviewDraftConnections();
  const ports=overviewConnectionPorts(activeConnections);
  const sourcePort=`${best.sourceZone}:${best.sourceSide}`;
  const targetPort=`${best.zone}:${best.side}`;
  const duplicate=overviewConnectionExists(activeConnections,{
    zone_a:best.zone,
    side_a:best.side,
    zone_b:best.sourceZone,
    side_b:best.sourceSide
  });
  if(!duplicate && (ports.has(targetPort) || ports.has(sourcePort)))return null;

  const targetZone=overviewActiveModel()?.zones?.find(zone=>zone.id===best.zone);
  const candidate=overviewCandidateRect(
    targetZone,
    best.side,
    overviewZoneUnits(overviewDrag.zone),
  );
  const finalRect=(overviewActiveModel()?.positioning||"free")==="sticky"
    ? candidate
    : overviewCurrentDragRect();
  const valid=overviewCanPlaceRect(finalRect,overviewDrag.zoneId);
  return {...best,candidate,finalRect,valid};
}

function overviewCompatibleExistingConnections(drag){
  const current=drag.target?.valid ? drag.target.candidate : null;
  if(!current)return [];
  return (overviewCache?.connections||[]).filter(connection=>{
    if(connection.zone_a!==drag.zoneId && connection.zone_b!==drag.zoneId)
      return false;
    const otherId=connection.zone_a===drag.zoneId
      ? connection.zone_b
      : connection.zone_a;
    const ownSide=connection.zone_a===drag.zoneId
      ? connection.side_a
      : connection.side_b;
    const otherSide=connection.zone_a===drag.zoneId
      ? connection.side_b
      : connection.side_a;
    const other=overviewCache.zones.find(zone=>zone.id===otherId);
    if(!other)return false;
    const expected=overviewCandidateRect(other,otherSide,overviewZoneUnits(drag.zone));
    return expected.x===current.x
      && expected.y===current.y
      && ownSide===oppositeOverviewSide(otherSide);
  });
}

async function addOverviewZone(featureId){
  if(!featureId)return;
  const target=(overviewCache?.zones||[]).find(zone=>zone.id==="zone-containers")
    || (overviewCache?.zones||[])[0];
  if(!target)return;
  const candidate=overviewCandidateRect(
    target,
    "right",
    overviewSizeUnits("medium"),
  );
  if(!overviewCanPlaceRect(candidate,`zone-${featureId}`))return;
  await persistOverviewDrop({
    id:featureId,
    fromLibrary:true,
    target:{
      zone:target.id,
      side:"right",
      sourceSide:"left",
      candidate,
      finalRect:candidate,
      valid:true
    },
    currentRect:candidate
  });
}

async function persistOverviewDrop(drag){
  if(!drag)return;
  if(drag.dropToLibrary){
    if(drag.fromLibrary)return;
    const zoneId=drag.zoneId;
    
    const model=overviewModelFromDom();
    model.zones=model.zones.filter(zone=>zone.id!==zoneId);
    model.connections=model.connections.filter(connection=>
      connection.zone_a!==zoneId && connection.zone_b!==zoneId
    );
    overviewDraft=overviewApplyDraftLayout(model);
    overviewMarkDraftDirty();
    renderOverview();
    return;
  }

  const finalRect=overviewFinalDropRect(drag);
  if(!finalRect || !overviewCanPlaceRect(finalRect,drag.zoneId||`zone-${drag.id}`))return;
  const model=overviewModelFromDom();
  let zoneId=drag.zoneId||drag.id;

  if(drag.fromLibrary){
    zoneId=drag.zoneId||`zone-${drag.id}`;
    if(drag.zone?.type==="widget"){
      model.zones.push({...drag.zone,x:finalRect.x,y:finalRect.y});
    }else if(!model.zones.some(zone=>zone.id===zoneId)){
      model.zones.push({
        id:zoneId,
        type:"feature",
        feature_id:drag.id,
        section_id:"main",
        size:"medium",
        visible:true,
        config:{},
        x:finalRect.x,
        y:finalRect.y
      });
    }
  }else{
    const zone=model.zones.find(item=>item.id===zoneId);
    if(zone){
      zone.x=finalRect.x;
      zone.y=finalRect.y;
    }
  }

  model.connections=model.connections.filter(connection=>
    connection.zone_a!==zoneId && connection.zone_b!==zoneId
  );

  if(drag.target?.valid){
    const newConnection={
      zone_a:drag.target.zone,
      side_a:drag.target.side,
      zone_b:zoneId,
      side_b:drag.target.sourceSide,
      anchor:0
    };
    if(!overviewConnectionExists(model.connections,newConnection))
      model.connections.push(newConnection);
  }

  overviewDraft=overviewApplyDraftLayout(model);
  overviewMarkDraftDirty();
  renderOverview();
}

async function persistOverviewDisconnect(drag){
  if(drag.fromLibrary)return;
  const model=overviewModelFromDom();
  model.connections=model.connections.filter(connection=>
    connection.zone_a!==drag.zoneId && connection.zone_b!==drag.zoneId
  );
  await saveOverviewModel(model);
  renderOverview();
}

function overviewResizeCandidate(resize,clientX,clientY){
  const free=(overviewActiveModel()?.positioning||"free")==="free";
  const quantize=free?v=>v:overviewRoundLogical;
  const dx=quantize((clientX-resize.startClientX)/OVERVIEW_VIEWPORT.unitX);
  const dy=quantize((clientY-resize.startClientY)/OVERVIEW_VIEWPORT.unitY);
  const edge=resize.edge||"";
  const start=resize.startRect;
  const clamp=v=>Math.max(1,Math.min(12,v));
  function at(t){
    let {x,y,w,h}=start;
    if(edge.includes("e"))w=clamp(w+dx*t);
    if(edge.includes("s"))h=clamp(h+dy*t);
    if(edge.includes("w")){w=clamp(w-dx*t);x=start.x+start.w-w;}
    if(edge.includes("n")){h=clamp(h-dy*t);y=start.y+start.h-h;}
    return {x:quantize(x),y:quantize(y),w:quantize(w),h:quantize(h)};
  }
  const candidate=at(1);
  if(!free||overviewCanPlaceRect(candidate,resize.zoneId))return candidate;
  // Stop at the nearest legal boundary rather than rejecting the entire resize.
  let lo=0,hi=1,best=resize.lastValidRect||at(0);
  for(let i=0;i<24;i++){
    const mid=(lo+hi)/2,rect=at(mid);
    if(overviewCanPlaceRect(rect,resize.zoneId)){lo=mid;best=rect;}else hi=mid;
  }
  return best;
}

function overviewApplyResizeRect(zoneId,rect){
  const zone=overviewDraft?.zones?.find(item=>item.id===zoneId);
  if(!zone)return;
  zone.x=rect.x;
  zone.y=rect.y;
  zone.w=rect.w;
  zone.h=rect.h;
  zone.layout={...(zone.layout||{}),x:rect.x,y:rect.y,w:rect.w,h:rect.h};

  const element=document.querySelector(`[data-zone="${CSS.escape(zoneId)}"]`);
  const viewport=overviewViewportForRect(rect);
  if(element){
    element.style.setProperty("--px",`${viewport.px}px`);
    element.style.setProperty("--py",`${viewport.py}px`);
    element.style.setProperty("--pw",`${viewport.pw}px`);
    element.style.setProperty("--ph",`${viewport.ph}px`);
  }
}

function startOverviewResize(event,zoneId,edge){
  if(!overviewCustomize || !overviewDraft)return;
  const zone=overviewDraft.zones.find(item=>item.id===zoneId);
  if(!zone)return;
  event.stopPropagation();
  event.preventDefault();
  overviewResize={
    zoneId,
    edge,
    startClientX:event.clientX,
    startClientY:event.clientY,
    startRect:overviewLogicalRect(zone),
    snapshot:cloneOverviewModel(overviewDraft),
    lastValidRect:overviewLogicalRect(zone)
  };
  document.body.classList.add("overview-resizing");
  document.querySelector(`[data-zone="${CSS.escape(zoneId)}"]`)?.classList.add("resizing");
  event.currentTarget?.setPointerCapture?.(event.pointerId);
}

function overviewMoveResize(event){
  if(!overviewResize)return;
  const candidate=overviewResizeCandidate(
    overviewResize,
    event.clientX,
    event.clientY,
  );
  const valid=overviewCanPlaceRect(candidate,overviewResize.zoneId);
  const element=document.querySelector(`[data-zone="${CSS.escape(overviewResize.zoneId)}"]`);
  element?.classList.toggle("resize-invalid",!valid);
  if(!valid)return;
  overviewResize.lastValidRect=candidate;
  overviewApplyResizeRect(overviewResize.zoneId,candidate);
  overviewMarkDraftDirty();
  overviewRenderConnections();
}

function cancelOverviewResize(){
  if(!overviewResize)return;
  overviewDraft=overviewResize.snapshot;
  const zoneId=overviewResize.zoneId;
  overviewResize=null;
  document.body.classList.remove("overview-resizing");
  document.querySelector(`[data-zone="${CSS.escape(zoneId)}"]`)
    ?.classList.remove("resizing","resize-invalid");
  renderOverview();
}

function finishOverviewResize(){
  if(!overviewResize)return;
  const zoneId=overviewResize.zoneId;
  overviewResize=null;
  document.body.classList.remove("overview-resizing");
  document.querySelector(`[data-zone="${CSS.escape(zoneId)}"]`)
    ?.classList.remove("resizing","resize-invalid");
  overviewRenderConnections();
}

function startOverviewDrag(event,id,fromLibrary){
  if(!overviewCustomize)return;
  overviewDrag={
    id,
    fromLibrary,
    target:null,
    offsetX:0,
    offsetY:0,
    ghost:null
  };
  overviewCreateGhost(event,overviewDrag);
  document.body.classList.add("overview-dragging");
  event.currentTarget?.setPointerCapture?.(event.pointerId);
  event.preventDefault();
}

window.addEventListener("pointermove",event=>{
  if(overviewResize && overviewCustomize){
    overviewMoveResize(event);
    return;
  }
  if(!overviewDrag || !overviewCustomize)return;
  overviewMoveGhost(event.clientX,event.clientY);
  overviewClearDragVisuals();
  const dropToLibrary=overviewLibraryDropActive();
  overviewDrag.dropToLibrary=dropToLibrary;
  overviewMarkLibraryDrop(dropToLibrary);
  const target=overviewEvaluateSnap();
  overviewDrag.target=dropToLibrary ? null : target;
  overviewDrag.currentRect=overviewCurrentDragRect();
  if(dropToLibrary){
    overviewRenderConnections();
  }else if(target){
    if(target.valid){
      overviewDrag.tempRects={
        [overviewDrag.zoneId]:overviewCanvasLocalRect(
          overviewClientRect(overviewDrag.ghost.getBoundingClientRect())
        )
      };
    }
    overviewShowSnapPreview(
      target,
      (overviewActiveModel()?.positioning||"free")==="sticky"
        ? target.candidate
        : (overviewDrag.currentRect||target.finalRect),
      target.valid
    );
    overviewRenderConnections(target.valid ? {
      zone_a:target.zone,
      side_a:target.side,
      zone_b:overviewDrag.zoneId,
      side_b:target.sourceSide
    } : null);
  }else{
    const rect=overviewDrag.currentRect;
    if(rect)overviewShowSnapPreview(null,rect,overviewCanPlaceRect(rect,overviewDrag.zoneId));
    overviewRenderConnections();
  }
});

function cancelOverviewDrag(){
  if(!overviewDrag)return;
  overviewDrag.ghost?.remove();
  document.querySelectorAll(".overview-zone")
    .forEach(zone=>zone.classList.remove("drag-source"));
  overviewDrag=null;
  document.body.classList.remove("overview-dragging");
  overviewClearDragVisuals();
  overviewMarkLibraryDrop(false);
  overviewRenderConnections();
}

window.addEventListener("pointerup",async ()=>{
  if(overviewResize){
    finishOverviewResize();
    return;
  }
  if(!overviewDrag)return;
  const drag=overviewDrag;
  const click=drag.fromLibrary && drag.zone?.type==="widget" && Math.hypot((drag.currentX??drag.startX)-drag.startX,(drag.currentY??drag.startY)-drag.startY)<5;
  cancelOverviewDrag();
  if(click){document.querySelector(`[data-widget-add="${CSS.escape(drag.id)}"]`)?.click();return;}
  await persistOverviewDrop(drag);
});

window.addEventListener("keydown",event=>{
  if(event.key==="Escape"){
    if(managedHostWorkspaceOpen)closeManagedHostWorkspace();
    else if(overviewResize)cancelOverviewResize();
    else cancelOverviewDrag();
  }
});

window.addEventListener("resize",()=>{
  if(currentPage==="overview")overviewScheduleConnectionRender();
});

function overviewClosestConnector(clientX,clientY,ignoredZoneId=null){
  let best=null;
  document.querySelectorAll(".overview-zone").forEach(zone=>{
    if(!zone.dataset.zone || zone.dataset.dragGhost)return;
    if(zone.dataset.zone===ignoredZoneId)return;
    const rect=zone.getBoundingClientRect();
    const candidates={
      left:[rect.left,rect.top+rect.height/2],
      right:[rect.right,rect.top+rect.height/2],
      top:[rect.left+rect.width/2,rect.top],
      bottom:[rect.left+rect.width/2,rect.bottom]
    };
    Object.entries(candidates).forEach(([side,point])=>{
      const distance=Math.hypot(clientX-point[0],clientY-point[1]);
      if(distance<72 && (!best || distance<best.distance)){
        best={zone:zone.dataset.zone,side,distance};
      }
    });
  });
  return best;
}

function oppositeOverviewSide(side){
  return {top:"bottom",bottom:"top",left:"right",right:"left"}[side];
}

async function loadAttentionAlerts(){
  try{ const response=await pageRead("/api/system/attention",{cache:"no-store"}); if(!response.ok)throw new Error("Attention API"); attentionAlertsCache=await response.json(); }
  catch(_error){ attentionAlertsCache={count:0,alerts:[]}; }
  updateSystemSetupIndicator(onboardingJourneyCache,attentionAlertsCache); return attentionAlertsCache;
}
function settingsAttentionHtml(attention){
  const alerts=attention?.alerts||[]; if(!alerts.length)return "";
  return `<section class="settings-attention"><div class="settings-attention-head"><div><div class="detail-label">${esc(window.PCCI18n.t("ATENCIÓ"))}</div><h3>${alerts.length} ${esc(window.PCCI18n.t(alerts.length===1?"incidència requereix atenció":"incidències requereixen atenció"))}</h3></div></div><div class="settings-attention-list">${alerts.map(alert=>`<div class="settings-attention-row"><span><strong>${esc(alert.host||"Host")}</strong><small>${esc(pccDisplayMessage(alert.title))}</small><small>${esc(pccDisplayMessage(alert.detail))}</small></span><button type="button" class="mini-btn attention" data-attention-resource="${esc(alert.resource_id||"")}" data-attention-container-id="${esc(alert.container_id||"")}">${esc(window.PCCI18n.t("Veure Container"))}</button></div>`).join("")}</div></section>`;
}

async function renderSettings(){
  const features=(await loadFeatureState()).features||{};
  setHead(window.PCCI18n.t("Configuració"),window.PCCI18n.t("Sistema, Features, Integrations, Orquestradors i Overview."));
  const orchestrators=overviewSettingsTab==="orchestrators"
    ? await fetch("/api/orchestrators",{cache:"no-store"})
        .then(response=>{if(!response.ok)throw new Error("Inventory unavailable");return response.json();})
        .catch(()=>({status:"unavailable",items:[]}))
    : null;

  const providers=(await fetch("/api/health",{cache:"no-store"})
    .then(response=>response.json())).providers||{};

  const overview=overviewCache || await fetch("/api/overview",{cache:"no-store"})
    .then(response=>response.json());
  const journey=await loadSystemSetupJourney();
  const attention=await loadAttentionAlerts();

  if(currentPage!=="settings")return;
  if(["ssh","infrastructure"].includes(overviewSettingsTab) && document.getElementById("sshWizard")?.hidden===false)return;
  document.getElementById("content").innerHTML=`
    <section class="settings-shell">
      <aside class="settings-tabs">
<label><span data-i18n="Idioma">Idioma</span><select data-pcc-locale aria-label="${esc(window.PCCI18n.t("Language"))}"><option value="ca">Català</option><option value="en">English</option><option value="es">Español</option><option value="gl">Galego</option><option value="eu">Euskara</option></select></label>
        <button class="${overviewSettingsTab==="system"?"active":""}" data-settings-tab="system">
          ${esc(window.PCCI18n.t("Configuració del sistema"))}
          ${(Number(journey.pending_optional_count||0)+Number(attention?.count||0))?`<span class="settings-pending-count">${Number(journey.pending_optional_count||0)+Number(attention?.count||0)}</span>`:""}
        </button>
        <button class="${overviewSettingsTab==="features"?"active":""}" data-settings-tab="features" data-i18n="Features">Features</button>
        <button class="${overviewSettingsTab==="integrations"?"active":""}" data-settings-tab="integrations" data-i18n="Integrations">Integrations</button>
        <button class="${overviewSettingsTab==="infrastructure"?"active":""}" data-settings-tab="infrastructure" data-i18n="Infraestructura">Infraestructura</button>
        <button class="${overviewSettingsTab==="ssh"?"active":""}" data-settings-tab="ssh" data-i18n="Seguretat / SSH">Seguretat / SSH</button>
        <button class="${overviewSettingsTab==="orchestrators"?"active":""}" data-settings-tab="orchestrators" data-i18n="Orquestradors">Orquestradors</button>
        <button class="${overviewSettingsTab==="overview"?"active":""}" data-settings-tab="overview" data-i18n="Overview">Overview</button>
      </aside>
      <div class="settings-panel">
        ${overviewSettingsTab==="system"
          ? `${settingsAttentionHtml(attention)}${systemSetupHtml(journey,{embedded:false,focus:systemSetupFocus})}`
          : overviewSettingsTab==="ssh"
          ? `<div id="sshSettings"></div>`
          : overviewSettingsTab==="infrastructure"
          ? `<div id="deploymentInfrastructure"></div><div id="storageConnections"></div>`
          : overviewSettingsTab==="integrations"
          ? settingsIntegrationsHtml(providers)
          : overviewSettingsTab==="overview"
            ? settingsOverviewHtml(overview)
            : overviewSettingsTab==="orchestrators"
              ? settingsOrchestratorsHtml(orchestrators)
              : settingsFeaturesHtml(features)}
      </div>
    </section>`;

  window.PCCI18n?.apply();
  if(overviewSettingsTab==="ssh")renderSshSettings();
  if(overviewSettingsTab==="infrastructure"){window.renderDeploymentInfrastructure?.();renderSshSettings(true);}
  document.querySelectorAll("[data-settings-tab]").forEach(button=>{
    button.onclick=()=>{
      overviewSettingsTab=button.dataset.settingsTab;
      if(overviewSettingsTab!=="system")systemSetupFocus=null;
      renderSettings();
    };
  });
  document.querySelectorAll("[data-orchestrator-check]").forEach(button=>{
    button.onclick=async()=>{
      if(button.disabled)return;
      button.disabled=true;
      const orchestratorId=button.dataset.orchestratorCheck;
       const native=orchestratorId!=="projects-provider";
       const badge=[...document.querySelectorAll("[data-orchestrator-status]")].find(node=>node.dataset.orchestratorStatus===orchestratorId);
      if(badge)badge.textContent=window.PCCI18n.t("Comprovant…");
      try{
        const url=native?`/api/orchestrators/native/${encodeURIComponent(orchestratorId)}/check`:"/api/orchestrators/check";
         const response=await fetch(url,{cache:"no-store"});
        const result=await response.json();
        const valid=response.ok&&result?.ok===true&&result?.status==="reachable"&&
          Number.isSafeInteger(result.project_count)&&result.project_count>=0;
        const checkResult={
          status:valid?"reachable":"unavailable",
          projectCount:valid?result.project_count:null,
          checkedAt:Date.now(),
          endpoint:button.dataset.orchestratorEndpoint||"",
          discoveryVerified:native&&valid&&result.discovery_verified===true,
          protocolIdentityVerified:native&&valid&&result.protocol_identity_verified===true
        };
        if(native)nativeOrchestratorChecks.set(orchestratorId,checkResult);
        else projectsOrchestratorCheck=checkResult;
      }catch(_error){
        const checkResult={
          status:"unavailable",projectCount:null,checkedAt:Date.now(),
          endpoint:button.dataset.orchestratorEndpoint||""
        };
        if(native)nativeOrchestratorChecks.set(orchestratorId,checkResult);
        else projectsOrchestratorCheck=checkResult;
      }finally{
        button.disabled=false;
        rememberOrchestratorChecks();
        if(overviewSettingsTab==="orchestrators")renderSettings();
      }
    };
  });
  bindSystemSetupInteractions(()=>renderSettings());
  bindSystemSetupLinks();
  document.querySelectorAll("[data-attention-resource]").forEach(button=>{ button.onclick=async()=>{ selectedResource=button.dataset.attentionContainerId||button.dataset.attentionResource; currentPage="containers"; document.querySelectorAll("nav button").forEach(item=>item.classList.toggle("active",item.dataset.page==="containers")); await render(); }; });
  document.querySelectorAll("[data-feature-toggle]").forEach(button=>{
    button.onclick=async ()=>{
      const featureId=button.dataset.featureToggle;
      const enabled=button.dataset.enabled!=="true";
      await fetch(`/api/features/${encodeURIComponent(featureId)}`,{
        method:"PUT",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({enabled})
      });
      await renderSettings();
    };
  });
  const rendererSelect=document.getElementById("settingsOverviewRenderer");
  if(rendererSelect){
    rendererSelect.onchange=async event=>{
      const response=await fetch("/api/overview/renderer",{
        method:"PUT",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({renderer:event.target.value})
      });
      overviewCache=await response.json();
      await renderSettings();
    };
  }
  const positioningSelect=document.getElementById("settingsOverviewPositioning");
  if(positioningSelect){
    positioningSelect.onchange=async event=>{
      const response=await fetch("/api/overview/positioning",{
        method:"PUT",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({positioning:event.target.value})
      });
      overviewCache=await response.json();
      await renderSettings();
    };
  }
}

function orchestratorLifecycleHtml(item){
  const lifecycle=item?.lifecycle;
  if(!lifecycle)return `<small>${esc(window.PCCI18n.t("Gestió del cicle de vida: dades encara no disponibles en aquesta versió del backend."))}</small>`;
  const labels={
    native_protocol_not_verified:window.PCCI18n.t("Compatibilitat del protocol natiu pendent"),
    runtime_identity_not_verified:window.PCCI18n.t("Identitat del servei instal·lat pendent de verificar"),
    installed_version_unknown:window.PCCI18n.t("Versió instal·lada desconeguda"),
    installed_commit_unknown:window.PCCI18n.t("Commit instal·lat desconegut"),
    backup_not_verified:window.PCCI18n.t("Còpia de seguretat no verificada"),
    discovery_not_verified:window.PCCI18n.t("Descoberta segura pendent"),
    registration_disabled:window.PCCI18n.t("Registre desactivat"),
    unsupported_adapter:window.PCCI18n.t("Adaptador no compatible")
  };
  const blockers=Array.isArray(lifecycle.blockers)?lifecycle.blockers:[];
  return `
    <div class="overview-muted" style="margin-top:8px">
      <strong>${esc(window.PCCI18n.t("Cicle de vida · només lectura"))}</strong>
      <small>${esc(window.PCCI18n.t("Adopció"))}: ${lifecycle.adoption==="blocked"?window.PCCI18n.t("Bloquejada"):window.PCCI18n.t("Pendent de validació")} · ${esc(window.PCCI18n.t("Actualització"))}: ${lifecycle.upgrade==="blocked"?window.PCCI18n.t("Bloquejada"):window.PCCI18n.t("Pendent de validació")}</small>
      ${blockers.length?`<small>${esc(window.PCCI18n.t("Requisits pendents"))}:</small><ul>${blockers.map(code=>`<li>${esc(labels[code]||code)}</li>`).join("")}</ul>`:""}
      <small>${esc(window.PCCI18n.t("No hi ha accions d'instal·lació ni d'actualització habilitades."))}</small>
    </div>`;
}

function settingsOrchestratorsHtml(data){
  const items=Array.isArray(data?.items)?data.items:[];
  const existing=items.some(item=>item.adapter_kind==="existing-projects");
  const nativeCount=items.filter(item=>item.adapter_kind==="native-v1"&&!item.integrated).length;
  const status=data?.status||"unavailable";
  const hint=status==="invalid_configuration"
    ?window.PCCI18n.t("El registre d'orquestradors natius no és vàlid.")
    :status==="unavailable"
      ?window.PCCI18n.t("No s'ha pogut consultar l'inventari.")
      :items.some(item=>item.integrated)
        ?window.PCCI18n.t("El motor natiu es comprova localment. Els orquestradors externs tenen una connexió independent.")
      :nativeCount>0
        ?window.PCCI18n.t("Orquestradors natius registrats") + ": "+nativeCount+". "+window.PCCI18n.t("Comprova manualment la connexió per veure'n l'estat.")
        :existing
          ?window.PCCI18n.t("Integració existent de Projectes detectada. Encara no hi ha orquestradors natius registrats.")
        :items.length===0
          ?window.PCCI18n.t("Encara no hi ha orquestradors configurats.")
          :window.PCCI18n.t("Inventari local. La connectivitat no s'ha verificat.");
  const check=projectsOrchestratorCheck;
  return `
    <h2>${esc(window.PCCI18n.t("Infraestructura · Orquestradors"))}</h2>
    <p class="overview-muted">${esc(window.PCCI18n.t("Inventari i comprovació de lectura. Sense accions de desplegament ni canvis de configuració."))}</p>
    <p class="overview-muted">${esc(hint)}</p>
    <div class="settings-list">
      ${items.map(item=>item.integrated?`
        <div class="settings-row">
          <div><strong data-i18n="Default Orchestrator">Default Orchestrator</strong><span>${esc(window.PCCI18n.t("Natiu · Integrat a PCC"))}</span>
          <small>${esc(window.PCCI18n.t("Actualització i versió: amb PCC · Commit"))}: ${esc(String(item.commit||"unknown").slice(0,12))}</small>
          <small>${esc(window.PCCI18n.t("Desplegament QA · Validació · Promoció · Desplegament PROD"))}</small></div>
          <div class="settings-integration-actions"><span class="badge">${esc(item.status==="reachable"?window.PCCI18n.t("Disponible")+" · "+item.project_count+" "+window.PCCI18n.t("projectes"):window.PCCI18n.t("No disponible"))}</span></div>
        </div>`:`
        <div class="settings-row">
          <div>
            <strong>${esc(item.adapter_kind==="existing-projects"?window.PCCI18n.t("Orquestrador de Projectes · extern"):item.id)}</strong>
            <span>${esc(item.endpoint)} · ${esc(item.adapter_kind==="existing-projects"?window.PCCI18n.t("Integració de lliuraments existent"):item.adapter_kind)}</span>
            ${item.adapter_kind==="existing-projects" ? `<small>${esc(window.PCCI18n.t("Protocol natiu v1 pendent de comprovar"))}</small>` + (check && check.endpoint===item.endpoint ? ' <small>'+esc(window.PCCI18n.t("Última comprovació (anterior)"))+': ' + esc(new Date(check.checkedAt).toLocaleTimeString()) + '</small>' : "") : (nativeOrchestratorChecks.get(item.id)?.endpoint===item.endpoint ? '<small>'+esc(window.PCCI18n.t("Última comprovació (anterior)"))+': ' + esc(new Date(nativeOrchestratorChecks.get(item.id).checkedAt).toLocaleTimeString()) + '</small>' : "")}
            ${item.adapter_kind==="native-v1"&&nativeOrchestratorChecks.get(item.id)?.endpoint===item.endpoint&&nativeOrchestratorChecks.get(item.id)?.discoveryVerified===true
              ?`<small>${esc(window.PCCI18n.t("Descoberta HTTPS i identitat del protocol verificades · identitat del runtime i procedència de la versió pendents"))}</small>`
              :""}
            ${orchestratorLifecycleHtml(item)}
          </div>
          <div class="settings-integration-actions">
            <span class="badge" data-orchestrator-status="${esc(item.id)}">${esc(item.adapter_kind==="existing-projects"&&check&&check.endpoint===item.endpoint?(check.status==="reachable"?window.PCCI18n.t("Accessible")+" · "+check.projectCount+" "+window.PCCI18n.t("projectes"):window.PCCI18n.t("No disponible")):item.adapter_kind==="native-v1"&&nativeOrchestratorChecks.get(item.id)?.endpoint===item.endpoint?(nativeOrchestratorChecks.get(item.id).status==="reachable"?window.PCCI18n.t("Accessible")+" · "+nativeOrchestratorChecks.get(item.id).projectCount+" "+window.PCCI18n.t("projectes"):window.PCCI18n.t("No disponible")):item.status==="disabled"?window.PCCI18n.t("Desactivat"):item.status==="configured_not_verified"?window.PCCI18n.t("Configurat · no verificat"):window.PCCI18n.t("Sense verificar"))}</span>
            ${item.adapter_kind==="existing-projects"?`<button type="button" class="mini-btn" data-orchestrator-check="projects-provider" data-orchestrator-endpoint="${esc(item.endpoint)}">${esc(window.PCCI18n.t("Comprovar connexió"))}</button>`:item.adapter_kind==="native-v1"&&item.enabled?`<button type="button" class="mini-btn" data-orchestrator-check="${esc(item.id)}" data-orchestrator-endpoint="${esc(item.endpoint)}">${esc(window.PCCI18n.t("Comprovar connexió"))}</button>`:""}
          </div>
        </div>
      `).join("")}
    </div>`;
}

function settingsFeaturesHtml(features){
  return `
    <h2>${esc(window.PCCI18n.t("Features"))}</h2>
    <p class="overview-muted">${esc(window.PCCI18n.t("Desactivar conserva credencials i configuració, oculta tabs/Zones i evita polling exclusiu quan sigui possible."))}</p>
    <div class="settings-list">
      ${Object.values(features).filter(feature=>feature.id && feature.label && feature.id!=="overview").map(feature=>`
        <div class="settings-row">
          <div>
            <strong>${esc(window.PCCI18n.t(feature.label))}</strong>
            <span>${esc(feature.id==="proxy"&&!feature.available?window.PCCI18n.t("No disponible"):window.PCCI18n.t(overviewStatusLabel(feature.technical_state)))}</span>
          </div>
          <div class="settings-integration-actions">
            ${feature.guidance_skipped?`<button class="mini-btn" data-resume-guidance="${esc(feature.id)}">${esc(window.PCCI18n.t("Mostrar setup"))}</button>`:""}
            <button class="toggle-btn ${feature.enabled?"on":""}"
                    data-feature-toggle="${esc(feature.id)}"
                    data-enabled="${feature.enabled}"
                    ${feature.optional&&(feature.can_enable!==false||feature.enabled)?"":"disabled"}>
              ${feature.id==="proxy"&&!feature.available?window.PCCI18n.t("No disponible"):feature.enabled?window.PCCI18n.t("Activada"):window.PCCI18n.t("Desactivada")}
            </button>
          </div>
        </div>
      `).join("")}
    </div>`;
}

function settingsIntegrationsHtml(providers){
  return `
    <h2>${esc(window.PCCI18n.t("Integrations"))}</h2>
    <p class="overview-muted">${esc(window.PCCI18n.t("Estat tècnic dels providers; no es simula cap configuració encara no implementada."))}</p>
    <div class="settings-list">
      ${Object.entries(providers).map(([id,status])=>`
        <div class="settings-row">
          <div>
            <strong>${esc(id)}</strong>
            <span>${esc(pccDisplayMessage(status.reason||status.error||""))}</span>
          </div>
          <div class="settings-integration-actions">
            ${overviewBadge(status.status)}
            ${id==="proxmox"?`<button class="action-btn" data-open-system-setup="proxmox" data-i18n="Configurar">Configurar</button>`:""}
          </div>
        </div>
      `).join("")}
    </div>`;
}

function settingsOverviewHtml(overview){
  return `
    <h2 data-i18n="Overview">Overview</h2>
    <p class="overview-muted" data-i18n="El renderer canvia només la representació. El posicionament decideix com es comporten els pròxims drops.">El renderer canvia només la representació. El posicionament decideix com es comporten els pròxims drops.</p>
    <div class="settings-list">
      <div class="settings-row">
        <div><strong data-i18n="Estil de connexió">Estil de connexió</strong><span>${esc(window.PCCI18n.t(({physical:"Physical",magnetic:"Magnetic",technical:"Technical",none:"Sense enllaços"})[overview.renderer]||overview.renderer))}</span></div>
        <select id="settingsOverviewRenderer">
          <option value="physical" ${overview.renderer==="physical"?"selected":""}>${esc(window.PCCI18n.t("Physical"))}</option>
          <option value="magnetic" ${overview.renderer==="magnetic"?"selected":""}>${esc(window.PCCI18n.t("Magnetic"))}</option>
          <option value="technical" ${overview.renderer==="technical"?"selected":""}>${esc(window.PCCI18n.t("Technical"))}</option>
        </select>
      </div>
      <div class="settings-row">
        <div><strong data-i18n="Posicionament">Posicionament</strong><span>${esc(window.PCCI18n.t(overview.positioning==="sticky"?"Sticky":"Lliure"))}</span></div>
        <select id="settingsOverviewPositioning">
          <option value="free" ${(overview.positioning||"free")==="free"?"selected":""}>${esc(window.PCCI18n.t("Lliure"))}</option>
          <option value="sticky" ${overview.positioning==="sticky"?"selected":""}>${esc(window.PCCI18n.t("Sticky"))}</option>
        </select>
      </div>
      <div class="settings-row">
        <div><strong data-i18n="Zones visibles">Zones visibles</strong><span>${overview.zones.filter(zone=>zone.visible!==false).length}</span></div>
        <span>${overview.connections.length} ${esc(window.PCCI18n.t("connexions"))}</span>
      </div>
    </div>`;
}

function featureState(
  title,
  message,
  detail="",
  setupFeature=null,
  setupLabel=window.PCCI18n.t("Obrir Configuració del sistema →")
){
  return `
    <div class="feature-state">
      <div class="feature-state-kicker">${esc(window.PCCI18n.t("Funcionalitat no disponible"))}</div>
      <h2>${esc(title)}</h2>
      <p>${esc(message)}</p>
      ${detail?`<div class="feature-state-detail">${esc(detail)}</div>`:""}
      ${setupFeature?`<button class="action-btn feature-setup-cta" data-open-system-setup="${esc(setupFeature)}">${esc(setupLabel)}</button>`:""}
    </div>`;
}

function statusMessage(status,provider){
  const value=status?.status||"unavailable";
  const name=provider||status?.provider||"provider";

  if(value==="not_configured")
    return `${name} ${window.PCCI18n.t("no està configurat.")}`;
  if(value==="unsupported" || value==="not_applicable")
    return `${name} ${window.PCCI18n.t("no és aplicable en aquesta instal·lació.")}`;
  return `${name} ${window.PCCI18n.t("no està disponible ara mateix.")}`;
}

async function loadSetupStatus(){
  const response=await pageRead("/api/setup/status",{cache:"no-store"});
  if(!response.ok)throw new Error("Setup status API");
  setupStatusCache=await response.json();
  return setupStatusCache;
}

async function loadSystemSetupJourney(){
  const response=await pageRead("/api/setup/journey",{cache:"no-store"});
  if(!response.ok)throw new Error("Setup journey API");
  const data=await response.json();
  onboardingJourneyCache=data.onboarding||null;
  updateSystemSetupIndicator(onboardingJourneyCache);
  return onboardingJourneyCache;
}

function updateSystemSetupIndicator(journey,attention=attentionAlertsCache){
  const button=document.getElementById("settingsButton");
  if(!button)return;
  const count=Number(journey?.pending_optional_count||0)+Number(attention?.count||0);
  button.classList.toggle("has-setup-pending",count>0);
  button.dataset.pendingSetup=count>0?String(count):"";
  button.title=count>0
    ? window.PCCI18n.t("Configuració del sistema · {count} punts requereixen atenció",{count})
    : window.PCCI18n.t("Configuració del sistema");
}

function updateOnboardingNavigationLock(){
  document.body.classList.toggle("proxmox-connection-required",onboardingActive);
  document.querySelectorAll("nav button[data-page]").forEach(button=>{
    const locked=onboardingActive && button.dataset.page!=="overview";
    button.disabled=locked;
    button.setAttribute("aria-disabled",locked?"true":"false");
    if(locked)button.title=window.PCCI18n.t("Connecta Proxmox per continuar");
    else button.removeAttribute("title");
  });
  const settings=document.getElementById("settingsButton");
  if(settings){
    settings.disabled=onboardingActive;
    settings.title=window.PCCI18n.t(onboardingActive?"Connecta Proxmox per continuar":"Settings");
  }
}

async function openSystemSetup(featureId=null){
  if(featureId==="apps"){
    openManagedHostWorkspace();
    return;
  }
  systemSetupFocus=featureId;
  overviewSettingsTab="system";
  currentPage="settings";
  document.querySelectorAll("nav button")
    .forEach(button=>button.classList.remove("active"));
  await render();
}

function bindSystemSetupLinks(){
  bindSetupDefaultEditing(document);
  document.querySelectorAll("[data-open-system-setup]").forEach(button=>{
    button.onclick=()=>openSystemSetup(button.dataset.openSystemSetup||null);
  });
  document.querySelectorAll("[data-open-managed-host-workspace]").forEach(button=>{
    button.onclick=openManagedHostWorkspace;
  });
}

function setupReasonText(reason){
  return {
    fresh_site:
      "Aquesta instal·lació encara no té cap provider configurat.",
    proxmox_not_configured:
      "Proxmox encara no està configurat.",
    proxmox_credential_missing:
      "La configuració existeix, però falta la credencial backend.",
    proxmox_configuration_incomplete:
      "La configuració de Proxmox és incompleta.",
    proxmox_unavailable:
      "Proxmox està configurat, però ara mateix no és accessible.",
    invalid_site_config:
      "La Site Configuration persistent no és un JSON vàlid.",
    unsupported_site_config_schema:
      "La Site Configuration utilitza un schema que aquesta versió no suporta."
  }[reason] || "Cal completar la configuració inicial.";
}

function validationErrorText(code,fallback){
  return {
    invalid_url:
      "La URL no és vàlida. Inclou protocol i port, per exemple https://host:8006.",
    connection_failed:
      "No s'ha pogut arribar al host Proxmox.",
    timeout:
      "Proxmox no ha respost abans del timeout.",
    authentication_failed:
      "Proxmox ha rebutjat el token. Revisa user, token ID i secret.",
    administrator_authentication_failed:
      "Proxmox ha rebutjat les credencials temporals d'administració.",
    incomplete:
      "Omple la URL i les credencials temporals d'administració.",
    identity_exists:
      "La identitat dedicada de PCC ja existeix i no s'ha pogut reutilitzar de manera segura.",
    role_incompatible:
      "El rol PCCOperator existent no conté tots els permisos requerits per aquesta versió de PCC.",
    token_secret_missing:
      "Proxmox ha creat el token però no n'ha retornat el secret d'un sol ús.",
    bootstrap_failed:
      "No s'ha pogut crear la identitat dedicada de PCC.",
    tls_certificate:
      "El certificat TLS de Proxmox no s'ha pogut verificar. Si és un Proxmox amb certificat self-signed i confies en aquest servidor, pots desactivar Verificar certificat TLS i tornar-ho a provar.",
    http_error:
      "Proxmox ha retornat una resposta HTTP inesperada.",
    internal_error:
      "No s'ha pogut validar la credencial."
  }[code] || fallback || "No s'ha pogut validar la credencial.";
}

function onboardingPayload(){
  return {
    url:document.getElementById("setupProxmoxUrl")?.value.trim()||"",
    user:document.getElementById("setupProxmoxUser")?.value.trim()||"",
    token_id:document.getElementById("setupTokenId")?.value.trim()||"",
    token_secret:document.getElementById("setupTokenSecret")?.value||"",
    verify_tls:!!document.getElementById("setupVerifyTls")?.checked
  };
}

function clearOnboardingSecret(){
  const secret=document.getElementById("setupTokenSecret");
  if(secret)secret.value="";
}

function clearAutomaticAdminSecret(){
  const secret=document.getElementById("setupAdminPassword");
  if(secret)secret.value="";
}

function normalizeManualTokenIdentity(){
  const token=document.getElementById("setupTokenId");
  const user=document.getElementById("setupProxmoxUser");
  const match=token?.value.trim().match(/^([^!\s]+@[^!\s]+)!([^!\s]+)$/);
  if(!match)return;
  if(!user.value.trim() || user.value.trim()===match[1]){
    user.value=match[1];
    token.value=match[2];
  }
}

function setOnboardingMessage(kind,text){
  const box=document.getElementById("setupFeedback");
  if(!box)return;
  box.className=`setup-feedback ${kind||""}`;
  box.textContent=text||"";
}

function setOnboardingBusy(busy,label){
  const validate=document.getElementById("setupValidate");
  const save=document.getElementById("setupSave");
  if(validate)validate.disabled=busy;
  if(save)save.disabled=busy || onboardingValidatedNonce!==onboardingValidationNonce;
  if(validate && label)validate.textContent=label;
  if(validate && !label)validate.textContent=window.PCCI18n.t("Comprovar connexió");
}

function invalidateOnboardingValidation(){
  onboardingValidationNonce++;
  onboardingValidatedNonce=null;
  onboardingValidationResult=null;
  const save=document.getElementById("setupSave");
  if(save)save.disabled=true;
  setOnboardingMessage(
    "",
    "Comprova la connexió abans de connectar."
  );
}

async function validateOnboardingProxmox(){
  const payload=onboardingPayload();
  if(!payload.url || !payload.user || !payload.token_id || !payload.token_secret){
    setOnboardingMessage("error","Omple tots els camps necessaris.");
    return;
  }

  const nonce=onboardingValidationNonce;
  setOnboardingBusy(true,"Comprovant...");
  setOnboardingMessage("info","Validant connexió amb Proxmox.");

  try{
    const response=await fetch(
      "/api/providers/proxmox/credential/validate",
      {
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify(payload)
      }
    );
    const data=await response.json();

    if(!response.ok || !data.valid){
      onboardingValidatedNonce=null;
      onboardingValidationResult=null;
      setOnboardingMessage(
        "error",
        validationErrorText(data.error_code,data.error)
      );
      return;
    }

    onboardingValidatedNonce=nonce;
    onboardingValidationResult={valid:true};
    setOnboardingMessage(
      "success",
      "Connexió validada. Ara pots desar i continuar."
    );
  }catch(error){
    onboardingValidatedNonce=null;
    onboardingValidationResult=null;
    setOnboardingMessage(
      "error",
      "No s'ha pogut contactar amb el backend de Control Center."
    );
  }finally{
    setOnboardingBusy(false);
  }
}

async function saveOnboardingProxmox(){
  if(onboardingValidatedNonce!==onboardingValidationNonce){
    setOnboardingMessage(
      "error",
      "La validació ha caducat. Torna a comprovar la connexió."
    );
    return;
  }

  const payload=onboardingPayload();
  setOnboardingBusy(true,"Comprovar connexió");
  setOnboardingMessage("info","Desant configuració de Proxmox.");

  try{
    const response=await fetch(
      "/api/providers/proxmox/credential",
      {
        method:"PUT",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify(payload)
      }
    );
    const data=await response.json();

    if(!response.ok || !data.ok || !data.active){
      onboardingValidatedNonce=null;
      onboardingValidationResult=null;
      setOnboardingMessage(
        "error",
        validationErrorText(data.error_code,data.error)
      );
      return;
    }

    clearOnboardingSecret();
    onboardingValidatedNonce=null;
    onboardingValidationResult=null;
    await finishProxmoxOnboarding();
  }catch(error){
    onboardingValidatedNonce=null;
    onboardingValidationResult=null;
    setOnboardingMessage(
      "error",
      "No s'ha pogut desar la configuració."
    );
  }finally{
    setOnboardingBusy(false);
  }
}

async function bootstrapOnboardingProxmox(){
  const payload={
    url:document.getElementById("setupAutomaticUrl")?.value.trim()||"",
    admin_user:document.getElementById("setupAdminUser")?.value.trim()||"",
    admin_password:document.getElementById("setupAdminPassword")?.value||"",
    verify_tls:!!document.getElementById("setupAutomaticVerifyTls")?.checked
  };
  if(!payload.url || !payload.admin_user || !payload.admin_password){
    setOnboardingMessage("error","Omple la URL i les credencials temporals d'administració.");
    return;
  }

  const submit=document.getElementById("setupAutomaticSubmit");
  if(submit)submit.disabled=true;
  setOnboardingMessage("info","Creant i validant la identitat dedicada de PCC.");
  try{
    const response=await fetch("/api/providers/proxmox/bootstrap",{
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify(payload)
    });
    const data=await response.json();
    if(!response.ok || !data.ok || !data.active){
      setOnboardingMessage("error",validationErrorText(data.error_code,data.error));
      return;
    }
    clearAutomaticAdminSecret();
    await finishProxmoxOnboarding();
  }catch(error){
    setOnboardingMessage("error","No s'ha pogut completar el bootstrap de Proxmox.");
  }finally{
    if(submit)submit.disabled=false;
  }
}

function proxmoxSetupPanelHtml(setup={}){
  const existing=setup.providers?.proxmox?.url;
  const suggestion=setup.proxmox_url_suggestion;
  const draft=proxmoxSetupPanelHtml.urlDraft;
  const url=String(draft??(existing||suggestion||"https://proxmox.example:8006"));
  const urlAttribute=esc(url).replace(/"/g,"&quot;");
  const manual=onboardingMode==="manual";
  return `
    <div class="setup-paths" role="tablist" aria-label="${esc(window.PCCI18n.t("Mètode de connexió"))}">
      <button class="setup-path ${manual?"":"active"}" data-setup-mode="automatic">
        <strong>${esc(window.PCCI18n.t("Configuració automàtica"))}</strong>
        <span>${esc(window.PCCI18n.t("Recomanada"))}</span>
      </button>
      <button class="setup-path ${manual?"active":""}" data-setup-mode="manual">
        <strong>${esc(window.PCCI18n.t("Configuració manual"))}</strong>
        <span>${esc(window.PCCI18n.t("Avançada"))}</span>
      </button>
    </div>
    ${manual ? `
      <div class="setup-method">
        ${setupLocalizedText("p","Executa aquestes ordres a la shell d'un node Proxmox com a root. El secret del token només es mostra una vegada: copia'l abans de tancar la sortida.")}
        <pre class="setup-commands">pveum user add controlcenter@pve --comment "Proxmox Control Center"
pveum role add PCCOperator -privs "Datastore.Audit Sys.Audit VM.Audit VM.Config.Options VM.PowerMgmt"
pveum user token add controlcenter@pve pcc-token --privsep 1
pveum aclmod / -user controlcenter@pve -role PCCOperator
pveum aclmod / -token 'controlcenter@pve!pcc-token' -role PCCOperator</pre>
        <p class="setup-identity-help">
          <code>controlcenter@pve!pcc-token</code> ${esc(window.PCCI18n.t("es divideix en"))}
          <strong data-i18n="User / realm:">User / realm:</strong> <code>controlcenter@pve</code> ${esc(window.PCCI18n.t("i"))}
          <strong data-i18n="Token ID:">Token ID:</strong> <code>pcc-token</code>.
        </p>
        <div class="setup-form">
          <label><span data-i18n="Proxmox URL">Proxmox URL</span><input id="setupProxmoxUrl" type="url" autocomplete="url" value="${urlAttribute}" data-default-select="proxmox.example"></label>
          <label><span data-i18n="User / realm">User / realm</span><input id="setupProxmoxUser" autocomplete="username" value="controlcenter@pve"></label>
          <label><span data-i18n="Token ID">Token ID</span><input id="setupTokenId" autocomplete="off" value="pcc-token"></label>
          <label><span data-i18n="Token secret">Token secret</span><input id="setupTokenSecret" type="password" autocomplete="new-password" placeholder="${esc(window.PCCI18n.t("Només es mostra una vegada"))}"></label>
          <label class="setup-check"><input id="setupVerifyTls" type="checkbox" checked><span>${setupLocalizedText("span","Verificar certificat TLS")}${setupLocalizedText("small","Recomanat. Desactiva-ho només si aquest Proxmox usa un certificat self-signed que reconeixes i en el qual confies.")}</span></label>
        </div>
        <div class="setup-actions">
          <button id="setupValidate" class="action-btn" data-i18n="Comprovar connexió">Comprovar connexió</button>
          <button id="setupSave" class="action-btn primary" disabled>${esc(window.PCCI18n.t("Connectar i continuar"))}</button>
        </div>
      </div>` : `
      <div class="setup-method">
        ${setupLocalizedText("p","PCC usarà aquestes credencials d'administració només en memòria per crear un usuari, rol i token dedicats amb permisos mínims. La contrasenya no s'escriu a disc, configuració, credencials ni logs i es descarta tot seguit.")}
        <div class="setup-form">
          <label><span data-i18n="Proxmox URL">Proxmox URL</span><input id="setupAutomaticUrl" type="url" autocomplete="url" value="${urlAttribute}" data-default-select="proxmox.example"></label>
          <label>${setupLocalizedText("span","Administrador / realm")}<input id="setupAdminUser" autocomplete="username" value="root@pam"></label>
          <label class="setup-wide">${setupLocalizedText("span","Contrasenya temporal d'administració")}<input id="setupAdminPassword" type="password" autocomplete="current-password"></label>
          <label class="setup-check"><input id="setupAutomaticVerifyTls" type="checkbox" checked><span>${setupLocalizedText("span","Verificar certificat TLS")}<small data-i18n="Recomanat. Desactiva-ho només per un certificat self-signed que reconeixes i en el qual confies.">Recomanat. Desactiva-ho només per un certificat self-signed que reconeixes i en el qual confies.</small></span></label>
        </div>
        <div class="setup-actions">
          <button id="setupAutomaticSubmit" class="action-btn primary">${esc(window.PCCI18n.t("Crear identitat PCC i connectar"))}</button>
        </div>
      </div>`}
    <div id="setupFeedback" class="setup-feedback">${setupLocalizedText("span","Cap secret d'administració es conservarà.")}</div>`;
}

function bindSetupDefaultEditing(root=document){
  root.querySelectorAll("#setupAutomaticUrl,#setupProxmoxUrl").forEach(input=>{
    if(input.dataset.urlDraftBound)return;
    input.dataset.urlDraftBound="1";
    const remember=()=>{proxmoxSetupPanelHtml.urlDraft=input.value;};
    input.addEventListener("input",remember);
    input.addEventListener("change",remember);
  });
  root.querySelectorAll("[data-default-select]").forEach(input=>{
    if(input.dataset.defaultEditingBound)return;
    input.dataset.defaultEditingBound="1";
    const selectSuggestedPart=()=>{
      const part=input.dataset.defaultSelect||"";
      const start=input.value.indexOf(part);
      if(start>=0 && input.value.includes(part)){
        requestAnimationFrame(()=>input.setSelectionRange(start,start+part.length));
      }
    };
    input.addEventListener("focus",()=>{
      if(input.value==="https://proxmox.example:8006")selectSuggestedPart();
    });
    input.addEventListener("keydown",event=>{
      if((event.key==="ArrowRight" || event.key==="Tab") && input.value==="https://proxmox.example:8006")selectSuggestedPart();
    });
  });
}

// Mark the original key, not the translated string, so switching locale in the
// setup view does not recreate credential inputs or change backend state.
function setupLocalizedText(tag,key,params=null,attrs=""){
  const attr=value=>esc(value).replace(/"/g,"&quot;");
  const parameterAttribute=params?' data-i18n-params="'+attr(JSON.stringify(params))+'"':"";
  return '<'+tag+attrs+' data-i18n-key="'+attr(key)+'"'+parameterAttribute+'>'+esc(window.PCCI18n.t(key,params))+'</'+tag+'>';
}

function setupJourneySummary(item){
  if(item.summary_key)return {key:item.summary_key,params:item.summary_params||{}};
  // Compatibility with backend payloads cached before summary keys were added.
  const raw=String(item.summary||"");
  const count=raw.match(/^Ready · (\d+) (recursos|Managed App Host)$/);
  return count?{key:"Ready · {count} "+count[2],params:{count:Number(count[1])}}:{key:raw,params:null};
}

function systemSetupHtml(journey,{embedded=false,focus=null}={}){
  if(!journey)return "";
  const firstConnection=!!journey.setup?.setup_required;
  const setupRequired=firstConnection || focus==="proxmox";
  const showJourney=!firstConnection;
  return `
    <section class="overview-guidance ${journey.prominent?"prominent":"compact"} ${embedded?"embedded":"system-setup-view"} ${firstConnection?"first-connection":""}">
      <div class="overview-guidance-head">
        <div>
          ${setupLocalizedText("div",firstConnection?"Primer pas":"Configuració del sistema",null,' class="setup-kicker"')}
          ${setupLocalizedText("h2",firstConnection?"Connecta Proxmox":focus==="proxmox" && !journey.prominent?"Configuració de Proxmox":"Estat i capacitats del sistema")}
          ${setupLocalizedText("p",firstConnection?"Connecta PCC amb el teu servidor o clúster Proxmox. Quan estigui connectat, configurarem Containers, Apps, Xarxa, Proxy / Dominis i Discos.":focus==="proxmox" && !journey.prominent?"Valida o substitueix la identitat dedicada que utilitza PCC.":"El nucli ja funciona. Configura, posposa o reprèn les capacitats opcionals des d'aquí.")}
        </div>
        ${setupLocalizedText("span",firstConnection?"1 · Proxmox":"Nucli preparat",null,' class="overview-progress-state"')}
      </div>
      ${showJourney?`<div class="overview-journey-list">
        ${(journey.items||[]).map(item=>{const message=setupJourneySummary(item);return `
          <div class="overview-journey-item ${esc(item.state)}">
            <span class="journey-state-dot"></span>
            <div>${setupLocalizedText("strong",item.label)}${setupLocalizedText("span",message.key,message.params)}</div>
            ${setupLocalizedText("em",item.guidance_skipped?"Ara no":item.optional?"Opcional":"Necessari")}
            <div class="journey-actions">
              ${item.id==="proxmox" && !journey.setup?.setup_required
                ? `<button class="mini-btn" data-focus-system-setup="proxmox" data-i18n="Configurar">Configurar</button>`
                : ""}
              ${item.action==="managed_app_host"?managedAppHostSetupAction({inSetup:true}):""}
              ${item.action && item.action!=="managed_app_host" && item.id!=="proxmox" && item.state!=="ready"
                ? (item.id==="network"?`<button class="action-btn" data-settings-tab="ssh">${esc(window.PCCI18n.t("Configurar accés SSH"))}</button>`:`<button class="action-btn" disabled><span data-i18n="Configurar">Configurar</span> <small data-i18n="Pendent">Pendent</small></button>`)
                : ""}
              ${item.optional && item.state==="setup_required" && !item.guidance_skipped
                ? `<button class="mini-btn" data-skip-guidance="${esc(item.id)}">${esc(window.PCCI18n.t("Ara no"))}</button>`
                : ""}
              ${item.optional && item.guidance_skipped
                ? `<button class="mini-btn" data-resume-guidance="${esc(item.id)}">${esc(window.PCCI18n.t("Reprendre"))}</button>`
                : ""}
            </div>
          </div>`;}).join("")}
      </div>`:""}
      ${setupRequired?`<div class="overview-proxmox-setup">${proxmoxSetupPanelHtml(journey.setup)}</div>`:""}
    </section>`;
}

function managedAppHostSetupAction({inSetup=false}={}){
  return `<button class="action-btn managed-host-cta" data-open-managed-host-workspace data-i18n="Gestionar hosts">${esc(window.PCCI18n.t("Gestionar hosts"))}</button>`;
}

function managedHostCurrentStep(setup=managedHostSetup){
  if(setup.batchActive){
    if(setup.batchRun&&!setup.batchRun.running)return 5;
    if(setup.batchRun?.running)return 4;
    if(setup.batchPlans)return 3;
    if(setup.batchBootstrap)return 2;
    return 1;
  }
  if(setup.session?.status==="completed")return 5;
  if(setup.session)return 4;
  if(setup.plan)return 3;
  if(setup.preflight)return 2;
  return 1;
}

function managedHostStepsHtml(setup=managedHostSetup){
  const current=managedHostCurrentStep(setup);
  const labels=setup.batchActive?["Selecció","Inspecció","Revisió","Preparació","Resultat"]:["Host","Preflight","Pla","Preparació","Validació"];
  return `<div class="managed-host-steps" aria-label="${esc(window.PCCI18n.t("Passos de preparació"))}">
    ${labels.map((label,index)=>{
      const step=index+1;
      return `<span class="${step===current?"active":step<current?"done":""}" ${step===current?'aria-current="step"':""}>${step} · ${label}</span>`;
    }).join("")}
  </div>`;
}

function managedHostWorkspaceFooterHtml(setup=managedHostSetup){
  if(setup.batchActive&&setup.batchBootstrap&&!setup.selected&&!setup.batchPlans){
    return `<span class="managed-host-footer-status">${esc(window.PCCI18n.t(setup.bootstrapCollapsed?"Ordre copiada. Executa-la al PVE i després verifica tots els accessos.":"Copia i executa l'ordre al PVE."))}</span><button class="action-btn ${setup.bootstrapCollapsed?"managed-host-primary-action":""}" data-managed-host-batch-verify data-i18n="Ja he executat l'ordre · Verificar tots">Ja he executat l'ordre · Verificar tots</button>`;
  }
  if(setup.batchActive&&setup.batchPlans&&!setup.batchRun){
    const executable=Object.values(setup.batchPlans).filter(x=>x.plan?.executable).length;
    return `<span class="managed-host-footer-status">${esc(window.PCCI18n.t(executable===1?"{count} host preparable. Una sola confirmació iniciarà el batch.":"{count} hosts preparables. Una sola confirmació iniciarà el batch.",{count:executable}))}</span><button class="action-btn managed-host-primary-action" data-managed-host-batch-prepare data-i18n="Confirmar i preparar tots">Confirmar i preparar tots</button>`;
  }
  if(setup.batchActive&&setup.batchRun){
    const run=setup.batchRun;
    if(run.running)return `<span class="managed-host-footer-status">${esc(window.PCCI18n.t("Preparant hosts automàticament ({done}/{total})…",{done:run.done||0,total:run.total||0}))}</span><button class="action-btn managed-host-primary-action" disabled data-i18n="Preparant…">Preparant…</button>`;
    return `<span class="managed-host-footer-status success">${esc(window.PCCI18n.t("Batch finalitzat: {ok} correctes · {failed} amb incidències.",{ok:run.ok||0,failed:(run.failed||[]).length}))}</span><button class="action-btn managed-host-primary-action" data-close-managed-host-workspace data-i18n="Finalitzar">Finalitzar</button>`;
  }
  const selected=(setup.candidates||[]).find(item=>item.id===setup.selected);
  if(setup.loading || setup.candidates===null)
    return `<span class="managed-host-footer-status" data-i18n="Carregant recursos…">Carregant recursos…</span><button class="action-btn managed-host-primary-action" disabled data-i18n="Continua">Continua</button>`;
  if(!selected){
    const count=(setup.selectedIds||[]).length;
    return count
      ? `<span class="managed-host-footer-status">${esc(window.PCCI18n.t(count===1?"{count} host seleccionat.":"{count} hosts seleccionats.",{count:count}))}</span><button class="action-btn managed-host-primary-action" data-managed-host-batch-start>${esc(window.PCCI18n.t(count===1?"Inspeccionar {count} host →":"Inspeccionar {count} hosts →",{count:count}))}</button>`
      : `<span class="managed-host-footer-status" data-i18n="Selecciona un o més hosts preparables.">Selecciona un o més hosts preparables.</span><button class="action-btn managed-host-primary-action" disabled data-i18n="Continua">Continua</button>`;
  }
  if(!setup.preflight)
    return `<span class="managed-host-footer-status" data-i18n="La primera comprovació és read-only.">La primera comprovació és read-only.</span><button class="action-btn managed-host-primary-action" data-managed-host-preflight data-i18n="Executar preflight read-only">Executar preflight read-only</button>`;
  const nextAction=setup.preflight.next_action||{};
  if(setup.preflight.mode==="review_managed" && nextAction.id==="complete" && setup.preflight.ready)
    return `<span class="managed-host-footer-status success" data-i18n="Host verificat correctament.">Host verificat correctament.</span><button class="action-btn managed-host-primary-action" data-close-managed-host-workspace data-i18n="Finalitzar">Finalitzar</button>`;
  if(managedHostActionLivesInline(nextAction))
    return `<span class="managed-host-footer-status">${esc(managedHostInlineActionStatus(setup,nextAction))}</span>`;
  if(!setup.plan && nextAction.id==="review_plan")
    return `<span class="managed-host-footer-status">La inspecció ha acabat; encara no s'ha modificat res.</span><button class="action-btn managed-host-primary-action" data-managed-host-plan data-i18n="Revisar pla de preparació →">Revisar pla de preparació →</button>`;
  if(setup.plan && !setup.session && setup.plan.executable)
    return `<span class="managed-host-footer-status" data-i18n="La preparació només començarà amb confirmació explícita.">La preparació només començarà amb confirmació explícita.</span><button class="action-btn managed-host-primary-action" data-managed-host-prepare data-i18n="Confirmar i preparar">Confirmar i preparar</button>`;
  if(setup.plan && !setup.plan.executable)
    return `<span class="managed-host-footer-status" data-i18n="El preflight conté incompatibilitats.">El preflight conté incompatibilitats.</span><button class="action-btn managed-host-primary-action" disabled data-i18n="Preparació bloquejada">Preparació bloquejada</button>`;
  if(setup.session?.status==="completed")
    return `<span class="managed-host-footer-status success" data-i18n="Host validat i registrat.">Host validat i registrat.</span><button class="action-btn managed-host-primary-action" data-close-managed-host-workspace data-i18n="Finalitzar">Finalitzar</button>`;
  if(setup.session)
    return `<span class="managed-host-footer-status" data-i18n="Preparació en curs. No tanquis PCC.">Preparació en curs. No tanquis PCC.</span><button class="action-btn managed-host-primary-action" disabled data-i18n="Preparant…">Preparant…</button>`;
  return `<span class="managed-host-footer-status" data-i18n="Preflight complet.">Preflight complet.</span><button class="action-btn" data-managed-host-preflight data-i18n="Repetir preflight">Repetir preflight</button>`;
}
function managedHostActionLivesInline(nextAction={}){
  return nextAction.tone==="attention"&&nextAction.actor==="user";
}

function managedHostInlineActionStatus(setup,nextAction){
  if(nextAction.id==="restart_required"&&setup.restartVerification?.status==="checking")
    return `Reiniciant i esperant que ${nextAction.restart?.name||"el contenidor"} torni a estar disponible…`;
  if(nextAction.id==="temporary_access"&&setup.bootstrapVerification?.status==="checking")
    return "Comprovant el canal temporal i completant la inspecció…";
  if(nextAction.id==="assisted_step"&&setup.assistedVerification?.status==="checking")
    return "Tornant a consultar Proxmox i verificant el canvi…";
  return "Completa l'acció destacada per continuar; el footer no iniciarà cap canvi.";
}

function managedHostInlineActionButtonsHtml(setup,nextAction){
  if(!managedHostActionLivesInline(nextAction))return "";
  if(nextAction.id==="temporary_access"&&!setup.bootstrap&&setup.accessMode!=="existing")return `
    <div class="managed-host-current-actions">
      <button class="action-btn primary" data-managed-host-bootstrap data-i18n="Generar instruccions">Generar instruccions</button>
      <button class="action-btn" data-managed-host-existing-access data-i18n="Ja tinc accés administratiu">Ja tinc accés administratiu</button>
    </div>`;
  if(nextAction.id==="temporary_access"&&setup.bootstrap){
    const checking=setup.bootstrapVerification?.status==="checking";
    return `<div class="managed-host-current-actions">
      <button class="action-btn primary" data-managed-host-bootstrap-inspect ${checking?"disabled":""}>${checking?"Comprovant…":setup.bootstrapVerification?.status==="failed"?"Tornar a comprovar":"Ja he executat l'ordre · Verificar i continuar"}</button>
    </div>`;
  }
  if(nextAction.id==="assisted_step"){
    const checking=setup.assistedVerification?.status==="checking";
    return `<div class="managed-host-current-actions">
      <button class="action-btn primary" data-managed-host-assisted-verify ${checking?"disabled":""}>${checking?"Comprovant…":setup.assistedVerification?.status==="failed"?"Tornar a comprovar":"Ja he executat l'ordre · Verificar i continuar"}</button>
    </div>`;
  }
  if(nextAction.id==="restart_required"){
    const checking=setup.restartVerification?.status==="checking";
    const label=setup.restartVerification?.status==="failed"
      ? "Tornar a comprovar"
      : nextAction.restart?.mode==="automatic"
        ? "Reiniciar i continuar"
        : "Ja he reiniciat el contenidor · Verificar i continuar";
    return `<div class="managed-host-current-actions">
      <button class="action-btn primary" data-managed-host-restart ${checking?"disabled":""}>${checking?"Reiniciant i comprovant…":label}</button>
    </div>`;
  }
  return "";
}

function managedHostBatchRemaining(setup=managedHostSetup){
  const completed=new Set(setup.batchCompleted||[]);
  return (setup.selectedIds||[]).filter(id=>!completed.has(id)&&id!==setup.selected);
}

function managedAppHostSetupHtml(){
  const setup=managedHostSetup;
  const selected=(setup.candidates||[]).find(item=>item.id===setup.selected);
  const selecting=!selected||!setup.preflight;
  const selectedIds=new Set(setup.selectedIds||[]);
  return `<section class="managed-host-wizard">
    ${selecting&&!setup.batchActive?`<div class="managed-host-intro">
        <h2 data-i18n="Selecciona els hosts que vols gestionar">Selecciona els hosts que vols gestionar</h2>
        <p data-i18n="Pots seleccionar-ne un o diversos. PCC comprovarà què necessita cadascun abans de fer cap canvi.">Pots seleccionar-ne un o diversos. PCC comprovarà què necessita cadascun abans de fer cap canvi.</p>
      </div>`:""}
    ${setup.error?`<div class="setup-feedback error">${esc(pccDisplayMessage(setup.error))}</div>`:""}
    ${setup.batchActive&&setup.batchPlans?managedHostBatchReviewHtml(setup):""}
    ${setup.candidates===null?`
      <div class="managed-host-loading" data-i18n="Carregant recursos descoberts…">Carregant recursos descoberts…</div>
    `:setup.batchActive&&setup.batchBootstrap&&!setup.selected&&!setup.bootstrapCollapsed?`
      <div class="managed-host-guidance temporary_access tone-attention managed-host-bootstrap-guidance">
        <div class="setup-kicker" data-i18n="Accés temporal batch">Accés temporal batch</div>
        <div class="managed-host-result-head"><h3>Una sola ordre per ${(setup.batchBootstrap.entries||[]).filter(item=>item.ok).length} hosts</h3><span class="overview-badge temporary_access">PVE</span></div>
        <p>Aquesta ordre només crea l'accés temporal PCC als hosts seleccionats. No instal·la Docker, no toca storage i no prepara els hosts.</p>
        ${setup.bootstrapCollapsed?`<div class="setup-feedback success"><strong data-i18n="✓ Ordre copiada">✓ Ordre copiada</strong><small><span data-i18n="Instruccions plegades.">Instruccions plegades.</span> <button class="mini-btn" data-managed-host-show-bootstrap data-i18n="Mostrar instruccions">Mostrar instruccions</button></small></div>`:`<pre class="managed-host-command">${esc(setup.batchBootstrap.command)}</pre><div class="managed-host-bootstrap-actions"><button class="action-btn managed-host-primary-action" data-managed-host-copy-batch-bootstrap>${esc(window.PCCI18n.t("Copiar ordre per als {count} hosts",{count:(setup.batchBootstrap.entries||[]).filter(item=>item.ok).length}))}</button>${managedHostCopyFeedbackHtml(setup,"batch-bootstrap")}</div>`}
        <div class="managed-host-batch-status">${(setup.batchBootstrap.entries||[]).map(item=>`<span class="${item.ok?"pending":"error"}">${item.ok?"○":"!"} ${esc(item.name||item.resource_id)}${item.ok?"":` · ${esc(pccDisplayMessage(item.error||"No preparable"))}`}</span>`).join("")}</div>
      </div>
    `:selecting&&!setup.batchActive?`
      <div class="managed-host-candidates">
        ${(setup.candidates||[]).map(item=>{
          const checked=selectedIds.has(item.id);
          const managed=item.classification==="managed";
          const relink=item.classification==="relink";
          return `<button class="managed-host-candidate ${checked?"selected":""} ${item.selectable?"":"blocked"} ${managed?"managed":""}"
                  data-managed-host-toggle="${esc(item.id)}" ${item.selectable?"":"disabled"} aria-pressed="${checked?"true":"false"}">
            <span><strong>${checked?"☑ ":managed?"✓ ":"☐ "}${esc(item.name)}</strong><small>${esc(item.resource.node)} · ${esc(item.resource.type.toUpperCase())} ${item.resource.vmid}${managementIpSuffix(item.management_ip)}</small></span>
            <em>${managed?"Ja Managed":relink?"Torna a vincular":esc(managedHostClassLabel(item.classification))}</em>
            ${item.reasons?.length?`<small>${esc(item.reasons.join(" "))}</small>`:""}
          </button>`;
        }).join("") || `<div class="overview-muted" data-i18n="No hi ha cap CT/VM descobert.">No hi ha cap CT/VM descobert.</div>`}
      </div>
    `:`
      ${managedHostSelectedSummaryHtml(setup,selected)}
      ${setup.batchActive?managedHostBatchStatusHtml(setup):""}
      ${setup.session?managedHostSessionHtml(setup.session,selected):managedHostPreflightHtml(setup,selected)}
    `}
  </section>`;
}

function managedHostBatchSummaryText(value,fallback="Preparat per al batch"){
  if(value==null||value==="")return fallback;
  if(typeof value==="string"||typeof value==="number"||typeof value==="boolean")return String(value);
  if(Array.isArray(value))return value.map(item=>managedHostBatchSummaryText(item,"")).filter(Boolean).join(" · ")||fallback;
  if(typeof value==="object"){
    for(const key of ["description","message","detail","label","title","summary","reason"]){
      const candidate=value[key];
      if(typeof candidate==="string"&&candidate.trim())return candidate.trim();
    }
  }
  return fallback;
}

function managedHostBatchReviewHtml(setup=managedHostSetup){
  const run=setup.batchRun;
  const failedById=new Map((run?.failed||[]).map(item=>[item.id,item]));
  const completed=new Set(setup.batchCompleted||[]);
  const rows=(setup.selectedIds||[]).map(id=>{
    const candidate=(setup.candidates||[]).find(item=>item.id===id)||{};
    const item=setup.batchPlans?.[id]||{};
    const pf=item.preflight||{};
    const plan=item.plan;
    const changes=plan?.changes||plan?.steps||[];
    const changeCount=Array.isArray(changes)?changes.length:Number(plan?.change_count||0);
    let state="Sense canvis",cls="success",icon="✓",detail=managedHostBatchSummaryText(item.error||plan?.summary||pf.summary);
    if(run){
      const failure=failedById.get(id);
      if(failure){state="Incidència";cls="error";icon="✕";detail=failure.error||"La preparació no s'ha pogut completar.";}
      else if(completed.has(id)){state="Correcte";cls="success";icon="✓";detail="Preparat, validat i registrat correctament.";}
      else if(run.current===id){state="En curs";cls="active";icon="●";detail="Preparant i validant aquest host…";}
      else {state="Pendent";cls="waiting";icon="○";detail="Esperant el seu torn.";}
    }else if(item.error){state="Requereix atenció";cls="error";icon="!";}
    else if(plan&&!plan.executable){state="Bloquejat";cls="error";icon="!";}
    else if(changeCount>0){state=`${changeCount} canvi${changeCount===1?"":"s"}`;cls="pending";icon="●";}
    else if(pf.mode==="adopt_existing_runtime"||pf.existing_runtime){state="Preservar / adoptar";cls="success";icon="✓";}
    return `<div class="managed-host-batch-review-row ${cls}"><strong><span class="managed-host-batch-row-icon">${icon}</span>${esc(candidate.name||id)}</strong><span class="${cls}">${esc(state)}</span><small>${esc(detail)}</small></div>`;
  }).join("");
  const finished=run&&!run.running;
  const title=!run?"Revisa una vegada, prepara tots":run.running?`Preparant ${Math.min((run.done||0)+1,run.total||0)} de ${run.total||0} hosts`:"Preparació completada";
  const subtitle=!run?"PCC ha inspeccionat els hosts seleccionats. No s'ha modificat res encara.":run.running?`Ja n'hi ha ${run.done||0} de ${run.total||0} processats. PCC continuarà automàticament amb la resta.`:`${run.ok||0} correctes · ${(run.failed||[]).length} amb incidències.`;
  return `<div class="managed-host-batch-review ${run?.running?"running":finished?"finished":""}">
    <div class="setup-kicker">${run?"Preparació batch":"Resum global"}</div><h3>${title}</h3>
    <p>${subtitle}</p>
    ${rows}
    ${!run?`<label class="managed-host-batch-confirm"><input id="managedHostBatchConfirm" type="checkbox"> <span data-i18n="He revisat el resum i autoritzo els canvis indicats per a tots els hosts preparables.">He revisat el resum i autoritzo els canvis indicats per a tots els hosts preparables.</span></label>`:""}
    ${run?.failed?.length?`<div class="setup-feedback error">${run.failed.map(x=>`${esc(x.name||x.id)} · ${esc(pccDisplayMessage(x.error))}`).join("<br>")}</div>`:""}
  </div>`;
}

function managedHostBatchStatusHtml(setup=managedHostSetup){
  const ids=setup.selectedIds||[];
  if(ids.length<2)return "";
  const completed=new Set(setup.batchCompleted||[]);
  return `<div class="managed-host-batch-status">
    ${ids.map(id=>{
      const item=(setup.candidates||[]).find(candidate=>candidate.id===id);
      const state=completed.has(id)?"done":id===setup.selected?"active":"pending";
      return `<span class="${state}">${completed.has(id)?"✓":id===setup.selected?"●":"○"} ${esc(item?.name||id)}</span>`;
    }).join("")}
  </div>`;
}

function managedHostCanChangeSelection(setup=managedHostSetup){
  return !setup.plan&&!setup.session&&!setup.bootstrap
    &&setup.bootstrapVerification?.status!=="checking"
    &&setup.assistedVerification?.status!=="checking"
    &&setup.restartVerification?.status!=="checking";
}

function managedHostSelectedSummaryHtml(setup,selected){
  if(!selected)return "";
  const system=(setup.preflight?.checks||[]).find(item=>item.id==="guest_system")?.detail;
  const resource=selected.resource||{};
  const resourceLabel=resource.type==="lxc"?`CT${Number(resource.vmid)||""}`:`VM${Number(resource.vmid)||""}`;
  return `<div class="managed-host-selected-summary">
    <div><span class="setup-kicker" data-i18n="Host seleccionat">Host seleccionat</span><strong>${esc(selected.name)}</strong><small>${esc(resourceLabel)}${managementIpSuffix(selected.management_ip)} · ${esc(resource.type?.toUpperCase()||"")}${system?` · ${esc(system)}`:""}</small></div>
    ${managedHostCanChangeSelection(setup)?`<button class="mini-btn" data-managed-host-change data-i18n="Canviar host">Canviar host</button>`:""}
  </div>`;
}

function closeManagedHostWorkspace(){
  cancelManagedHostRestartPolling({pause:true});
  cancelManagedHostSessionPolling();
  managedHostWorkspaceOpen=false;
  resetManagedHostFlow();
  managedHostSetup.candidates=null;
  managedHostSetup.selectedIds=[];
  managedHostSetup.batchCompleted=[];
  managedHostSetup.batchActive=false;
  managedHostSetup.batchBootstrap=null;
  managedHostSetup.batchBootstrapResults=null;
  managedHostSetup.batchPlans=null;
  managedHostSetup.batchRun=null;
  document.body.classList.remove("managed-host-workspace-open");
  document.getElementById("managedHostWorkspace")?.remove();
}

function renderManagedHostWorkspace(){
  if(!managedHostWorkspaceOpen)return;
  let overlay=document.getElementById("managedHostWorkspace");
  if(!overlay){
    overlay=document.createElement("div");
    overlay.id="managedHostWorkspace";
    overlay.className="managed-host-workspace-overlay";
    document.body.appendChild(overlay);
  }
  overlay.innerHTML=`
    <div class="managed-host-workspace" role="dialog" aria-modal="true" aria-labelledby="managedHostWorkspaceTitle" tabindex="-1">
      <header class="managed-host-workspace-header">
        <div><div class="setup-kicker">Configuració d'Apps</div><h2 id="managedHostWorkspaceTitle" data-i18n="Managed App Host">Managed App Host</h2></div>
        <button class="discover-dialog-close" type="button" data-close-managed-host-workspace aria-label="${esc(window.PCCI18n.t("Tancar"))}" title="${esc(window.PCCI18n.t("Tancar"))}">×</button>
      </header>
      <div class="managed-host-workspace-steps">${managedHostStepsHtml()}</div>
      <div class="managed-host-workspace-body">${managedAppHostSetupHtml()}</div>
      <footer class="managed-host-workspace-footer">${managedHostWorkspaceFooterHtml()}</footer>
    </div>`;
  document.body.classList.add("managed-host-workspace-open");
  overlay.onclick=event=>{if(event.target===overlay)closeManagedHostWorkspace()};
  overlay.querySelectorAll("[data-close-managed-host-workspace]").forEach(button=>button.onclick=closeManagedHostWorkspace);
  bindManagedHostInteractions(renderManagedHostWorkspace);
}

function openManagedHostWorkspace(){
  if(!managedHostWorkspaceOpen){
    resetManagedHostFlow();
    managedHostSetup.candidates=null;
    managedHostSetup.selectedIds=[];
    managedHostSetup.batchCompleted=[];
    managedHostSetup.batchActive=false;
    managedHostSetup.batchBootstrap=null;
    managedHostSetup.batchBootstrapResults=null;
  managedHostSetup.batchPlans=null;
  managedHostSetup.batchRun=null;
  }
  managedHostWorkspaceOpen=true;
  renderManagedHostWorkspace();
  loadManagedHostCandidates(renderManagedHostWorkspace);
  if(managedHostSetup.session&&["created","running"].includes(managedHostSetup.session.status))
    pollManagedHostPreparation(managedHostSetup.session.id,renderManagedHostWorkspace);
  setTimeout(()=>document.querySelector(".managed-host-workspace")?.focus(),0);
}

function managedHostClassLabel(value){
  return ({candidate:"Candidat",relink:"Torna a vincular",managed:"Managed",limited:"Limited",readonly:"Readonly",protected:"Protegit",incompatible:"No preparable"})[value]||value;
}

function managedHostGuidanceClass(nextAction={}){
  const tones=new Set(["attention","success","danger"]);
  const tone=tones.has(nextAction.tone)?` tone-${nextAction.tone}`:"";
  return `managed-host-guidance ${esc(nextAction.id||"")}${tone}`;
}

function managedHostPreflightProgressHtml(preflight){
  const checks=preflight.checks||[];
  const action=preflight.next_action?.id;
  const access=checks.find(item=>item.id==="restricted_access");
  const features=checks.find(item=>item.id==="lxc_features");
  const deferred=checks.some(item=>item.status==="deferred");
  const accessDone=access?.status==="ok"||!deferred;
  const featuresDone=!features||(features.status==="ok"&&action!=="restart_required");
  const inspectionDone=accessDone&&featuresDone&&!deferred
    &&!["temporary_access","assisted_step","restart_required"].includes(action);
  const items=[
    {label:"Accés",state:accessDone?"done":action==="temporary_access"?"active":"pending"},
    {label:features?"Features LXC":"Requisits",state:featuresDone?"done":["assisted_step","restart_required"].includes(action)?"active":"pending"},
    {label:"Inspecció",state:inspectionDone?"done":accessDone&&featuresDone?"active":"pending"},
  ];
  return `<div class="managed-host-micro-progress" aria-label="${esc(window.PCCI18n.t("Progrés del preflight"))}">
    ${items.map(item=>`<span class="${item.state}" ${item.state==="active"?'aria-current="step"':""}><i></i>${esc(item.label)}<em>${item.state==="done"?"✓":item.state==="active"?"●":""}</em></span>`).join("")}
  </div>`;
}

function managedHostPreflightHtml(setup,selected){
  if(!setup.preflight)return `
    <div class="managed-host-access">
      <h3 data-i18n="Inspecció read-only">Inspecció read-only</h3>
      <p>Primer PCC comprovarà Proxmox sense modificar res. L'adreça és opcional: en un LXC, PCC intentarà descobrir-la automàticament.</p>
      <div class="setup-form">
        <label>Adreça SSH<input id="managedHostAddress" value="${esc(setup.address||"")}" autocomplete="off" placeholder="${esc(window.PCCI18n.t("IP o hostname"))}"></label>
        <label>Port<input id="managedHostPort" type="number" value="${Number(setup.port||22)}" min="1" max="65535"></label>
        <label class="setup-wide">Directori d'apps<input id="managedHostStorageRoot" value="${esc(setup.storageRoot||"/srv/pcc/apps")}" autocomplete="off"></label>
      </div>
    </div>`;
  const preflight=setup.preflight;
  const manualAccess=(preflight.checks||[]).find(item=>item.id==="restricted_access"&&item.resolution==="manual");
  const deferred=(preflight.checks||[]).filter(item=>(item.blocked_by||[]).includes("restricted_access"));
  const passed=(preflight.checks||[]).filter(item=>item.status==="ok");
  const blockers=(preflight.checks||[]).filter(item=>item.resolution==="blocker");
  const automatic=(preflight.checks||[]).filter(item=>item.resolution==="automatic");
  const nextAction=preflight.next_action||{};
  if(manualAccess&&selected.resource.type==="lxc"&&setup.bootstrap)return `
    <div class="managed-host-preflight managed-host-bootstrap-stage">
      ${managedHostPreflightProgressHtml(preflight)}
      ${managedHostBootstrapHtml(setup,preflight)}
      ${managedHostTechnicalPreflightHtml(preflight)}
    </div>`;
  if(nextAction.id==="assisted_step")return `
    <div class="managed-host-preflight managed-host-bootstrap-stage">
      ${managedHostPreflightProgressHtml(preflight)}
      ${managedHostAssistedActionHtml(setup,preflight)}
      ${managedHostTechnicalPreflightHtml(preflight)}
    </div>`;
  if(nextAction.id==="restart_required")return `
    <div class="managed-host-preflight managed-host-bootstrap-stage">
      ${managedHostPreflightProgressHtml(preflight)}
      ${managedHostRestartActionHtml(setup,preflight)}
      ${managedHostTechnicalPreflightHtml(preflight)}
    </div>`;
  return `
    <div class="managed-host-preflight">
      ${managedHostPreflightProgressHtml(preflight)}
      ${preflight.mode==="adopt_existing_runtime"?`<div class="managed-host-deferred-summary ready"><strong data-i18n="Host Docker existent · mode preservació">Host Docker existent · mode preservació</strong><span>PCC conservarà Docker, Compose, storage i configuració actuals. Només prepararà l'accés restringit necessari per inventariar i gestionar les apps existents.</span></div>`:""}
      <div class="${managedHostGuidanceClass(nextAction)}">
        <div class="setup-kicker" data-i18n="Què he de fer ara?">Què he de fer ara?</div>
        <div class="managed-host-result-head"><h3>${esc(nextAction.title||"Revisar el preflight")}</h3>${managedHostPreflightBadge(preflight)}</div>
        <p>${esc(nextAction.detail||"")}</p>
        ${managedHostInlineActionButtonsHtml(setup,nextAction)}
        ${manualAccess&&!setup.bootstrap&&setup.accessMode==="existing"?managedHostExistingAccessHtml():""}
      </div>
      ${deferred.length?`<div class="managed-host-deferred-summary"><strong>${deferred.length} comprovacions es faran automàticament després</strong><span>Arquitectura, sistema, Docker, Compose, lifecycle, storage, permisos i espai depenen d'aquest únic accés.</span></div>`:""}
      ${nextAction.id==="review_plan"?`<div class="managed-host-deferred-summary ready"><strong>${automatic.length} ${automatic.length===1?"canvi preparable detectat":"canvis preparables detectats"}</strong><span data-i18n="PCC els explicarà al pla abans de demanar cap confirmació.">PCC els explicarà al pla abans de demanar cap confirmació.</span></div>`:""}
      ${passed.length?`<div class="managed-host-passed-summary">✓ ${passed.length} ${passed.length===1?"comprovació superada":"comprovacions superades"}</div>`:""}
      ${blockers.length?`<div class="managed-host-real-blockers"><strong>${blockers.length} incompatibilitat(s) real(s)</strong>${blockers.map(item=>`<span>${esc(item.label)} · ${esc(item.detail)}</span>`).join("")}</div>`:""}
      ${manualAccess&&selected.resource.type==="lxc"?managedHostBootstrapHtml(setup,preflight):""}
      ${managedHostTechnicalPreflightHtml(preflight)}
      ${setup.plan?managedHostPlanHtml(setup.plan):""}
    </div>`;
}

function managedHostExistingAccessHtml(){
  return `<div class="managed-host-access embedded">
    <h3 data-i18n="Accés administratiu existent">Accés administratiu existent</h3>
    <p data-i18n="PCC l'usarà només per completar la inspecció i el descartarà immediatament.">PCC l'usarà només per completar la inspecció i el descartarà immediatament.</p>
    <div class="setup-form">
      <label><span data-i18n="Usuari administrador">Usuari administrador</span><input id="managedHostAdminUser" autocomplete="username" placeholder="root"></label>
      <label><span data-i18n="Password temporal">Password temporal</span><input id="managedHostAdminPassword" type="password" autocomplete="current-password"></label>
      <label class="setup-wide"><span data-i18n="Fingerprint confirmada">Fingerprint confirmada</span><input id="managedHostFingerprint" autocomplete="off" placeholder="SHA256:…"></label>
    </div>
    <div class="managed-host-current-actions"><button class="action-btn" data-managed-host-access-back data-i18n="Enrere">Enrere</button><button class="action-btn primary" data-managed-host-inspect data-i18n="Inspeccionar i continuar">Inspeccionar i continuar</button></div>
  </div>`;
}

function managedHostTechnicalPreflightHtml(preflight){
  return `<details class="managed-host-technical">
    <summary data-i18n="Detall tècnic del preflight">Detall tècnic del preflight</summary>
    ${preflight.host_key?.fingerprints?.length?`<div class="feature-state-detail">Fingerprint SSH: <code>${esc(preflight.host_key.fingerprints.join(", "))}</code></div>`:""}
    <div class="managed-host-checks">
      ${(preflight.checks||[]).map(item=>`<div class="managed-host-check ${esc(item.status)}">
        <span></span><div><strong>${esc(item.label)}</strong><small>${esc(item.detail)}</small>
        ${managedHostTechnicalDetailHtml(item)}</div><em>${esc(managedHostResolutionLabel(item.resolution,item.status))}</em>
      </div>`).join("")}
    </div>
  </details>`;
}

function managedHostTechnicalDetailHtml(item){
  const detail=String(item.detail||"").trim().replace(/\s+/g," ");
  const technical=String(item.technical_detail||"").trim().replace(/\s+/g," ");
  return technical&&technical!==detail?`<small>${esc(item.technical_detail)}</small>`:"";
}

function managedHostResolutionLabel(resolution,status){
  return ({ready:"Preparat",automatic:"Automàtic",manual:"Pas assistit",blocker:"Incompatible"})[resolution]
    ||({warning:"Pendent d'inspecció",needs_prepare:"Preparació pendent"})[status]
    ||status;
}

function managedHostPreflightBadge(preflight){
  const action=preflight.next_action?.id;
  const label=({temporary_access:"Acció necessària",assisted_step:"Acció necessària",restart_required:"Reinici pendent",review_plan:"Preparat per revisar",resolve_incompatibility:"Incompatible",complete:"Preparat"})[action]
    ||({ready:"Preparat",needs_prepare:"Preparació pendent",blocked:"Incompatible"})[preflight.status]||preflight.status;
  return `<span class="overview-badge ${esc(action||preflight.status||"")}">${esc(label)}</span>`;
}

function managedHostBootstrapHtml(setup,preflight){
  if(!setup.bootstrap)return "";
  const verification=setup.bootstrapVerification;
  const selected=(setup.candidates||[]).find(item=>item.id===setup.selected);
  return `<div class="${managedHostGuidanceClass(preflight.next_action)} managed-host-bootstrap-guidance">
    <div class="setup-kicker" data-i18n="Què he de fer ara?">Què he de fer ara?</div>
    <div class="managed-host-result-head"><h3 data-i18n="Pas manual necessari">Pas manual necessari</h3><span class="overview-badge temporary_access" data-i18n="Requereix la teva acció">Requereix la teva acció</span></div>
    <p>PCC ha preparat l'ordre, però encara no s'ha modificat <strong>${esc(selected?.name||"el guest")}</strong>.</p>
    <ol class="managed-host-manual-steps">
      <li>Obre el Shell del node Proxmox <strong>${esc(setup.bootstrap.node)}</strong>.</li>
      <li data-i18n="Copia i executa aquesta ordre:">Copia i executa aquesta ordre:</li>
    </ol>
    ${setup.bootstrapCollapsed?`<div class="setup-feedback success"><strong data-i18n="✓ Ordre copiada">✓ Ordre copiada</strong><small><span data-i18n="L'ordre queda plegada perquè puguis continuar.">L'ordre queda plegada perquè puguis continuar.</span> <button class="mini-btn" data-managed-host-show-bootstrap data-i18n="Mostrar instruccions">Mostrar instruccions</button></small></div>`:`<pre class="managed-host-command">${esc(setup.bootstrap.command)}</pre>
    <div class="managed-host-bootstrap-actions">
      <button class="action-btn primary" data-managed-host-copy-bootstrap data-i18n="Copiar ordre">Copiar ordre</button>
      ${managedHostCopyFeedbackHtml(setup,"bootstrap")}
    </div>`}
    <div class="managed-host-manual-return"><strong>3.</strong><span>Quan l'ordre hagi acabat, torna aquí i prem «Ja he executat l'ordre · Verificar i continuar».</span></div>
    <div class="managed-host-passed-summary" data-i18n="✓ Preflight read-only completat">✓ Preflight read-only completat</div>
    ${verification?.status==="checking"?`<div class="setup-feedback info" role="status" data-i18n="Comprovant si PCC ja pot connectar i executant la inspecció dependent…">Comprovant si PCC ja pot connectar i executant la inspecció dependent…</div>`:""}
    ${verification?.status==="failed"?`<div class="setup-feedback error" role="alert"><strong>${esc(pccDisplayMessage(verification.message))}</strong>${verification.detail?`<small>${esc(verification.detail)}</small>`:""}</div>`:""}
    ${managedHostInlineActionButtonsHtml(setup,preflight.next_action||{})}
    <details class="managed-host-technical">
      <summary data-i18n="Detall tècnic i verificació">Detall tècnic i verificació</summary>
      <p>Node <strong>${esc(setup.bootstrap.node)}</strong>. Es crea una clau efímera i un usuari temporal restringit a l'script de preparació; la clau privada no surt del backend.</p>
      <div class="setup-form">
        <label>Adreça SSH<input id="managedHostBootstrapAddress" value="${esc(setup.address||preflight.suggested_addresses?.[0]||"")}" autocomplete="off"></label>
        <label>Port<input id="managedHostBootstrapPort" type="number" value="${Number(setup.port||22)}" min="1" max="65535"></label>
        <label class="setup-wide">Fingerprint SSH fixada<input id="managedHostBootstrapFingerprint" value="${esc(setup.bootstrapFingerprint||setup.bootstrap.host_key_fingerprint||"")}" autocomplete="off" placeholder="SHA256:…" readonly></label>
      </div>
    </details>
  </div>`;
}

function managedHostAssistedActionHtml(setup,preflight){
  const nextAction=preflight.next_action||{};
  const action=nextAction.assisted_action||{};
  const verification=setup.assistedVerification;
  return `<div class="${managedHostGuidanceClass(nextAction)} managed-host-bootstrap-guidance">
    <div class="setup-kicker" data-i18n="Què he de fer ara?">Què he de fer ara?</div>
    <div class="managed-host-result-head"><h3>${esc(nextAction.title)}</h3><span class="overview-badge temporary_access" data-i18n="Requereix la teva acció">Requereix la teva acció</span></div>
    <p>${esc(nextAction.detail)}</p>
    <ol class="managed-host-manual-steps">
      <li>Obre el Shell del node Proxmox <strong>${esc(action.node)}</strong>.</li>
      <li data-i18n="Copia i executa aquesta ordre:">Copia i executa aquesta ordre:</li>
    </ol>
    <pre class="managed-host-command">${esc(action.command||"")}</pre>
    <div class="managed-host-bootstrap-actions">
      <button class="action-btn primary" data-managed-host-copy-assisted data-i18n="Copiar ordre">Copiar ordre</button>
      ${managedHostCopyFeedbackHtml(setup,"assisted")}
    </div>
    <div class="managed-host-manual-return"><strong>3.</strong><span>Torna aquí i prem «Ja he executat l'ordre · Verificar i continuar».</span></div>
    ${verification?.status==="checking"?`<div class="setup-feedback info" role="status" data-i18n="Tornant a consultar Proxmox…">Tornant a consultar Proxmox…</div>`:""}
    ${verification?.status==="failed"?`<div class="setup-feedback error" role="alert"><strong>${esc(pccDisplayMessage(verification.message))}</strong>${verification.detail?`<small>${esc(verification.detail)}</small>`:""}</div>`:""}
    ${managedHostInlineActionButtonsHtml(setup,nextAction)}
    <details class="managed-host-technical">
      <summary data-i18n="Detall / Fer-ho manualment">Detall / Fer-ho manualment</summary>
      <p>L'ordre llegeix les features actuals, modifica només les requerides i verifica el resultat. Les altres features es conserven.</p>
      ${(action.manual_alternative||[]).length?`<ol>${action.manual_alternative.map(item=>`<li>${esc(item)}</li>`).join("")}</ol>`:""}
    </details>
  </div>`;
}

function managedHostRestartActionHtml(setup,preflight){
  const nextAction=preflight.next_action||{};
  const restart=nextAction.restart||{};
  const verification=setup.restartVerification;
  const automatic=restart.mode==="automatic";
  return `<div class="${managedHostGuidanceClass(nextAction)} managed-host-bootstrap-guidance">
    <div class="setup-kicker" data-i18n="Què he de fer ara?">Què he de fer ara?</div>
    <div class="managed-host-result-head"><h3>${esc(nextAction.title)}</h3><span class="overview-badge temporary_access" data-i18n="Reinici pendent">Reinici pendent</span></div>
    <p>${esc(nextAction.detail)}</p>
    ${automatic?`<div class="managed-host-deferred-summary"><strong data-i18n="PCC pot executar el reinici">PCC pot executar el reinici</strong><span data-i18n="No es repetirà el canvi de features; després PCC esperarà que el contenidor torni a estar running.">No es repetirà el canvi de features; després PCC esperarà que el contenidor torni a estar running.</span></div>`:`
      <ol class="managed-host-manual-steps"><li>Obre el Shell del node Proxmox <strong>${esc(restart.node)}</strong>.</li><li data-i18n="Copia i executa aquesta ordre:">Copia i executa aquesta ordre:</li></ol>
      <pre class="managed-host-command">${esc(restart.command||"")}</pre>
      <div class="managed-host-bootstrap-actions"><button class="action-btn primary" data-managed-host-copy-restart data-i18n="Copiar ordre">Copiar ordre</button>${managedHostCopyFeedbackHtml(setup,"restart")}</div>
      <div class="managed-host-manual-return"><strong>3.</strong><span data-i18n="Torna aquí quan el contenidor estigui running.">Torna aquí quan el contenidor estigui running.</span></div>`}
    ${verification?.status==="checking"?`<div class="setup-feedback info managed-host-live-status" role="status"><span></span><strong>${esc(verification.message||window.PCCI18n.t("Reiniciant {name}…",{name:restart.name||window.PCCI18n.t("el contenidor")}))}</strong><small data-i18n="PCC comprova Proxmox i continuarà automàticament quan el guest estigui preparat.">PCC comprova Proxmox i continuarà automàticament quan el guest estigui preparat.</small></div>`:""}
    ${verification?.status==="failed"?`<div class="setup-feedback error" role="alert"><strong>${esc(pccDisplayMessage(verification.message))}</strong>${verification.detail?`<small>${esc(verification.detail)}</small>`:""}</div>`:""}
    ${managedHostInlineActionButtonsHtml(setup,nextAction)}
  </div>`;
}

function managedHostCopyFeedbackHtml(setup,target){
  const feedback=setup.copyFeedback;
  if(!feedback||feedback.target!==target)return "";
  if(feedback.status==="copied")return `<span class="managed-host-copy-status" role="status" data-i18n="✓ Copiat">✓ Copiat</span>`;
  return `<span class="managed-host-copy-status error" role="alert">${esc(pccDisplayMessage(feedback.message||"No s'ha pogut copiar. Selecciona l'ordre manualment."))}</span>`;
}

function managedHostPlanHtml(plan){
  return `<div class="managed-host-plan">
    <h3 data-i18n="Pla de preparació">Pla de preparació</h3>
    ${managedHostPlanDetailsHtml(plan)}
    ${plan.executable?`
      <div class="setup-form">
        ${managedHostSetup.bootstrap?`<div class="setup-feedback success setup-wide" data-i18n="Accés efímer preparat. PCC no necessita cap password.">Accés efímer preparat. PCC no necessita cap password.</div>`:`
          <label><span data-i18n="Usuari administrador temporal">Usuari administrador temporal</span><input id="managedHostPrepareUser" autocomplete="username" placeholder="root"></label>
          <label><span data-i18n="Password temporal">Password temporal</span><input id="managedHostPreparePassword" type="password" autocomplete="current-password"></label>
          <label class="setup-wide"><span data-i18n="Fingerprint SSH confirmada">Fingerprint SSH confirmada</span><input id="managedHostPrepareFingerprint" autocomplete="off" placeholder="SHA256:…"></label>`}
        <label class="setup-check"><input id="managedHostConfirm" type="checkbox"><span><span data-i18n="He revisat el pla i autoritzo explícitament els canvis automàtics indicats.">He revisat el pla i autoritzo explícitament els canvis automàtics indicats.</span><small data-i18n="Inclou canvis PVE/LXC i un reinici només quan apareixen al pla.">Inclou canvis PVE/LXC i un reinici només quan apareixen al pla.</small></span></label>
      </div>
    `:""}
  </div>`;
}

function managedHostPlanDetailsHtml(plan){
  return `${(plan.actions||[]).map(item=>`<div class="managed-host-plan-action"><span>${item.scope==="proxmox"?"PVE/LXC":"Guest"}</span><div><strong>${esc(item.label)}</strong><small>${esc(item.detail)}</small></div></div>`).join("")}
    ${(plan.manual_steps||[]).map(item=>`<div class="setup-feedback warning"><strong>${esc(window.PCCI18n.t("{label} · Pas assistit",{label:window.PCCI18n.t(item.label)}))}</strong><br>${esc(pccDisplayMessage(item.detail))}<ul>${(item.instructions||[]).map(step=>`<li>${esc(pccDisplayMessage(step))}</li>`).join("")}</ul></div>`).join("")}
    ${(plan.blockers||[]).length?`<div class="setup-feedback error">${esc(window.PCCI18n.t("Hi ha {count} incompatibilitat(s). PCC no improvisarà canvis host-level.",{count:plan.blockers.length}))}</div>`:""}
    <div class="managed-host-rollback"><strong data-i18n="Rollback">Rollback</strong><ul>${(plan.rollback||[]).map(item=>`<li>${esc(item)}</li>`).join("")}</ul></div>`;
}

function managedHostSessionStatusLabel(status){
  return ({pending:"Pendent",running:"En curs",completed:"Completat",failed:"Error"})[status]||status;
}

function managedHostSessionHtml(session,selected){
  const name=selected?.name||"el host";
  const running=["created","running"].includes(session.status);
  const title=session.status==="completed"
    ? `${name} ja és Managed App Host`
    : session.status==="failed"
      ? `La preparació de ${name} ha fallat`
      : `Preparant ${name}…`;
  return `<div class="managed-host-session ${esc(session.status)}">
    <div class="managed-host-operation-head">
      <div><span class="setup-kicker" data-i18n="Operació de preparació">Operació de preparació</span><h3>${esc(title)}</h3><p>${running?"PCC està treballant. No cal fer res ni buscar el progrés més avall.":session.status==="completed"?"Validació final i registre managed completats.":"Revisa la fase marcada i el missatge d'error."}</p></div>
      ${overviewBadge(session.status)}
    </div>
    <div class="managed-host-operation-progress">${(session.progress||[]).map(item=>`
      <div class="managed-host-operation-phase ${esc(item.status)}">
        <span class="managed-host-phase-indicator"></span><div><strong>${esc(item.label)}</strong><small>${esc(item.detail||"")}</small></div><em>${esc(managedHostSessionStatusLabel(item.status))}</em>
      </div>`).join("")}</div>
    ${session.error?`<div class="setup-feedback error" role="alert"><strong>${esc(pccDisplayMessage("La fase no s'ha pogut completar."))}</strong><small>${esc(pccDisplayMessage(session.error))}</small></div>`:""}
    ${session.status==="completed"?`<div class="setup-feedback success"><strong data-i18n="Managed App Host validat i registrat.">Managed App Host validat i registrat.</strong><small>${esc(window.PCCI18n.t("Apps ja reconeix {name} com a host managed.",{name}))}</small></div>`:""}
    ${managedHostSetup.plan?`<details class="managed-host-technical managed-host-operation-plan"><summary data-i18n="Pla i rollback">Pla i rollback</summary>${managedHostPlanDetailsHtml(managedHostSetup.plan)}</details>`:""}
  </div>`;
}

async function loadManagedHostCandidates(rerender){
  if(managedHostSetup.loading || managedHostSetup.candidates!==null)return;
  managedHostSetup.loading=true;
  try{
    const response=await fetch("/api/managed-app-hosts/candidates",{cache:"no-store"});
    const data=await response.json();
    if(!data.ok)throw new Error(data.error||"No s'han pogut carregar els candidats");
    managedHostSetup.candidates=data.candidates||[];
    managedHostSetup.selected=data.recommended||null;
  }catch(error){managedHostSetup.error=error.message}
  finally{managedHostSetup.loading=false;rerender()}
}

async function runManagedHostPreflight(rerender,{withCredentials=false}={}){
  const address=document.getElementById("managedHostAddress")?.value
    || managedHostSetup.address||"";
  const port=Number(document.getElementById("managedHostPort")?.value||managedHostSetup.port||22);
  managedHostSetup.address=address;
  managedHostSetup.port=port;
  managedHostSetup.storageRoot=document.getElementById("managedHostStorageRoot")?.value
    || managedHostSetup.storageRoot||"/srv/pcc/apps";
  const access={address,port,storage_root:managedHostSetup.storageRoot};
  if(withCredentials==="bootstrap"){
    access.address=document.getElementById("managedHostBootstrapAddress")?.value||address;
    access.port=Number(document.getElementById("managedHostBootstrapPort")?.value||port);
    access.bootstrap_id=managedHostSetup.bootstrap?.id;
    access.host_key_fingerprint=document.getElementById("managedHostBootstrapFingerprint")?.value
      ||managedHostSetup.bootstrapFingerprint
      ||managedHostSetup.bootstrap?.host_key_fingerprint||"";
    managedHostSetup.address=access.address;
    managedHostSetup.port=access.port;
    managedHostSetup.bootstrapFingerprint=access.host_key_fingerprint;
  }else if(withCredentials){
    access.user=document.getElementById("managedHostAdminUser")?.value||"";
    access.password=document.getElementById("managedHostAdminPassword")?.value||"";
    access.host_key_fingerprint=document.getElementById("managedHostFingerprint")?.value||"";
  }
  managedHostSetup.error=null;
  if(withCredentials==="bootstrap"){
    managedHostSetup.bootstrapVerification={status:"checking"};
    rerender();
  }
  try{
    const response=await fetch("/api/managed-app-hosts/preflight",{
      method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({resource_id:managedHostSetup.selected,temporary_access:access})
    });
    const data=await response.json().catch(()=>{throw new Error(window.PCCI18n.t("Resposta invàlida del servidor ({status})",{status:response.status}))});
    if(!response.ok||!data.ok)throw new Error(data.error||window.PCCI18n.t("Preflight fallit ({status})",{status:response.status}));
    managedHostSetup.preflight=data.preflight;
    managedHostSetup.plan=null;
    managedHostSetup.accessMode=null;
    if(!managedHostSetup.address&&data.preflight.suggested_addresses?.length)managedHostSetup.address=data.preflight.suggested_addresses[0];
    if(withCredentials==="bootstrap"){
      if(data.preflight.next_action?.id==="temporary_access"){
        const selected=(managedHostSetup.candidates||[]).find(item=>item.id===managedHostSetup.selected);
        managedHostSetup.bootstrapVerification={
          status:"failed",
          message:window.PCCI18n.t("Encara no podem connectar amb {name}. Executa l'ordre indicada al Shell de Proxmox i torna-ho a provar.",{name:selected?.name||window.PCCI18n.t("el contenidor")}),
          detail:data.preflight.guest_inspection_error||"El canal temporal encara no respon."
        };
      }else managedHostSetup.bootstrapVerification={status:"completed"};
    }
  }catch(error){
    if(withCredentials==="bootstrap"){
      const selected=(managedHostSetup.candidates||[]).find(item=>item.id===managedHostSetup.selected);
      managedHostSetup.bootstrapVerification={
        status:"failed",
        message:window.PCCI18n.t("No hem pogut comprovar l'accés a {name}. Torna-ho a provar.",{name:selected?.name||window.PCCI18n.t("el contenidor")}),
        detail:error.message
      };
    }else managedHostSetup.error=error.message||"Preflight fallit";
  }finally{
    access.password="";
    rerender();
  }
}

async function generateManagedHostBootstrap(rerender){
  managedHostSetup.error=null;
  const address=managedHostSetup.address||managedHostSetup.preflight?.suggested_addresses?.[0]||"";
  try{
    const response=await fetch("/api/managed-app-hosts/bootstrap-guidance",{
      method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({resource_id:managedHostSetup.selected,address,port:managedHostSetup.port||22})
    });
    const data=await response.json().catch(()=>{throw new Error(window.PCCI18n.t("Resposta invàlida del servidor ({status})",{status:response.status}))});
    if(!response.ok||!data.ok)throw new Error(data.error||"No s'ha pogut generar el pas assistit");
    managedHostSetup.bootstrap=data.bootstrap;
    managedHostSetup.bootstrapFingerprint=data.bootstrap.host_key_fingerprint||"";
    managedHostSetup.bootstrapVerification=null;
    managedHostSetup.bootstrapCopied=false;
    managedHostSetup.bootstrapCollapsed=false;
    managedHostSetup.copyFeedback=null;
    managedHostSetup.address=data.bootstrap.address||address;
    managedHostSetup.port=Number(data.bootstrap.port||managedHostSetup.port||22);
    managedHostSetup.accessMode="bootstrap";
  }catch(error){managedHostSetup.error=error.message||"No s'ha pogut generar el pas assistit"}
  rerender();
}

async function generateManagedHostBatchBootstrap(rerender){
  managedHostSetup.error=null;
  try{
    const response=await fetch("/api/managed-app-hosts/bootstrap-guidance-batch",{
      method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({resource_ids:managedHostSetup.selectedIds||[]})
    });
    const data=await response.json().catch(()=>{throw new Error(window.PCCI18n.t("Resposta invàlida del servidor ({status})",{status:response.status}))});
    if(!response.ok||!data.ok)throw new Error(data.error||"No s'ha pogut generar el bootstrap batch");
    managedHostSetup.batchBootstrap=data.batch;
    managedHostSetup.selected=null;
    managedHostSetup.bootstrapCollapsed=false;
    managedHostSetup.copyFeedback=null;
  }catch(error){managedHostSetup.error=error.message||"No s'ha pogut generar el bootstrap batch"}
  rerender();
}

async function verifyManagedHostBatchBootstrap(rerender){
  const entries=(managedHostSetup.batchBootstrap?.entries||[]).filter(item=>item.ok);
  managedHostSetup.error=null;
  managedHostSetup.batchPlans={};
  rerender();
  for(const entry of entries){
    try{
      const response=await fetch("/api/managed-app-hosts/preflight",{
        method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({resource_id:entry.resource_id,temporary_access:{
          address:entry.address,port:entry.port,bootstrap_id:entry.id,host_key_fingerprint:entry.host_key_fingerprint
        }})
      });
      const data=await response.json();
      if(!response.ok||!data.ok)throw new Error(data.error||window.PCCI18n.t("Preflight fallit ({status})",{status:response.status}));
      if(data.preflight?.next_action?.id!=="review_plan"){
        managedHostSetup.batchPlans[entry.resource_id]={preflight:data.preflight,error:data.preflight?.next_action?.description||"Cal una acció manual abans de preparar aquest host."};
        continue;
      }
      const planResponse=await fetch("/api/managed-app-hosts/plan",{
        method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({resource_id:entry.resource_id,address:entry.address,port:entry.port,storage_root:managedHostSetup.storageRoot})
      });
      const planData=await planResponse.json();
      if(!planResponse.ok||!planData.ok)throw new Error(planData.error||"No s'ha pogut generar el pla");
      managedHostSetup.batchPlans[entry.resource_id]={entry,preflight:data.preflight,plan:planData.plan};
    }catch(error){
      managedHostSetup.batchPlans[entry.resource_id]={entry,error:error.message||"No s'ha pogut inspeccionar"};
    }
    rerender();
  }
  managedHostSetup.selected=null;
  managedHostSetup.batchBootstrapResults=null;
  managedHostSetup.bootstrapCollapsed=true;
  rerender();
}
async function loadManagedHostPlan(rerender){
  const response=await fetch("/api/managed-app-hosts/plan",{
    method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({resource_id:managedHostSetup.selected,address:managedHostSetup.address,port:managedHostSetup.port||22,storage_root:managedHostSetup.storageRoot})
  });
  const data=await response.json();
  if(!data.ok)managedHostSetup.error=data.error||"No s'ha pogut generar el pla";
  else managedHostSetup.plan=data.plan;
  rerender();
}

async function startManagedHostPreparation(rerender){
  if(!document.getElementById("managedHostConfirm")?.checked){
    managedHostSetup.error="Cal confirmar explícitament el pla.";
    rerender();
    return;
  }
  const password=document.getElementById("managedHostPreparePassword")?.value||"";
  managedHostSetup.error=null;
  try{
    const data=await managedHostJsonRequest("/api/managed-app-hosts/preparation-sessions",{
      resource_id:managedHostSetup.selected,
      plan_id:managedHostSetup.plan.plan_id,
      confirmation:managedHostSetup.plan.plan_id,
      temporary_access:{
        address:managedHostSetup.address,port:managedHostSetup.port||22,
        user:document.getElementById("managedHostPrepareUser")?.value||"",
        password,
        host_key_fingerprint:document.getElementById("managedHostPrepareFingerprint")?.value
          ||managedHostSetup.bootstrapFingerprint
          ||managedHostSetup.bootstrap?.host_key_fingerprint||"",
        bootstrap_id:managedHostSetup.bootstrap?.id||null
      }
    });
    managedHostSetup.session=data.session;
    rerender();
    pollManagedHostPreparation(data.session_id,rerender);
  }catch(error){
    managedHostSetup.error=error.message||"No s'ha pogut iniciar la preparació";
    rerender();
  }
}

async function waitManagedHostSession(sessionId,onProgress){
  for(;;){
    const response=await fetch(`/api/managed-app-hosts/preparation-sessions/${encodeURIComponent(sessionId)}`,{cache:"no-store"});
    const data=await response.json();
    if(!response.ok||!data.ok)throw new Error(data.error||"Sessió no disponible");
    onProgress?.(data.session);
    if(!["created","running"].includes(data.session.status))return data.session;
    await new Promise(resolve=>setTimeout(resolve,1000));
  }
}

async function startManagedHostBatchPreparation(rerender){
  if(!document.getElementById("managedHostBatchConfirm")?.checked){
    managedHostSetup.error="Cal confirmar explícitament el resum global.";
    rerender();return;
  }
  const plans=managedHostSetup.batchPlans||{};
  const ids=(managedHostSetup.selectedIds||[]).filter(id=>plans[id]?.plan?.executable);
  managedHostSetup.batchRun={running:true,total:ids.length,done:0,ok:0,failed:[],current:null};
  managedHostSetup.error=null;rerender();
  for(const id of ids){
    const item=plans[id];
    const candidate=(managedHostSetup.candidates||[]).find(x=>x.id===id)||{};
    managedHostSetup.batchRun.current=id;rerender();
    try{
      const data=await managedHostJsonRequest("/api/managed-app-hosts/preparation-sessions",{
        resource_id:id,plan_id:item.plan.plan_id,confirmation:item.plan.plan_id,
        temporary_access:{address:item.entry.address,port:item.entry.port,user:"",password:"",host_key_fingerprint:item.entry.host_key_fingerprint||"",bootstrap_id:item.entry.id||null}
      });
      const session=await waitManagedHostSession(data.session_id,()=>rerender());
      if(session.status!=="completed")throw new Error(session.error||window.PCCI18n.t("Preparació {status}",{status:session.status}));
      managedHostSetup.batchRun.ok+=1;
      if(!managedHostSetup.batchCompleted.includes(id))managedHostSetup.batchCompleted.push(id);
    }catch(error){managedHostSetup.batchRun.failed.push({id,name:candidate.name,error:error.message||"Preparació fallida"});}
    managedHostSetup.batchRun.done+=1;rerender();
  }
  managedHostSetup.batchRun.running=false;
  managedHostSetup.batchRun.current=null;
  onboardingJourneyCache=null;overviewCache=null;
  rerender();
}

function cancelManagedHostSessionPolling(){
  if(managedHostSetup.sessionPollTimer)clearTimeout(managedHostSetup.sessionPollTimer);
  managedHostSetup.sessionPollTimer=null;
  managedHostSetup.sessionPollToken+=1;
}

function pollManagedHostPreparation(sessionId,rerender){
  cancelManagedHostSessionPolling();
  const token=managedHostSetup.sessionPollToken;
  const tick=async()=>{
    if(token!==managedHostSetup.sessionPollToken||!managedHostWorkspaceOpen)return;
    try{
      const response=await fetch(`/api/managed-app-hosts/preparation-sessions/${encodeURIComponent(sessionId)}`,{cache:"no-store"});
      const data=await response.json().catch(()=>{throw new Error(window.PCCI18n.t("Resposta invàlida del servidor ({status})",{status:response.status}))});
      if(!response.ok||!data.ok)throw new Error(data.error||"Sessió no disponible");
      managedHostSetup.session=data.session;
      managedHostSetup.error=null;
      rerender();
      if(["created","running"].includes(data.session.status)){
        managedHostSetup.sessionPollTimer=setTimeout(tick,1000);
      }else if(data.session.status==="completed"){
        onboardingJourneyCache=null;
        overviewCache=null;
      }
    }catch(error){
      managedHostSetup.error=window.PCCI18n.t("No s'ha pogut actualitzar el progrés: {error}",{error:error.message||window.PCCI18n.t("error desconegut")});
      rerender();
    }
  };
  tick();
}

function managedHostTemporaryAccess(){
  return {
    address:managedHostSetup.address||"",
    port:Number(managedHostSetup.port||22),
    storage_root:managedHostSetup.storageRoot||"/srv/pcc/apps",
    bootstrap_id:managedHostSetup.bootstrap?.id||null,
    host_key_fingerprint:managedHostSetup.bootstrapFingerprint
      ||managedHostSetup.bootstrap?.host_key_fingerprint||""
  };
}

async function managedHostJsonRequest(url,body){
  const response=await fetch(url,{
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify(body)
  });
  const data=await response.json().catch(()=>{
    throw new Error(window.PCCI18n.t("Resposta invàlida del servidor ({status})",{status:response.status}));
  });
  if(!response.ok||!data.ok)throw new Error(data.error||window.PCCI18n.t("Operació fallida ({status})",{status:response.status}));
  return data;
}

async function writeManagedHostClipboard(value){
  const text=String(value||"");
  if(navigator.clipboard?.writeText){
    try{
      await navigator.clipboard.writeText(text);
      return;
    }catch(_error){
      // HTTP/insecure contexts and some browser policies require the legacy path.
    }
  }
  const previous=document.activeElement;
  const field=document.createElement("textarea");
  field.value=text;
  field.setAttribute("readonly","");
  field.setAttribute("aria-hidden","true");
  field.style.position="fixed";
  field.style.left="-9999px";
  field.style.top="0";
  field.style.opacity="0";
  document.body.appendChild(field);
  try{
    field.focus();
    field.select();
    field.setSelectionRange(0,field.value.length);
    if(typeof document.execCommand!=="function"||!document.execCommand("copy"))
      throw new Error("El navegador no permet copiar automàticament en aquest context HTTP.");
  }finally{
    field.remove();
    previous?.focus?.();
  }
}

async function copyManagedHostCommand(command,target,rerender){
  try{
    await writeManagedHostClipboard(command);
    managedHostSetup.copyFeedback={target,status:"copied"};
    if(target==="bootstrap")managedHostSetup.bootstrapCollapsed=true;
    managedHostSetup.error=null;
  }catch(error){
    managedHostSetup.copyFeedback={
      target,
      status:"error",
      message:pccDisplayMessage(error.message||"No s'ha pogut copiar. Selecciona l'ordre manualment.")
    };
  }
  rerender();
}

async function verifyManagedHostAssistedAction(rerender){
  const nextAction=managedHostSetup.preflight?.next_action||{};
  managedHostSetup.assistedVerification={status:"checking"};
  managedHostSetup.error=null;
  rerender();
  try{
    const data=await managedHostJsonRequest(
      "/api/managed-app-hosts/assisted-actions/verify",
      {
        resource_id:managedHostSetup.selected,
        check_id:nextAction.check_id,
        temporary_access:managedHostTemporaryAccess()
      }
    );
    managedHostSetup.preflight=data.preflight||managedHostSetup.preflight;
    managedHostSetup.plan=null;
    if(!data.verified){
      managedHostSetup.assistedVerification={
        status:"failed",
        message:window.PCCI18n.t("Proxmox encara no confirma el canvi a {name}.",{name:(managedHostSetup.candidates||[]).find(item=>item.id===managedHostSetup.selected)?.name||window.PCCI18n.t("el contenidor")}),
        detail:data.error||"Executa o revisa l'ordre i torna-ho a provar."
      };
    }else{
      managedHostSetup.assistedVerification=null;
      managedHostSetup.assistedCopied=false;
      managedHostSetup.copyFeedback=null;
      managedHostSetup.restartVerification=null;
      managedHostSetup.restartRequested=false;
    }
  }catch(error){
    managedHostSetup.assistedVerification={
      status:"failed",
      message:"No hem pogut verificar el canvi a Proxmox. Torna-ho a provar.",
      detail:error.message||"Error desconegut"
    };
  }
  rerender();
}

function cancelManagedHostRestartPolling({pause=false}={}){
  if(managedHostSetup.restartPollTimer)clearTimeout(managedHostSetup.restartPollTimer);
  managedHostSetup.restartPollTimer=null;
  managedHostSetup.restartPollToken+=1;
  if(pause&&managedHostSetup.restartVerification?.status==="checking")
    managedHostSetup.restartVerification={status:"paused"};
}

async function pollManagedHostRestart(rerender,{maxAttempts=30}={}){
  cancelManagedHostRestartPolling();
  const token=managedHostSetup.restartPollToken;
  const selected=(managedHostSetup.candidates||[]).find(item=>item.id===managedHostSetup.selected);
  let attempt=0;
  let lastError="";
  const tick=async()=>{
    if(token!==managedHostSetup.restartPollToken||!managedHostWorkspaceOpen)return;
    attempt+=1;
    try{
      const data=await managedHostJsonRequest(
        "/api/managed-app-hosts/assisted-actions/restart/verify",
        {
          resource_id:managedHostSetup.selected,
          temporary_access:managedHostTemporaryAccess()
        }
      );
      if(data.verified){
        managedHostSetup.preflight=data.preflight||managedHostSetup.preflight;
        managedHostSetup.plan=null;
        managedHostSetup.restartVerification=null;
        managedHostSetup.restartRequested=false;
        managedHostSetup.copyFeedback=null;
        managedHostSetup.restartPollTimer=null;
        rerender();
        return;
      }
      lastError=data.error||lastError;
      managedHostSetup.restartVerification={
        status:"checking",
        phase:data.phase||"proxmox",
        attempt,
        message:data.phase==="guest_readiness"
          ? `${selected?.name||"El contenidor"} ja està running; esperant SSH i readiness…`
          : window.PCCI18n.t("Reiniciant {name}…",{name:selected?.name||window.PCCI18n.t("el contenidor")})
      };
    }catch(error){
      lastError=error.message||"Error temporal de verificació";
      managedHostSetup.restartVerification={
        status:"checking",
        phase:"retrying",
        attempt,
        message:window.PCCI18n.t("Reiniciant {name}…",{name:selected?.name||window.PCCI18n.t("el contenidor")})
      };
    }
    rerender();
    if(attempt>=maxAttempts){
      managedHostSetup.restartVerification={
        status:"failed",
        message:window.PCCI18n.t("No hem pogut confirmar que {name} estigui disponible.",{name:selected?.name||window.PCCI18n.t("el contenidor")}),
        detail:lastError||"Comprova l'estat a Proxmox i torna-ho a provar."
      };
      managedHostSetup.restartPollTimer=null;
      rerender();
      return;
    }
    const delay=Math.min(2000+attempt*250,5000);
    managedHostSetup.restartPollTimer=setTimeout(tick,delay);
  };
  await tick();
}

async function restartManagedHostAssistedAction(rerender){
  const restart=managedHostSetup.preflight?.next_action?.restart||{};
  managedHostSetup.restartVerification={
    status:"checking",
    phase:"starting",
    message:window.PCCI18n.t("Reiniciant {name}…",{name:restart.name||(managedHostSetup.candidates||[]).find(item=>item.id===managedHostSetup.selected)?.name||window.PCCI18n.t("el contenidor")})
  };
  managedHostSetup.error=null;
  rerender();
  try{
    if(restart.mode==="automatic"&&!managedHostSetup.restartRequested){
      await managedHostJsonRequest(
        "/api/managed-app-hosts/assisted-actions/restart",
        {resource_id:managedHostSetup.selected}
      );
      managedHostSetup.restartRequested=true;
    }
    await pollManagedHostRestart(rerender);
  }catch(error){
    cancelManagedHostRestartPolling();
    managedHostSetup.restartVerification={
      status:"failed",
      message:"No hem pogut iniciar el reinici automàtic.",
      detail:error.message||"Error desconegut"
    };
  }
  rerender();
}

function resetManagedHostFlow({keepSelection=false}={}){
  cancelManagedHostRestartPolling();
  cancelManagedHostSessionPolling();
  if(!keepSelection)managedHostSetup.selected=null;
  managedHostSetup.preflight=null;
  managedHostSetup.plan=null;
  managedHostSetup.session=null;
  managedHostSetup.bootstrap=null;
  managedHostSetup.bootstrapVerification=null;
  managedHostSetup.bootstrapCopied=false;
  managedHostSetup.bootstrapFingerprint=null;
  managedHostSetup.assistedVerification=null;
  managedHostSetup.assistedCopied=false;
  managedHostSetup.copyFeedback=null;
  managedHostSetup.bootstrapCollapsed=false;
  managedHostSetup.restartVerification=null;
  managedHostSetup.restartRequested=false;
  managedHostSetup.accessMode=null;
  managedHostSetup.address=null;
  managedHostSetup.port=22;
  managedHostSetup.error=null;
}

function bindManagedHostInteractions(rerender){
  document.querySelectorAll("[data-managed-host-toggle]").forEach(button=>{
    button.onclick=()=>{
      const id=button.dataset.managedHostToggle;
      const selected=new Set(managedHostSetup.selectedIds||[]);
      const managed=(managedHostSetup.candidates||[]).find(x=>x.id===id)?.classification==="managed";
      if(selected.has(id))selected.delete(id);else {
        if(managed)selected.clear();
        else for(const old of selected)if((managedHostSetup.candidates||[]).find(x=>x.id===old)?.classification==="managed")selected.delete(old);
        selected.add(id);
      }
      managedHostSetup.selectedIds=[...selected];
      rerender();
    };
  });
  document.querySelector("[data-managed-host-batch-start]")?.addEventListener("click",async()=>{
    const ids=[...(managedHostSetup.selectedIds||[])];
    if(!ids.length)return;
    resetManagedHostFlow();
    managedHostSetup.selectedIds=ids;
    managedHostSetup.batchActive=ids.length>1;
    managedHostSetup.batchCompleted=[];
    if(ids.length>1){
      await generateManagedHostBatchBootstrap(rerender);
    }else{
      managedHostSetup.selected=ids[0];
      rerender();
    }
  });
  document.querySelector("[data-managed-host-batch-next]")?.addEventListener("click",()=>{
    if(managedHostSetup.selected&&!managedHostSetup.batchCompleted.includes(managedHostSetup.selected))
      managedHostSetup.batchCompleted.push(managedHostSetup.selected);
    const next=managedHostBatchRemaining(managedHostSetup)[0];
    if(!next)return;
    const batchResult=managedHostSetup.batchBootstrapResults?.[next];
    const batchBootstrap=managedHostSetup.batchBootstrap;
    const batchResults=managedHostSetup.batchBootstrapResults;
    resetManagedHostFlow({keepSelection:true});
    managedHostSetup.batchBootstrap=batchBootstrap;
    managedHostSetup.batchBootstrapResults=batchResults;
    managedHostSetup.selected=next;
    managedHostSetup.batchActive=true;
    if(batchResult){
      managedHostSetup.preflight=batchResult.preflight;
      managedHostSetup.bootstrap={...batchResult.entry};
      managedHostSetup.bootstrapFingerprint=batchResult.entry.host_key_fingerprint;
      managedHostSetup.address=batchResult.entry.address;
      managedHostSetup.port=batchResult.entry.port;
      managedHostSetup.bootstrapVerification={status:"completed"};
      managedHostSetup.bootstrapCollapsed=true;
    }
    rerender();
  });
  document.querySelector("[data-managed-host-change]")?.addEventListener("click",()=>{
    if(!managedHostCanChangeSelection())return;
    resetManagedHostFlow();
    rerender();
  });
  document.querySelector("[data-managed-host-batch-prepare]")?.addEventListener("click",()=>startManagedHostBatchPreparation(rerender));
  document.querySelector("[data-managed-host-preflight]")?.addEventListener("click",()=>runManagedHostPreflight(rerender));
  document.querySelector("[data-managed-host-inspect]")?.addEventListener("click",()=>runManagedHostPreflight(rerender,{withCredentials:true}));
  document.querySelector("[data-managed-host-bootstrap]")?.addEventListener("click",()=>generateManagedHostBootstrap(rerender));
  document.querySelector("[data-managed-host-existing-access]")?.addEventListener("click",()=>{
    managedHostSetup.accessMode="existing";
    rerender();
  });
  document.querySelector("[data-managed-host-access-back]")?.addEventListener("click",()=>{
    managedHostSetup.accessMode=null;
    rerender();
  });
  document.querySelector("[data-managed-host-bootstrap-inspect]")?.addEventListener("click",()=>runManagedHostPreflight(rerender,{withCredentials:"bootstrap"}));
  const invalidateBootstrapIdentity=()=>{
    if(!managedHostSetup.bootstrap)return;
    const address=document.getElementById("managedHostBootstrapAddress")?.value?.trim()||"";
    const port=Number(document.getElementById("managedHostBootstrapPort")?.value||22);
    if(address===(managedHostSetup.bootstrap.address||"")&&port===Number(managedHostSetup.bootstrap.port||22))return;
    managedHostSetup.address=address;
    managedHostSetup.port=port;
    managedHostSetup.bootstrap=null;
    managedHostSetup.bootstrapFingerprint=null;
    managedHostSetup.bootstrapVerification=null;
    managedHostSetup.error="L'adreça SSH ha canviat. Genera instruccions noves per fixar i confirmar la nova fingerprint.";
    rerender();
  };
  document.getElementById("managedHostBootstrapAddress")?.addEventListener("change",invalidateBootstrapIdentity);
  document.getElementById("managedHostBootstrapPort")?.addEventListener("change",invalidateBootstrapIdentity);
  document.querySelector("[data-managed-host-copy-batch-bootstrap]")?.addEventListener("click",async()=>{
    await copyManagedHostCommand(managedHostSetup.batchBootstrap?.command,"batch-bootstrap",rerender);
    managedHostSetup.bootstrapCollapsed=true;
    rerender();
    requestAnimationFrame(()=>document.querySelector("[data-managed-host-batch-verify]")?.scrollIntoView({behavior:"smooth",block:"center"}));
  });
  document.querySelector("[data-managed-host-batch-verify]")?.addEventListener("click",()=>verifyManagedHostBatchBootstrap(rerender));
  document.querySelector("[data-managed-host-copy-bootstrap]")?.addEventListener("click",async()=>{
    await copyManagedHostCommand(managedHostSetup.bootstrap?.command,"bootstrap",rerender);
    requestAnimationFrame(()=>document.querySelector("[data-managed-host-bootstrap-inspect]")?.scrollIntoView({behavior:"smooth",block:"center"}));
  });
  document.querySelector("[data-managed-host-show-bootstrap]")?.addEventListener("click",()=>{
    managedHostSetup.bootstrapCollapsed=false;
    rerender();
  });
  document.querySelector("[data-managed-host-copy-assisted]")?.addEventListener("click",async()=>{
    await copyManagedHostCommand(
      managedHostSetup.preflight?.next_action?.assisted_action?.command,
      "assisted",
      rerender
    );
  });
  document.querySelector("[data-managed-host-assisted-verify]")?.addEventListener("click",()=>verifyManagedHostAssistedAction(rerender));
  document.querySelector("[data-managed-host-copy-restart]")?.addEventListener("click",async()=>{
    await copyManagedHostCommand(
      managedHostSetup.preflight?.next_action?.restart?.command,
      "restart",
      rerender
    );
  });
  document.querySelector("[data-managed-host-restart]")?.addEventListener("click",()=>restartManagedHostAssistedAction(rerender));
  document.querySelector("[data-managed-host-plan]")?.addEventListener("click",()=>loadManagedHostPlan(rerender));
  document.querySelector("[data-managed-host-prepare]")?.addEventListener("click",()=>startManagedHostPreparation(rerender));
}

function bindSystemSetupInteractions(rerender){
  document.querySelectorAll("[data-open-managed-host-workspace]").forEach(button=>{
    button.onclick=openManagedHostWorkspace;
  });
  document.querySelectorAll("[data-setup-mode]").forEach(button=>{
    button.onclick=()=>{
      const url=document.getElementById("setupAutomaticUrl")||document.getElementById("setupProxmoxUrl");
      if(url)proxmoxSetupPanelHtml.urlDraft=url.value;
      onboardingMode=button.dataset.setupMode;
      rerender();
    };
  });
  document.getElementById("setupTokenId")?.addEventListener("input",()=>{
    normalizeManualTokenIdentity();
    invalidateOnboardingValidation();
  });
  document.querySelectorAll(
    "#setupProxmoxUrl,#setupProxmoxUser,#setupTokenSecret,#setupVerifyTls"
  ).forEach(input=>{
    input.addEventListener("input",invalidateOnboardingValidation);
    input.addEventListener("change",invalidateOnboardingValidation);
  });
  const validate=document.getElementById("setupValidate");
  const save=document.getElementById("setupSave");
  if(validate)validate.onclick=validateOnboardingProxmox;
  if(save)save.onclick=saveOnboardingProxmox;
  const automatic=document.getElementById("setupAutomaticSubmit");
  if(automatic)automatic.onclick=bootstrapOnboardingProxmox;
  document.querySelectorAll("[data-focus-system-setup]").forEach(button=>{
    button.onclick=()=>{
      const featureId=button.dataset.focusSystemSetup;
      if(featureId==="apps")openManagedHostWorkspace();
      else{
        systemSetupFocus=featureId;
        rerender();
      }
    };
  });
  document.querySelectorAll("[data-skip-guidance]").forEach(button=>{
    button.onclick=async ()=>{
      await fetch(`/api/features/${encodeURIComponent(button.dataset.skipGuidance)}/guidance`,{
        method:"PUT",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({skipped:true})
      });
      await loadSystemSetupJourney();
      rerender();
    };
  });
  document.querySelectorAll("[data-resume-guidance]").forEach(button=>{
    button.onclick=async ()=>{
      const featureId=button.dataset.resumeGuidance;
      await fetch(`/api/features/${encodeURIComponent(featureId)}/guidance`,{
        method:"PUT",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({skipped:false})
      });
      await loadSystemSetupJourney();
      systemSetupFocus=featureId;
      overviewSettingsTab="system";
      rerender();
    };
  });
}

function renderSetupRecovery(status){
  onboardingActive=true;
  document.body.classList.add("setup-active");
  setHead(
    "Recuperació necessària",
    "La configuració persistent no es pot carregar amb seguretat.",
    ["SiteConfig "+status.site_config.status]
  );
  setGlobalConnectionStatus("Recovery");
  document.getElementById("content").innerHTML=`
    <section class="setup-shell recovery">
      <div class="setup-panel">
        <div class="setup-kicker" data-i18n="Site Configuration">Site Configuration</div>
        <h2>${esc(window.PCCI18n.t("No s'ha iniciat l'onboarding"))}</h2>
        <p>
          ${esc(setupReasonText(status.reason))}
          Control Center no substituirà aquesta configuració per una de buida.
        </p>
        <dl class="setup-state-list">
          <div><dt data-i18n="Estat">Estat</dt><dd>${esc(status.site_config.status)}</dd></div>
          <div><dt data-i18n="Fitxer">Fitxer</dt><dd>${esc(status.site_config.path||"—")}</dd></div>
          <div><dt data-i18n="Error">Error</dt><dd>${esc(pccDisplayMessage(status.site_config.error||"—"))}</dd></div>
        </dl>
      </div>
    </section>`;
}

function renderOnboarding(status){
  onboardingActive=true;
  document.body.classList.add("setup-active");
  setHead(
    "Benvingut a Proxmox Control Center",
    "Connecta Proxmox amb un API token dedicat.",
    ["Setup inicial"]
  );
  setGlobalConnectionStatus("Setup pendent");
  document.getElementById("content").innerHTML=`
    <section class="setup-shell">
      <div class="setup-panel">
        <div class="setup-kicker" data-i18n="Proxmox provider">Proxmox provider</div>
        <h2>${esc(window.PCCI18n.t("Connecta el teu servidor o cluster Proxmox"))}</h2>
        <p>
          Control Center necessita un API token dedicat per llegir inventari
          i operar només allò que autoritzis més endavant.
        </p>
        <p class="setup-reason">${esc(setupReasonText(status.reason))}</p>

        <div class="setup-form">
          <label>
            Proxmox URL
            <input id="setupProxmoxUrl"
                   type="url"
                   autocomplete="url"
                   placeholder="https://proxmox.example:8006">
          </label>

          <label>
            User / realm
            <input id="setupProxmoxUser"
                   autocomplete="username"
                   placeholder="controlcenter@pve">
          </label>

          <label>
            Token ID
            <input id="setupTokenId"
                   autocomplete="off"
                   placeholder="control-center">
          </label>

          <label>
            Token secret
            <input id="setupTokenSecret"
                   type="password"
                   autocomplete="new-password"
                   placeholder="••••••••••••">
          </label>

          <label class="setup-check">
            <input id="setupVerifyTls" type="checkbox" checked>
            <span>
              Verificar certificat TLS
              <small>
                Recomanat. Desactiva-ho només per Proxmox amb certificat
                self-signed que encara no confies explícitament.
              </small>
            </span>
          </label>
        </div>

        <div id="setupFeedback" class="setup-feedback">
          Comprova la connexió abans de connectar.
        </div>

        <div class="setup-actions">
          <button id="setupValidate" class="action-btn">
            Comprovar connexió
          </button>
          <button id="setupSave" class="action-btn primary" disabled>
            Connectar i continuar
          </button>
        </div>
      </div>
    </section>`;

  document.querySelectorAll(
    "#setupProxmoxUrl,#setupProxmoxUser,#setupTokenId,#setupTokenSecret,#setupVerifyTls"
  ).forEach(input=>{
    input.addEventListener("input",invalidateOnboardingValidation);
    input.addEventListener("change",invalidateOnboardingValidation);
  });
  document.getElementById("setupValidate").onclick=validateOnboardingProxmox;
  document.getElementById("setupSave").onclick=saveOnboardingProxmox;
}


function storageBytes(value){
  const n=Number(value||0);
  if(!n) return "0 B";
  const units=["B","KiB","MiB","GiB","TiB","PiB"];
  const i=Math.min(Math.floor(Math.log(n)/Math.log(1024)),units.length-1);
  return `${(n/Math.pow(1024,i)).toFixed(i>=3?2:1)} ${units[i]}`;
}

function storageEsc(value){
  return String(value ?? "")
    .replaceAll("&","&amp;")
    .replaceAll("<","&lt;")
    .replaceAll(">","&gt;")
    .replaceAll('"',"&quot;");
}

// Backend topology strings combine technical identifiers with human status labels.
// Translate only the known presentation tokens, never storage names or raw state.
function storageTopologyText(value,role=false){
  const t=window.PCCI18n.t;
  const text=String(value??"");
  const known=new Set(["assignat","No importat","Disc assignat","Sistema Proxmox","Ús no identificat","Sistema de fitxers","Estat desconegut","Aturada","En execució"]);
  return text.split(" · ").map((part,index,parts)=>{
    if(!known.has(part))return part;
    if(role&&index===0&&parts.length>1)return part;
    return t(part);
  }).join(" · ");
}

let storageView="hardware";
const storageRaidExpanded=new Set();

async function loadDisks(){
  setHead("Discos",window.PCCI18n.t("Hardware físic i emmagatzematge"));

  const r=await pageRead("/api/storage");
  if(!r.ok) throw new Error(`Storage API: ${r.status}`);
  const data=await r.json();
  if(currentPage!=="disks")return;
  const storageFeature=data.status
    ? {status:data.status,available:data.status==="available"}
    : null;

  const nvmes=[...(data.disks||[])]
    .sort((a,b)=>String(a.node||"").localeCompare(String(b.node||""))||String(a.devpath||"").localeCompare(
      String(b.devpath||""),undefined,{numeric:true}
    ));

  const tnPools=data.truenas_pools||[];
  const pools=data.pools||[];
  const storages=data.storages||[];

  if(
    !nvmes.length &&
    !tnPools.length &&
    !pools.length &&
    !storages.length &&
    storageFeature &&
    !storageFeature.available
  ){
    document.getElementById("content").innerHTML=featureState(
      window.PCCI18n.t("Discos no disponible"),
      statusMessage(storageFeature,"Storage"),
      window.PCCI18n.t("La vista pot utilitzar Proxmox i TrueNAS, però cap d'aquests providers aporta dades d'emmagatzematge ara mateix."),
      "disks"
    );
    bindSystemSetupLinks();
    return;
  }

  const good=v=>["PASSED","ONLINE","OK"].includes(String(v||"").toUpperCase());


  function diskUsage(d){
    return {pct:d.usage_pct??null,used:d.usage_bytes??null,total:d.usage_total??Number(d.size||0),label:d.role||d.used||window.PCCI18n.t("Ús físic no disponible")};
  }

  function gauge(pct,mainText,subText){
    const valid=pct!=null && Number.isFinite(Number(pct));
    const value=valid ? Math.max(0,Math.min(100,Number(pct))) : 0;
    const angle=value*2.7;

    return `<div style="
      display:flex;align-items:center;gap:18px;
      margin:16px 0 14px">

      <div style="
        width:112px;height:76px;position:relative;
        flex:0 0 112px;overflow:hidden">

        <div style="
          position:absolute;left:8px;top:0;
          width:96px;height:96px;border-radius:50%;
          background:conic-gradient(
            from 225deg,
            ${valid?"rgb(35,190,215)":"rgba(130,150,180,.20)"} 0deg,
            ${valid?"rgb(35,190,215)":"rgba(130,150,180,.20)"} ${angle}deg,
            rgba(130,150,180,.15) ${angle}deg,
            rgba(130,150,180,.15) 270deg,
            transparent 270deg
          )"></div>

        <div style="
          position:absolute;left:21px;top:13px;
          width:70px;height:70px;border-radius:50%;
          background:#0b1524"></div>

        <div style="
          position:absolute;left:0;right:0;top:31px;
          text-align:center;font-size:20px;font-weight:800">
          ${valid ? value.toFixed(1)+"%" : "—"}
        </div>
      </div>

      <div style="min-width:0">
        <div style="
          font-size:12px;opacity:.78;
          text-transform:uppercase;letter-spacing:.04em">
          ${storageEsc(subText)}
        </div>
        <div style="
          font-size:16px;font-weight:700;margin-top:5px;
          white-space:nowrap">
          ${mainText}
        </div>
      </div>
    </div>`;
  }

  const nvmeIcon=`<svg viewBox="0 0 72 48" width="40" height="27" fill="none"
    stroke="currentColor" stroke-width="2">
    <rect x="4" y="8" width="62" height="30" rx="4"/>
    <rect x="14" y="15" width="18" height="16" rx="2"/>
    <rect x="38" y="15" width="18" height="16" rx="2"/>
    <circle cx="61" cy="23" r="2"/><path d="M66 18h4M66 28h4"/>
  </svg>`;

  const hddIcon=`<svg viewBox="0 0 64 64" width="31" height="31" fill="none"
    stroke="currentColor" stroke-width="2">
    <rect x="11" y="6" width="42" height="52" rx="6"/>
    <circle cx="32" cy="29" r="14"/><circle cx="32" cy="29" r="4"/>
    <circle cx="45" cy="49" r="2" fill="currentColor"/><path d="M18 49h18"/>
  </svg>`;

  function diskCard(d,type){
    const nvme=type==="nvme";
    const healthy=good(d.health) &&
      Number(d.read_errors||0)===0 &&
      Number(d.write_errors||0)===0 &&
      Number(d.checksum_errors||0)===0;

    const inactive=(d.storage_associations||[]).some(st=>String(st.type).startsWith("ZFS · No importat"));
    const healthAccent=!d.health?"rgb(130,150,180)":healthy?"rgb(35,210,130)":"rgb(255,80,90)";
    const accent=inactive&&(!d.health||healthy)?"rgb(245,158,11)":healthAccent;
    const name=d.name||String(d.devpath||"").replace("/dev/","");
    const usage=nvme||d.poolName?diskUsage(d):null;

    return `<div class="card" style="
      position:relative;overflow:hidden;padding:13px 14px 11px 17px;
      border:1px solid ${inactive?"rgba(245,158,11,.55)":"rgba(130,150,180,.18)"};min-width:0;height:100%;box-sizing:border-box">

      <div style="
        position:absolute;left:0;top:0;bottom:0;width:4px;
        background:${accent}"></div>

      <div style="display:flex;align-items:center;gap:10px">
        <div style="opacity:.62;flex:0 0 40px">
          ${nvme?nvmeIcon:hddIcon}
        </div>
        <div style="min-width:0">
          <div style="font-size:17px;font-weight:750">${storageEsc(name)}${d.node?" · "+storageEsc(d.node):""}${d.poolName?" · "+storageEsc(d.poolName):""}</div>
          <div style="
            font-size:10px;opacity:.585;white-space:nowrap;
            overflow:hidden;text-overflow:ellipsis">
            ${storageEsc(d.model||"-")}
          </div>
        </div>
      </div>

      ${inactive?`<div style="margin-top:10px;color:rgb(245,158,11);font-size:11px;font-weight:750">${storageEsc(window.PCCI18n.t("● POOL NO IMPORTAT"))}</div>`:""}
      ${usage?gauge(
        usage.pct,
        usage.used!=null
          ? storageBytes(usage.used)+" / "+storageBytes(usage.total)
          : (d.guest_status==="stopped"?window.PCCI18n.t("Ocupació no disponible · VM aturada"):window.PCCI18n.t("Capacitat")+" "+storageBytes(usage.total)),
        storageTopologyText(usage.label,true)
      ):""}

      <div style="
        display:grid;grid-template-columns:1fr 1fr;
        gap:12px 18px;margin-top:${usage?"4px":"15px"}">

        <div>
          <div style="font-size:12px;opacity:.78">${storageEsc(window.PCCI18n.t("CAPACITAT"))}</div>
          <strong style="font-size:16px;font-weight:650">${storageBytes(d.size)}</strong>
        </div>

        <div>
          <div style="font-size:12px;opacity:.78">${storageEsc(window.PCCI18n.t("TEMPERATURA"))}</div>
          <strong style="font-size:16px;font-weight:650">${d.temperature!=null?storageEsc(d.temperature)+" °C":"—"}</strong>
        </div>

        ${d.source==="Proxmox"||nvme?`
          <div>
            <div style="font-size:12px;opacity:.78">${storageEsc(window.PCCI18n.t("VIDA SSD / NVMe"))}</div>
            <strong style="font-size:16px;font-weight:650">${d.wearout!=null?storageEsc(d.wearout)+"%":"—"}</strong>
          </div>
          <div>
            <div style="font-size:12px;opacity:.78">SMART</div>
            <strong style="color:${healthAccent}">${storageEsc(d.health||"-")}</strong>
          </div>
        `:`
          <div>
            <div style="font-size:12px;opacity:.78">ZFS</div>
            <strong style="color:${accent}">${storageEsc(d.health||"-")}</strong>
          </div>
          <div>
            <div style="font-size:12px;opacity:.78">${storageEsc(window.PCCI18n.t("ERRORS R / W / C"))}</div>
            <strong>${d.read_errors||0} / ${d.write_errors||0} / ${d.checksum_errors||0}</strong>
          </div>
        `}
      </div>

      <div style="
        margin-top:10px;padding-top:7px;
        border-top:1px solid rgba(130,150,180,.09);
        font-size:9px;opacity:.52;white-space:nowrap;
        overflow:hidden;text-overflow:ellipsis">
        ${(d.storage_associations||[]).map(st=>`<div style="white-space:normal;margin-bottom:4px">${storageEsc(st.name)} · ${storageEsc(storageTopologyText(st.type))}${st.total?` · ${storageBytes(st.used)} / ${storageBytes(st.total)}`:""}</div>`).join("")}S/N ${storageEsc(d.serial||"-")}
      </div>
    </div>`;
  }

  function poolCard(p,source,subtitle){
    const healthy=good(p.health);
    const accent=healthy?"rgb(35,210,130)":"rgb(255,80,90)";
    const pct=Math.max(0,Math.min(100,Number(p.usage||0)));

    return `<div class="card" style="
      padding:16px 17px;border:1px solid rgba(130,150,180,.18)">

      <div style="display:flex;justify-content:space-between;gap:15px">
        <div>
          <div style="font-size:17px;font-weight:700">${storageEsc(p.name)}</div>
          <div style="font-size:10px;opacity:.62;margin-top:2px">
            ${storageEsc(source)}${subtitle?" · "+storageEsc(subtitle):""}
          </div>
        </div>

        <div style="
          display:flex;align-items:center;gap:6px;color:${accent};
          font-size:10px;font-weight:700">
          <span style="
            width:7px;height:7px;border-radius:50%;
            background:currentColor;box-shadow:0 0 7px currentColor"></span>
          ${storageEsc(p.health||"-")}
        </div>
      </div>

      <div style="margin-top:17px">
        <div style="
          display:flex;justify-content:space-between;
          align-items:end;margin-bottom:6px">
          <div>
            <span style="font-size:18px;font-weight:700">${storageBytes(p.alloc)}</span>
            <span style="font-size:10px;opacity:.42"> / ${storageBytes(p.size)}</span>
          </div>
          <strong style="font-size:12px">${pct}%</strong>
        </div>

        <div style="
          height:7px;background:rgba(130,150,180,.12);
          border-radius:5px;overflow:hidden">
          <div style="
            width:${pct}%;height:100%;background:${accent};
            border-radius:5px"></div>
        </div>
      </div>

      <div style="
        display:flex;gap:24px;margin-top:12px;
        font-size:10px;opacity:.68">
        <span>${storageEsc(window.PCCI18n.t("Lliure"))} <strong>${storageBytes(p.free)}</strong></span>
        ${p.frag!=null?`<span>${storageEsc(window.PCCI18n.t("Fragmentació"))} <strong>${p.frag}%</strong></span>`:""}
        ${p.dedup!=null?`<span>Dedup <strong>${Number(p.dedup).toFixed(2)}x</strong></span>`:""}
      </div>
    </div>`;
  }

  function raidSummaryCard(p){
    const expanded=storageRaidExpanded.has(p.name);
    const members=[...(p.members||[])].sort((a,b)=>
      String(a.name||"").localeCompare(String(b.name||""),undefined,{numeric:true})
    );
    const healthy=good(p.health) && members.every(d=>
      good(d.health) &&
      Number(d.read_errors||0)===0 &&
      Number(d.write_errors||0)===0 &&
      Number(d.checksum_errors||0)===0
    );
    const accent=healthy?"rgb(35,210,130)":"rgb(255,80,90)";

    const temperatures=members
      .filter(d=>d.temperature!=null)
      .map(d=>Number(d.temperature))
      .filter(t=>Number.isFinite(t));

    const avgTemperature=temperatures.length
      ? temperatures.reduce((a,b)=>a+b,0)/temperatures.length
      : null;

    function memberColor(d){
      const zfsOk=good(d.health) &&
        Number(d.read_errors||0)===0 &&
        Number(d.write_errors||0)===0 &&
        Number(d.checksum_errors||0)===0;

      if(!zfsOk) return "rgb(255,80,90)";

      const t=d.temperature==null?NaN:Number(d.temperature);
      if(!Number.isFinite(t)) return "rgb(130,150,180)";
      if(t>=55) return "rgb(255,80,90)";
      if(t>=45) return "rgb(245,180,55)";
      return "rgb(35,210,130)";
    }

    const memberStatus=members.map(d=>{
      const color=memberColor(d);
      const temp=d.temperature==null?NaN:Number(d.temperature);
      const tempText=Number.isFinite(temp)?`${temp} °C`:window.PCCI18n.t("sense temperatura");

      return `<span
        title="${storageEsc(d.name||"-")} · ${storageEsc(tempText)} · ${storageEsc(d.health||"-")} · errors ${d.read_errors||0}/${d.write_errors||0}/${d.checksum_errors||0}"
        style="
          display:inline-flex;align-items:center;gap:4px;
          font-size:11px;font-weight:650;white-space:nowrap">
        <span style="
          width:7px;height:7px;border-radius:50%;
          background:${color};
          box-shadow:0 0 6px ${color}"></span>
        ${storageEsc(d.name||"-")}
      </span>`;
    }).join("");

    return `<div id="raid-summary-${storageEsc(p.name)}"
      class="card" style="
      position:relative;overflow:hidden;padding:13px 14px 11px 17px;
      border:1px solid ${expanded
        ?"rgba(80,180,220,.60)"
        :"rgba(130,150,180,.18)"};
      min-width:0;cursor:pointer;height:100%;box-sizing:border-box">

      <div style="
        position:absolute;left:0;top:0;bottom:0;width:4px;
        background:${accent}"></div>

      <div style="display:flex;align-items:center;gap:10px">
        <div style="
          width:40px;height:31px;display:flex;align-items:center;
          justify-content:center;opacity:.68;flex:0 0 40px">
          <svg viewBox="0 0 64 54" width="38" height="32"
            fill="none" stroke="currentColor" stroke-width="2">
            <rect x="7" y="5" width="50" height="13" rx="3"/>
            <rect x="7" y="21" width="50" height="13" rx="3"/>
            <rect x="7" y="37" width="50" height="13" rx="3"/>
            <circle cx="49" cy="11.5" r="2" fill="currentColor"/>
            <circle cx="49" cy="27.5" r="2" fill="currentColor"/>
            <circle cx="49" cy="43.5" r="2" fill="currentColor"/>
          </svg>
        </div>

        <div style="min-width:0;flex:1">
          <div style="font-size:17px;font-weight:750">
            ${storageEsc(p.name)}
          </div>
          <div style="
            font-size:10px;opacity:.65;white-space:nowrap;
            overflow:hidden;text-overflow:ellipsis">
            POOL ZFS · ${storageEsc(p.raid||"ZFS")} · ${members.length} ${storageEsc(window.PCCI18n.t("discos"))}
          </div>
        </div>

        <div style="
          font-size:18px;opacity:.55;line-height:1;
          transform:rotate(${expanded?"180":"0"}deg);
          transition:transform .15s">⌄</div>
      </div>

      ${gauge(
        Number(p.usage||0),
        storageBytes(p.alloc)+" / "+storageBytes(p.size),
        window.PCCI18n.t("Ús global · RAW")
      )}

      <div style="
        display:grid;grid-template-columns:1fr 1fr;
        gap:12px 18px;margin-top:4px">

        <div>
          <div style="font-size:12px;opacity:.78">${storageEsc(window.PCCI18n.t("CAPACITAT RAW"))}</div>
          <strong style="font-size:16px;font-weight:650">
            ${storageBytes(p.size)}
          </strong>
        </div>

        <div style="display:flex;gap:34px;align-items:flex-start">
          <div>
            <div style="font-size:12px;opacity:.78">${storageEsc(window.PCCI18n.t("TEMP. MITJANA"))}</div>
            <strong style="font-size:15px;font-weight:650">
              ${avgTemperature!=null?avgTemperature.toFixed(1)+" °C":"—"}
            </strong>
          </div>

          <div>
            <div style="font-size:12px;opacity:.78">${storageEsc(window.PCCI18n.t("ESTAT RAID"))}</div>
            <strong style="font-size:15px;color:${accent}">
              ${storageEsc(p.health||"-")}
            </strong>
          </div>
        </div>
      </div>

      <div style="
        margin-top:12px;padding-top:9px;
        border-top:1px solid rgba(130,150,180,.10)">

        <div style="
          font-size:10px;opacity:.62;margin-bottom:6px;
          text-transform:uppercase">
          ${members.length} ${storageEsc(window.PCCI18n.t("membres detectats"))}
        </div>

        <div style="
          display:flex;flex-wrap:wrap;gap:6px 11px">
          ${memberStatus}
        </div>
      </div>
    </div>`;
  }

  function raidDetails(p){
    const members=[...(p.members||[])].sort((a,b)=>
      String(a.name||"").localeCompare(String(b.name||""),undefined,{numeric:true})
    );

    return `<section class="raid-details" style="
      display:${storageRaidExpanded.has(p.name)?"":"none"};
      margin-top:14px">

      <div class="card" style="
        padding:14px 15px 15px;
        border:1px solid rgba(130,150,180,.18)">

        <div style="
          display:flex;justify-content:space-between;
          align-items:center;gap:15px;margin-bottom:12px">

          <div>
            <div style="font-size:16px;font-weight:700">
              ${storageEsc(window.PCCI18n.t("Discos de"))} ${storageEsc(p.name)}
            </div>
            <div style="font-size:11px;opacity:.62;margin-top:2px">
              ${storageEsc(p.raid||"ZFS")} · ${members.length} HDD
            </div>
          </div>

          <div style="font-size:11px;opacity:.60">
            ${storageEsc(window.PCCI18n.t("Detall físic dels membres"))}
          </div>
        </div>

        <div style="
          display:grid;
          grid-template-columns:repeat(auto-fit,minmax(210px,1fr));
          gap:10px">
          ${members.map(d=>diskCard(d,"hdd")).join("")}
        </div>
      </div>
    </section>`;
  }

  const groupedPools=tnPools.filter(p=>(p.members||[]).length!==1);
  const singlePools=tnPools.filter(p=>(p.members||[]).length===1);
  const dimStyle=storageRaidExpanded.size?"filter:blur(1.5px);opacity:.35;":"filter:none;opacity:1;";
  const raidHardware=groupedPools.map(p=>`<div style="min-width:0;${storageRaidExpanded.size&&!storageRaidExpanded.has(p.name)?dimStyle:""}">${raidSummaryCard(p)}</div>`).join("")+singlePools.map(p=>`<div data-disk-individual style="min-width:0;cursor:pointer;${dimStyle}">${diskCard({...p.members[0],poolName:p.name,usage_pct:p.usage,usage_bytes:p.alloc,usage_total:p.size,role:window.PCCI18n.t("Ús ZFS · RAW")},"hdd")}</div>`).join("");
  const raidHardwareDetails=groupedPools.map(raidDetails).join("");

  const tnLogical=tnPools.map(p=>
    poolCard(p,"TrueNAS",`${p.raid} · ${p.members.length} HDD · RAW`)
  ).join("");

  const pveLogical=pools.map(p=>poolCard(p,"Proxmox",p.node?"ZFS · "+p.node:"ZFS")).join("");

  const storageRows=storages
    .sort((a,b)=>String(a.node||"").localeCompare(String(b.node||""))||String(a.name).localeCompare(String(b.name)))
    .map(st=>{
      const pct=Math.max(0,Math.min(100,Number(st.usage||0)));
      return `<div style="
        display:grid;grid-template-columns:180px 100px 1fr 150px 55px;
        gap:15px;align-items:center;padding:11px 13px;
        border-bottom:1px solid rgba(130,150,180,.09)">

        <div>
          <strong>${storageEsc(st.name)}${st.node?" · "+storageEsc(st.node):""}</strong>
          <div style="font-size:10px;opacity:.60">${storageEsc(storageTopologyText(st.type||"-"))}</div>
        </div>

        <div style="font-size:10px;opacity:.68">
          ${st.active
            ?`<span style="color:rgb(35,210,130)">${storageEsc(window.PCCI18n.t("● ACTIU"))}</span>`
            :`<span style="color:rgb(255,80,90)">${storageEsc(window.PCCI18n.t("● INACTIU"))}</span>`}
        </div>

        <div style="
          height:6px;background:rgba(130,150,180,.12);
          border-radius:5px;overflow:hidden">
          <div style="
            height:100%;width:${pct}%;
            background:rgba(150,180,220,.75);border-radius:5px"></div>
        </div>

        <div style="font-size:11px;text-align:right">
          ${storageBytes(st.used)} / ${storageBytes(st.total)}
        </div>

        <strong style="font-size:12px;text-align:right">${pct}%</strong>
      </div>`;
    }).join("");

  const content=document.getElementById("content");
  const previousScroll=content.querySelector("#disk-scroll")?.scrollTop||0;
  content.innerHTML=`
    <div id="disk-scroll" style="overflow-y:auto;overflow-x:hidden;min-height:0;max-height:calc(100dvh - 220px);padding-bottom:0;box-sizing:border-box;scrollbar-width:thin">
    <div style="
      display:inline-flex;padding:3px;
      border:1px solid rgba(130,150,180,.16);
      background:rgba(130,150,180,.05);
      border-radius:8px;margin-bottom:19px">

      <button id="disk-view-hardware" style="
        border:0;border-radius:6px;padding:6px 12px;
        cursor:pointer;background:${storageView==="hardware"?"rgba(130,170,220,.16)":"transparent"};
        color:inherit;opacity:${storageView==="hardware"?"1":".72"}">${storageEsc(window.PCCI18n.t("Hardware físic"))}</button>

      <button id="disk-view-pools" style="
        border:0;border-radius:6px;padding:6px 12px;
        cursor:pointer;background:${storageView==="pools"?"rgba(130,170,220,.16)":"transparent"};
        color:inherit;opacity:${storageView==="pools"?"1":".72"}">${storageEsc(window.PCCI18n.t("Pools i storage"))}</button>
    </div>

    ${[data.disk_error,data.pool_error,data.storage_error,data.truenas_error,data.topology_error].filter(Boolean).map(e=>`<div class="card" style="margin-bottom:8px">${storageEsc(pccDisplayMessage(e))}</div>`).join("")}
    <div id="disk-hardware" style="display:${storageView==="hardware"?"":"none"}">
      <section>
        <div style="
          font-size:10px;opacity:.58;text-transform:uppercase;
          letter-spacing:.1em;margin-bottom:7px">${storageEsc(window.PCCI18n.t("HARDWARE FÍSIC"))}</div>

        <div style="
          display:grid;
          grid-template-columns:repeat(auto-fit,minmax(230px,1fr));
          gap:10px;align-items:stretch">
          ${nvmes.map(d=>`
            <div data-disk-individual style="cursor:pointer;
              min-width:0;
              transition:filter .22s ease,opacity .22s ease,transform .22s ease;
              ${dimStyle}
            ">
              ${diskCard(d,String(d.type||"").toLowerCase())}
            </div>
          `).join("")}
          ${raidHardware}
        </div>

        ${raidHardwareDetails}
      </section>
    </div>

    <div id="disk-pools" style="display:${storageView==="pools"?"":"none"}">
      <div style="
        font-size:10px;opacity:.58;text-transform:uppercase;
        letter-spacing:.1em;margin-bottom:7px">POOLS ZFS</div>

      <div style="
        display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));
        gap:10px">
        ${pveLogical}
        ${tnLogical}
      </div>

      <div style="
        font-size:10px;opacity:.58;text-transform:uppercase;
        letter-spacing:.1em;margin:24px 0 7px">${storageEsc(window.PCCI18n.t("STORAGE PROXMOX"))}</div>

      <div class="card" style="
        padding:0 10px;border:1px solid rgba(130,150,180,.18)">
        ${storageRows}
      </div>
    </div></div>`;
  const scroll=content.querySelector("#disk-scroll");
  scroll.style.maxHeight=Math.max(100,window.innerHeight-scroll.getBoundingClientRect().top-2)+"px";
  scroll.scrollTop=previousScroll;

  const hw=document.getElementById("disk-hardware");
  const pv=document.getElementById("disk-pools");
  const bh=document.getElementById("disk-view-hardware");
  const bp=document.getElementById("disk-view-pools");

  function selectView(which){
    storageView=which;
    const hardware=which==="hardware";
    hw.style.display=hardware?"":"none";
    pv.style.display=hardware?"none":"";
    bh.style.background=hardware?"rgba(130,170,220,.16)":"transparent";
    bp.style.background=hardware?"transparent":"rgba(130,170,220,.16)";
    bh.style.opacity=hardware?"1":".62";
    bp.style.opacity=hardware?".62":"1";
  }

  bh.onclick=()=>selectView("hardware");
  bp.onclick=()=>selectView("pools");

  hw.querySelectorAll("[data-disk-individual]").forEach(card=>{card.onclick=()=>{if(storageRaidExpanded.size){storageRaidExpanded.clear();loadDisks();}};});
  for(const primaryRaid of groupedPools){
    const raidCard=document.getElementById(
      "raid-summary-"+primaryRaid.name
    );
    if(raidCard){
      raidCard.onclick=()=>{
        const wasExpanded=storageRaidExpanded.has(primaryRaid.name);
        storageRaidExpanded.clear();
        if(!wasExpanded)storageRaidExpanded.add(primaryRaid.name);
        loadDisks();
      };
    }
  }
}


let networkSelected=null;
let networkPrevious={};
let networkHistory={};

function networkBytes(value){
  value=Number(value||0);
  if(value<1024)return `${value.toFixed(0)} B`;
  if(value<1024**2)return `${(value/1024).toFixed(1)} KiB`;
  if(value<1024**3)return `${(value/1024**2).toFixed(1)} MiB`;
  return `${(value/1024**3).toFixed(2)} GiB`;
}

function networkRate(value){
  value=Math.max(0,Number(value||0));
  if(value<1000)return `${value.toFixed(0)} bps`;
  if(value<1000000)return `${(value/1000).toFixed(1)} Kbps`;
  if(value<1000000000)return `${(value/1000000).toFixed(1)} Mbps`;
  return `${(value/1000000000).toFixed(2)} Gbps`;
}

function networkSpark(values){
  if(!values?.length)return "";
  const max=Math.max(...values,1);
  const w=220,h=42;
  const points=values.map((v,i)=>{
    const x=values.length===1?w:(i/(values.length-1))*w;
    const y=h-(v/max)*(h-4)-2;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
  return `<svg class="network-spark" viewBox="0 0 ${w} ${h}"
    preserveAspectRatio="none">
    <polyline points="${points}" fill="none"
      stroke="currentColor" stroke-width="2"/>
  </svg>`;
}

function networkBridgeFor(name,bridges){
  return Object.entries(bridges||{}).find(
    ([,members])=>members.includes(name)
  )?.[0]||null;
}

function networkPrimaryIP(iface,data){
  const own=(iface.addresses||[]).find(a=>a.family==="inet");
  if(own)return `${own.address}/${own.prefix}`;

  const bridge=networkBridgeFor(iface.name,data.bridges);
  if(!bridge)return "—";

  return `via ${bridge}`;
}

function networkModel(iface){
  return String(iface.hardware||"")
    .replace(/^Ethernet controller:\s*/,"")
    .replace(/^Network controller:\s*/,"")
    .replace(/\s*\(rev [^)]+\)\s*$/,"");
}

function networkLink(iface){
  if(iface.type==="wifi"){
    const w=iface.wifi||{};
    if(!w.connected)return window.PCCI18n.t("Sense connexió");
    const width=(w.tx_bitrate||"").match(/(\d+)MHz/)?.[1];
    return [
      w.ssid,
      w.frequency_mhz>=5925?"6 GHz":
        w.frequency_mhz>=5000?"5 GHz":"2.4 GHz",
      width?`${width} MHz`:null
    ].filter(Boolean).join(" · ");
  }

  return iface.ethernet?.speed||
    (iface.carrier?window.PCCI18n.t("Link actiu"):window.PCCI18n.t("Sense link"));
}

function networkStatus(iface){
  return iface.admin_up?"UP":"DOWN";
}

function updateNetworkRates(data){
  const now=Date.now();

  for(const iface of data.interfaces||[]){
    const st=iface.statistics||{};
    const prev=networkPrevious[iface.name];

    let rx=0,tx=0;

    if(prev){
      const seconds=(now-prev.time)/1000;
      if(seconds>0){
        rx=Math.max(0,(st.rx_bytes-prev.rx)*8/seconds);
        tx=Math.max(0,(st.tx_bytes-prev.tx)*8/seconds);
      }
    }

    iface.rate={rx,tx};

    networkPrevious[iface.name]={
      rx:Number(st.rx_bytes||0),
      tx:Number(st.tx_bytes||0),
      time:now
    };

    const hist=networkHistory[iface.name]||[];
    hist.push(rx+tx);
    while(hist.length>24)hist.shift();
    networkHistory[iface.name]=hist;
  }
}

function networkCard(iface,data){
  const selected=networkSelected===iface.name;
  const status=networkStatus(iface);
  const ip=networkPrimaryIP(iface,data);
  const history=networkHistory[iface.name]||[];
  const lastTest=networkLastSpeedTests[iface.name]||null;

  return `
    <div class="network-card ${selected?"selected":""}"
         data-network="${esc(iface.name)}">
      <div class="network-card-head">
        <div>
          <div class="network-name">${esc(iface.name)}</div>
          <div class="network-kind">
            ${iface.type==="wifi"?"Wi-Fi":"Ethernet"}
          </div>
        </div>
        <span class="network-state ${status==="UP"||status==="CONNECTAT"?"ok":"off"}">
          ${esc(window.PCCI18n.t(status))}
        </span>
      </div>

      <div class="network-model">${esc(networkModel(iface))}</div>

      <div class="network-main">
        <div><span>IP</span><b>${esc(ip)}</b></div>
        <div><span>${esc(window.PCCI18n.t("Link"))}</span><b>${esc(networkLink(iface))}</b></div>
      </div>

      <div class="network-traffic">
        <div>
          <span>↓</span>
          <b>${networkRate(iface.rate?.rx)}</b>
        </div>
        <div>
          <span>↑</span>
          <b>${networkRate(iface.rate?.tx)}</b>
        </div>
      </div>



      ${networkSpark(history)}
    </div>`;
}

let networkSpeedTest=null;
let networkSpeedTimer=null;
let networkLastSpeedTests={};

async function loadNetworkLastSpeedTests(interfaces){
  const pending=interfaces.filter(
    iface=>!(iface.name in networkLastSpeedTests)
  );

  if(!pending.length)return;

  await Promise.all(
    pending.map(async iface=>{
      try{
        const r=await fetch(
          `/api/network/speedtest/last/${encodeURIComponent(iface.name)}`,
          {cache:"no-store"}
        );
        const d=await r.json();

        if(r.ok && d.ok)
          networkLastSpeedTests[iface.name]=d.test||null;
      }catch(e){
        console.error("Last speedtest",iface.name,e);
      }
    })
  );
}

function networkSpeedDate(timestamp){
  if(!timestamp)return "";
  return new Date(Number(timestamp)*1000).toLocaleString(undefined,{
    day:"2-digit",
    month:"2-digit",
    year:"numeric",
    hour:"2-digit",
    minute:"2-digit"
  });
}

function networkSpeedPanel(interfaceName){
  const active=
    networkSpeedTest &&
    networkSpeedTest.interface===interfaceName
      ? networkSpeedTest
      : null;

  const last=networkLastSpeedTests[interfaceName]||null;
  const t=active||last;

  if(!t)return "";

  const historical=!active && !!last;

  if(t.status==="error"){
    return `
      <div class="network-speed-panel">
        <div class="network-speed-results">
          <div class="network-speed-result">
            <span>PING</span>
            <strong>—</strong>
            <small>ms</small>
          </div>
          <div class="network-speed-result">
            <span>${esc(window.PCCI18n.t("DOWNLOAD"))}</span>
            <strong>—</strong>
            <small>Mbps</small>
          </div>
          <div class="network-speed-result">
            <span>${esc(window.PCCI18n.t("UPLOAD"))}</span>
            <strong>—</strong>
            <small>Mbps</small>
          </div>
        </div>
        <div class="network-speed-error">${esc(t.error||window.PCCI18n.t("Error al Speed test"))}</div>
      </div>`;
  }

  const ping=t.ping_ms!=null
    ? Number(t.ping_ms).toFixed(1)
    : "—";

  const download=t.download_mbps!=null
    ? Number(t.download_mbps).toFixed(1)
    : "—";

  const upload=t.upload_mbps!=null
    ? Number(t.upload_mbps).toFixed(1)
    : "—";

  const phase=t.phase||"connecting";
  const pct=Math.max(0,Math.min(100,Number(t.progress||0)));

  const phaseLabel=
    phase==="connecting" ? window.PCCI18n.t("Connectant amb el servidor…") :
    phase==="download" ? window.PCCI18n.t("Download") :
    phase==="upload" ? window.PCCI18n.t("Upload") :
    phase==="finishing" ? window.PCCI18n.t("Finalitzant…") :
    phase==="complete" ? window.PCCI18n.t("Completat") :
    window.PCCI18n.t("Speed test");

  const live=
    (phase==="download"||phase==="upload") &&
    t.current_mbps!=null
      ? `${Number(t.current_mbps).toFixed(1)} Mbps`
      : "";

  const showProgress=
    !!active &&
    (
      t.status==="starting" ||
      t.status==="running"
    );

  return `
    <div class="network-speed-panel">
      <div class="network-speed-results">
        <div class="network-speed-result ${t.ping_ms!=null?"complete":""}">
          <span>PING</span>
          <strong>${ping}</strong>
          <small>ms</small>
        </div>

        <div class="network-speed-result ${t.download_mbps!=null?"complete":""}">
          <span>${esc(window.PCCI18n.t("DOWNLOAD"))}</span>
          <strong>${download}</strong>
          <small>Mbps</small>
        </div>

        <div class="network-speed-result ${t.upload_mbps!=null?"complete":""}">
          <span>${esc(window.PCCI18n.t("UPLOAD"))}</span>
          <strong>${upload}</strong>
          <small>Mbps</small>
        </div>
      </div>

      ${showProgress ? `
        <div class="network-speed-progress-head">
          <span>${phaseLabel}</span>
          <strong>${live}</strong>
          <b>${phase==="download"||phase==="upload"?pct+"%":""}</b>
        </div>
        <div class="network-speed-track">
          <div style="width:${phase==="download"||phase==="upload"?pct:0}%"></div>
        </div>
      ` : `
        <div class="network-speed-complete">
          ${historical
            ? `${window.PCCI18n.t("Últim test")} · ${networkSpeedDate(t.finished_at)}`
            : window.PCCI18n.t("✓ Speed test completat")}
        </div>
      `}

      ${t.server?`
        <div class="network-speed-meta">
          ${esc(t.server)}
          ${t.isp?` · ${esc(t.isp)}`:""}
        </div>
      `:""}
    </div>`;
}
function refreshNetworkSpeedPanel(){
  if(currentPage!=="network")return;
  const panel=document.querySelector("[data-network-speed-panel]");
  if(!panel)return;
  const name=panel.dataset.networkSpeedPanel;
  panel.innerHTML=networkSpeedPanel(name);
  const button=document.querySelector("[data-network-speed-button]");
  if(button){
    const running=networkSpeedTest?.interface===name&&["starting","running"].includes(networkSpeedTest.status);
    button.disabled=button.dataset.carrier!=="true"||running;
    button.querySelector("[data-speed-label]").textContent=window.PCCI18n.t(running?"Test en curs…":"Speed test");
  }
}

async function startNetworkSpeedTest(interfaceName){
  if(networkSpeedTest&&["starting","running"].includes(networkSpeedTest.status))return;
  networkSpeedTest={interface:interfaceName,status:"starting",phase:"connecting",progress:0};
  refreshNetworkSpeedPanel();
  try{
    const r=await fetch(`/api/network/${encodeURIComponent(interfaceName)}/speedtest/start`,{method:"POST"});
    const d=await r.json();
    if(!r.ok||!d.ok)throw new Error(d.error||window.PCCI18n.t("No s'ha pogut iniciar"));
    networkSpeedTest.test_id=d.test_id;
    const poll=async()=>{
      try{
        const sr=await fetch(`/api/network/speedtest/${encodeURIComponent(d.test_id)}`,{cache:"no-store"});
        const sd=await sr.json();
        if(!sr.ok||!sd.ok)throw new Error(sd.error||window.PCCI18n.t("Speed test"));
        networkSpeedTest=sd;
        if(sd.status==="complete")networkLastSpeedTests[interfaceName]={...sd};
        refreshNetworkSpeedPanel();
        if(!["complete","error"].includes(sd.status))networkSpeedTimer=setTimeout(poll,350);
        else networkSpeedTimer=null;
      }catch(e){
        networkSpeedTimer=null;
        networkSpeedTest={interface:interfaceName,status:"error",error:e.message};
        refreshNetworkSpeedPanel();
      }
    };
    networkSpeedTimer=setTimeout(poll,350);
  }catch(e){
    networkSpeedTest={interface:interfaceName,status:"error",error:e.message};
    refreshNetworkSpeedPanel();
  }
}

function networkDetail(iface,data){
  if(!iface)return "";

  const bridge=networkBridgeFor(iface.name,data.bridges);
  const st=iface.statistics||{};
  const w=iface.wifi||{};
  const e=iface.ethernet||{};

  const specific=iface.type==="wifi" ? `
    <div class="network-compact-section">
      <h3>${esc(window.PCCI18n.t("Connexió Wi-Fi"))}</h3>
      <div class="network-detail-grid">
        <div><span>${esc(window.PCCI18n.t("Xarxa"))}</span><b>${esc(w.ssid||"—")}</b></div>
        <div><span>${esc(window.PCCI18n.t("Senyal"))}</span><b>${w.signal_dbm!=null?`${w.signal_dbm} dBm`:"—"}</b></div>
        <div><span>${esc(window.PCCI18n.t("Freqüència"))}</span><b>${w.frequency_mhz?`${w.frequency_mhz} MHz`:"—"}</b></div>
        <div><span>BSSID</span><b>${esc(w.bssid||"—")}</b></div>
        <div><span>${esc(window.PCCI18n.t("↓ Link"))}</span><b>${esc(w.rx_bitrate||"—")}</b></div>
        <div><span>${esc(window.PCCI18n.t("↑ Link"))}</span><b>${esc(w.tx_bitrate||"—")}</b></div>
      </div>
    </div>` : `
    <div class="network-compact-section">
      <h3>${esc(window.PCCI18n.t("Connexió Ethernet"))}</h3>
      <div class="network-detail-grid">
        <div><span>${esc(window.PCCI18n.t("Link"))}</span><b>${iface.carrier?window.PCCI18n.t("Connectat"):window.PCCI18n.t("Sense link")}</b></div>
        <div><span>${esc(window.PCCI18n.t("Velocitat"))}</span><b>${esc(e.speed||"—")}</b></div>
        <div><span>${esc(window.PCCI18n.t("Dúplex"))}</span><b>${esc(e.duplex||"—")}</b></div>
        <div><span>${esc(window.PCCI18n.t("Autonegociació"))}</span><b>${esc(e.autonegotiation||"—")}</b></div>
      </div>
    </div>`;

  let dependency=window.PCCI18n.t("Sense dependències detectades.");
  if(bridge){
    const members=(data.bridges?.[bridge]||[]).filter(x=>x!==iface.name);
    dependency=`${bridge} · ${members.length} ${window.PCCI18n.t("interfícies virtuals connectades")}`;
  }
  if(iface.type==="wifi")
    dependency=window.PCCI18n.t("Interfície Wi-Fi amb routing gestionat pel host.");

  const speedForThis=networkSpeedPanel(iface.name);

  const speedRunning=
    networkSpeedTest?.interface===iface.name &&
    ["starting","running"].includes(networkSpeedTest.status);

  const canSpeed=!!iface.carrier;
  const canReconnect=iface.type==="wifi";
  const protectedManagement=iface.name==="nic2";

  return `
    <div class="network-detail">
      <div class="network-detail-title">
        <div>
          <h2>${esc(iface.name)}</h2>
          <div>${esc(networkModel(iface))}</div>
        </div>
        <div class="network-live-rate">
          ↓ ${networkRate(iface.rate?.rx)}
          &nbsp;&nbsp; ↑ ${networkRate(iface.rate?.tx)}
        </div>
      </div>

      <div class="detail-section resource-controls network-resource-controls">
        <div class="control-buttons">
          <button
            class="action-btn primary"
            data-network-speed-button data-carrier="${canSpeed}"
            onclick="startNetworkSpeedTest('${esc(iface.name)}')"
            ${!canSpeed||speedRunning?"disabled":""}>
            <span class="action-icon">↕</span>
            <span data-speed-label>${speedRunning?window.PCCI18n.t("Test en curs…"):window.PCCI18n.t("Speed test")}</span>
          </button>

          ${canReconnect?`
            <button class="action-btn" disabled>
              <span class="action-icon">↻</span>
              ${esc(window.PCCI18n.t("Reconnect"))}
            </button>
          `:""}

          <button class="action-btn" disabled>
            <span class="action-icon">▶</span>
            ${esc(window.PCCI18n.t("Up"))}
          </button>

          <button
            class="action-btn danger"
            disabled
            title="${protectedManagement?window.PCCI18n.t("Protegit: connexió de gestió del PVE"):""}">
            <span class="action-icon">■</span>
            ${esc(window.PCCI18n.t("Down"))}
          </button>
        </div>
      </div>

      <div data-network-speed-panel="${esc(iface.name)}">${speedForThis}</div>

      <div class="network-detail-body">
        <div class="network-compact-section">
          <h3>${esc(window.PCCI18n.t("Adaptador"))}</h3>
          <div class="network-detail-grid">
            <div><span>${esc(window.PCCI18n.t("Estat"))}</span><b>${esc(window.PCCI18n.t(networkStatus(iface)))}</b></div>
            <div><span>IP</span><b>${esc(networkPrimaryIP(iface,data))}</b></div>
            <div><span>MAC</span><b>${esc(iface.mac||"—")}</b></div>
            <div><span>${esc(window.PCCI18n.t("Bridge"))}</span><b>${esc(bridge||"—")}</b></div>
            <div><span>${esc(window.PCCI18n.t("Driver"))}</span><b>${esc(iface.driver||"—")}</b></div>
            <div><span>PCI</span><b>${esc(iface.bus||"—")}</b></div>
          </div>
        </div>

        ${specific}

        <div class="network-compact-section">
          <h3>${esc(window.PCCI18n.t("Trànsit"))}</h3>
          <div class="network-detail-grid">
            <div><span>${esc(window.PCCI18n.t("↓ Acumulat"))}</span><b>${networkBytes(st.rx_bytes)}</b></div>
            <div><span>${esc(window.PCCI18n.t("↑ Acumulat"))}</span><b>${networkBytes(st.tx_bytes)}</b></div>
            <div><span>${esc(window.PCCI18n.t("Errors ↓ / ↑"))}</span><b>${st.rx_errors||0} / ${st.tx_errors||0}</b></div>
            <div><span>${esc(window.PCCI18n.t("Drops ↓ / ↑"))}</span><b>${st.rx_dropped||0} / ${st.tx_dropped||0}</b></div>
          </div>
        </div>

        <div class="network-compact-section">
          <h3>${esc(window.PCCI18n.t("Ús i routing"))}</h3>
          <div class="network-dependency">${esc(dependency)}</div>
        </div>
      </div>

    </div>`;
}

async function loadNetwork(){
  const r=await pageRead("/api/network",{cache:"no-store"});
  const data=await r.json();

  if(!r.ok || !data.ok)
    throw new Error(data.error||"Network API");

  if(
    data.status==="not_configured" ||
    data.status==="unavailable" ||
    data.available===false
  ){
    setHead(
      window.PCCI18n.t("Xarxa"),
      window.PCCI18n.t("Adaptadors físics, trànsit i connectivitat del Proxmox"),
      [window.PCCI18n.t("No configurat")]
    );
    document.getElementById("content").innerHTML=featureState(
      window.PCCI18n.t("Xarxa no disponible"),
      statusMessage(data,window.PCCI18n.t("Gestió de xarxa per SSH")),
      window.PCCI18n.t("Aquesta pantalla necessita una connexió SSH explícita al host de xarxa. No és necessària per usar la resta del Control Center."),
      "network"
    );
    bindSystemSetupLinks();
    return;
  }

  updateNetworkRates(data);
  await loadNetworkLastSpeedTests(data.interfaces||[]);

  if(currentPage!=="network")return;
  if(!networkSelected && data.interfaces?.length)
    networkSelected=data.interfaces.find(x=>x.carrier)?.name||
      data.interfaces[0].name;

  const selected=data.interfaces.find(
    x=>x.name===networkSelected
  )||data.interfaces[0];

  setHead(
    window.PCCI18n.t("Xarxa"),
    window.PCCI18n.t("Adaptadors físics, trànsit i connectivitat del Proxmox"),
    [`${data.interfaces.length} ${window.PCCI18n.t("adaptadors físics")}`]
  );

  const content=document.getElementById("content");
  const previousPanel=content.querySelector("[data-network-speed-panel]");
  content.innerHTML=`
    <div class="network-layout">
      <div class="network-cards">
        ${data.interfaces.map(x=>networkCard(x,data)).join("")}
      </div>
      ${networkDetail(selected,data)}
    </div>
  `;

  const nextPanel=content.querySelector("[data-network-speed-panel]");
  if(previousPanel&&nextPanel&&previousPanel.dataset.networkSpeedPanel===nextPanel.dataset.networkSpeedPanel)nextPanel.replaceWith(previousPanel);
  refreshNetworkSpeedPanel();
  document.querySelectorAll("[data-network]").forEach(card=>{
    card.onclick=()=>{
      networkSelected=card.dataset.network;
      loadNetwork();
    };
  });
}


async function refreshContainersInPlace(){
  // Background refresh must never replace the Containers DOM while the user is
  // scrolling, selecting a CT or working in a modal. Update only live values.
  const response=await fetch("/api/containers",{cache:"no-store"});
  if(!response.ok)throw new Error("Containers API");
  const items=await response.json();
  items.sort((a,b)=>{
    const ta=a.type==="qemu"?0:1;
    const tb=b.type==="qemu"?0:1;
    if(ta!==tb)return ta-tb;
    return Number(a.vmid)-Number(b.vmid);
  });
  const previousIds=new Set((window.currentResources||[]).map(x=>x.id));
  const currentIds=new Set(items.map(x=>x.id));
  const structureChanged=previousIds.size!==currentIds.size||[...previousIds].some(id=>!currentIds.has(id));
  if(structureChanged)return; // next explicit render will rebuild safely
  for(const resource of items)updateResourceUI(resource);
  window.currentResources=items;
}

const pageReadCache=new Map();
const pageReadPending=new Map();
const pageReadTTL={"/api/containers":5000,"/api/apps":10000,"/api/network":5000,"/api/proxy-hosts":30000,"/api/storage":120000,"/api/backups":300000,"/api/overview":10000,"/api/features":30000,"/api/setup/status":30000,"/api/setup/journey":60000,"/api/system/attention":60000};
function refreshPageRead(url){
  if(pageReadPending.has(url))return pageReadPending.get(url).then(r=>r.clone());
  const pending=fetch(url,{cache:"no-store"}).then(async r=>{
    if(r.ok){const copy=r.clone();const body=await copy.arrayBuffer();if(pageReadPending.get(url)===pending)pageReadCache.set(url,{response:new Response(body,{status:r.status,headers:r.headers}),at:Date.now()});}
    return r;
  }).finally(()=>{if(pageReadPending.get(url)===pending)pageReadPending.delete(url);});
  pageReadPending.set(url,pending);
  return pending.then(r=>r.clone());
}
function pageRead(url,options){
  const cached=pageReadCache.get(url);
  if(cached&&Date.now()-cached.at<(pageReadTTL[url]||5000))return Promise.resolve(cached.response.clone());
  return refreshPageRead(url);
}
const pageEndpoints={overview:["/api/overview"],containers:["/api/containers","/api/apps"],apps:["/api/apps"],network:["/api/network"],proxy:["/api/proxy-hosts","/api/apps"],disks:["/api/storage"],backups:["/api/backups"]};
let warming=false;
async function warmPages(){
  if(warming||onboardingActive||document.visibilityState!=="visible"||!featureStateCache)return;
  warming=true;
  try{
    const urls=new Set();
    for(const [page,endpoints] of Object.entries(pageEndpoints)){
      const button=document.querySelector('nav button[data-page="'+page+'"]');
      if(button&&!button.hidden)endpoints.forEach(url=>urls.add(url));
    }
    const queue=[...urls].filter(url=>!pageReadCache.has(url)||Date.now()-pageReadCache.get(url).at>=pageReadTTL[url]);
    await Promise.all(Array.from({length:2},async()=>{while(queue.length){const url=queue.shift();try{await refreshPageRead(url);}catch(e){console.debug("Prefetch",url,e);}}}));
    const projectsTab=document.querySelector('nav button[data-page="projects"]');
    if(projectsTab&&!projectsTab.hidden)await window.refreshProjectsBackground?.();
  }finally{warming=false;}
}
let renderedPage=null,renderSequence=0,globalRefresh=null;
async function finishProxmoxOnboarding(){
  // Finish older reads before clearing their cached responses, so a response
  // started before the credential mutation cannot repopulate stale setup state.
  if(globalRefresh)await globalRefresh.catch(()=>{});
  await Promise.allSettled([...pageReadPending.values()]);
  pageReadCache.clear();
  setupStatusCache=null;
  featureStateCache=null;
  overviewCache=null;
  onboardingJourneyCache=null;
  delete proxmoxSetupPanelHtml.urlDraft;
  const refreshed=await refreshGlobalState();
  if(!refreshed)return;
  systemSetupFocus=null;
  currentPage="overview";
  document.querySelectorAll("nav button[data-page]").forEach(button=>button.classList.toggle("active",button.dataset.page==="overview"));
  document.getElementById("content").replaceChildren();
  await render();
}

function setGlobalConnectionStatus(label,ready=false){
  const status=document.getElementById("globalStatus");
  if(!status)return;
  status.removeAttribute("data-i18n-initial");
  status.dataset.i18n=label;
  status.textContent=window.PCCI18n.t(label);
  status.classList.toggle("provider-ready",ready);
}

function updateGlobalConnectionStatus(){
  const status=document.getElementById("globalStatus");
  if(!status)return;
  const provider=setupStatusCache?.providers?.proxmox;
  const ready=setupStatusCache?.status==="complete" && provider?.available===true;
  const label=setupStatusCache?.status==="recovery_required"?"Recovery":onboardingActive?"Setup pendent":ready?"Connectat":"No disponible";
  setGlobalConnectionStatus(label,ready);
}
async function refreshGlobalState(){
  if(globalRefresh)return globalRefresh;
  globalRefresh=(async()=>{
    const setupStatus=await loadSetupStatus();
    if(setupStatus.status==="recovery_required"){renderSetupRecovery(setupStatus);return false;}
    onboardingActive=!!setupStatus.setup_required;
    document.body.classList.remove("setup-active");
    updateOnboardingNavigationLock();
    updateGlobalConnectionStatus();
    await loadFeatureState();
    await Promise.allSettled([loadAttentionAlerts(),loadSystemSetupJourney()]);
    return true;
  })().finally(()=>globalRefresh=null);
  return globalRefresh;
}
async function render(){
  const sequence=++renderSequence;
  const page=currentPage;
  if(renderedPage!==page){
    renderedPage=page;
    setHead(featureLabel(page==="settings"?"Configuració":page),"");
    document.getElementById("content").innerHTML='<div class="card" role="status" data-i18n="Carregant dades…">Carregant dades…</div>';
  }
  try{
    if(!featureStateCache||!setupStatusCache){if(!await refreshGlobalState())return;}
    if(sequence!==renderSequence||page!==currentPage)return;
    if(page==="containers")await loadContainers();
    else if(page==="apps"){if(appsView==="discover")await loadDiscoverApps();else await loadApps();}
    else if(page==="network")await loadNetwork();
    else if(page==="proxy")await loadProxy();
    else if(page==="overview")await loadOverview();
    else if(page==="backups")await loadBackups();
    else if(page==="disks")await loadDisks();
    else if(page==="projects")window.renderDevProjectsPage?.();
    else if(page==="settings")await renderSettings();
    if(sequence===renderSequence){updateActivePageTitle();updateGlobalConnectionStatus();}
    warmPages();
  }catch(e){
    if(sequence!==renderSequence||page!==currentPage)return;
    console.error(e);
    setGlobalConnectionStatus("Error de connexió");
    if(page==="projects"&&document.querySelector("#pcc-default-qa table"))return;
    document.getElementById("content").innerHTML='<div class="card status ko">'+esc(pccDisplayMessage("No s’han pogut carregar les dades."))+' '+esc(pccDisplayMessage(e.message||e))+'</div>';
  }
}

document.querySelectorAll("nav button").forEach(button=>{
  button.addEventListener("click",async ()=>{
    if(!(await overviewConfirmDiscardChanges()))return;
    document.querySelectorAll("nav button")
      .forEach(x=>x.classList.remove("active"));
    button.classList.add("active");
    currentPage=button.dataset.page;

    if(currentPage==="apps"){
      appsView="installed";
    }

    render();
  });
});

document.getElementById("settingsButton")?.addEventListener("click",()=>{
  overviewConfirmDiscardChanges().then(ok=>{
    if(!ok)return;
  overviewSettingsTab="system";
  systemSetupFocus=null;
  currentPage="settings";
  document.querySelectorAll("nav button")
    .forEach(x=>x.classList.remove("active"));
  render();
  });
});

render();
setInterval(()=>{
  if(document.visibilityState!=="visible"||overviewCustomize||onboardingActive)return;
  const widgets=(overviewCache?.zones||[]).filter(z=>z.visible!==false&&["overview.traffic","overview.io","overview.resources","network.interfaces","overview.internet"].includes(z.config?.widget?.provider));
  if(!widgets.length)return;
  const interval=Math.min(...widgets.map(z=>Math.max(["overview.resources","overview.traffic","network.interfaces"].includes(z.config.widget.provider)?1:5,Number(z.config.widget.refresh_seconds)||60)));
  if(!overviewModuleBusy&&Date.now()-overviewThroughputLast>=interval*1000){overviewThroughputLast=Date.now();refreshOverviewModuleWidgets();}
},1000);
setInterval(()=>{if(document.visibilityState==="visible")refreshGlobalState().catch(error=>{setGlobalConnectionStatus("Error de connexió");console.warn(error);});},60000);
refreshTimer=setInterval(()=>{
  if(document.visibilityState!=="visible")return;
  if(onboardingActive)return;
  warmPages();
  if(currentPage==="backups"||currentPage==="disks"||currentPage==="settings"||currentPage==="projects")return;
  // Keep the SSH wizard DOM intact while the user is editing.
  const sshWizard=document.getElementById("sshWizard");
  if(sshWizard && !sshWizard.hidden)return;

  if(currentPage==="proxy"){
    updateProxyHealth();
    return;
  }

  if(currentPage==="apps" && appsView==="discover"){
    return;
  }

  if(currentPage==="containers"){
    refreshContainersInPlace().catch(error=>console.error("Containers background refresh",error));
    return;
  }

  render();
},5000);

let logsContext=null;
let logsTimer=null;

function getAppConfig(ct,name){
  const configured=
    window.APP_CONFIG?.[`${ct}:${name}`]||{};

  if(configured.url){
    return configured;
  }

  const data=window.currentAppsData;
  const app=data?.apps?.find(
    item=>
      Number(item.ct)===Number(ct)
      && item.name===name
  );

  if(!app){
    return configured;
  }

  const host=Array.isArray(data.hosts)
    ? data.hosts.find(
        item=>Number(item.ct)===Number(ct)
      )
    : data.hosts?.[ct];

  if(!host?.ip){
    return configured;
  }

  const candidates=[];
  // Docker publishes service ports as well as browser endpoints.
  const servicePorts=new Set([20,21,22,23,25,53,67,68,69,110,111,123,135,137,138,139,143,161,162,389,445,465,514,587,636,853,993,995,1883,2049,2375,2376,3306,5432,5672,6379,6443,8883,9092,27017]);
  const webPorts=new Set([80,81,443,3000,3001,5000,8000,8008,8080,8081,8443,8888]);
  for(const component of (app.components||[])){
    for(const entry of String(component.ports||"").split(",")){
      const match=entry.trim().match(/(?:^|:)(\d+)->(\d+)\/tcp$/);
      if(!match)continue;
      const published=Number(match[1]), target=Number(match[2]);
      if(servicePorts.has(target))continue;
      candidates.push({published,target,score:webPorts.has(target)?2:1});
    }
  }
  candidates.sort((a,b)=>b.score-a.score);
  if(candidates.length){
    const {published,target}=candidates[0];
    const scheme=[443,8443].includes(target)?"https":"http";
    const address=String(host.ip);
    const authority=address.includes(":")&&!address.startsWith("[")?`[${address}]`:address;
    return {...configured,url:`${scheme}://${authority}:${published}`,auto_url:true};
  }

  return configured;
}

function openApp(ct,name){
  const cfg=getAppConfig(ct,name);

  if(!cfg.url)
    return;

  window.open(cfg.url,"_blank","noopener,noreferrer");
}

function openLogs(ct,name){
  const app=window.currentAppsData?.apps?.find(
    a=>a.ct===ct && a.name===name
  );

  if(!app) return;

  logsContext={ct,name};

  document.getElementById("logsApp").textContent=name;
  document.getElementById("logsHost").textContent=
    `CT${ct} · ${app.host}`;

  const select=document.getElementById("logsComponent");
  select.innerHTML=(app.components||[]).map(c=>
    `<option value="${esc(c.name)}">${esc(c.name)}</option>`
  ).join("");

  document.getElementById("logsDrawer").classList.add("open");
  document.getElementById("logsBackdrop").classList.add("open");

  refreshLogs();
}

function closeLogs(){
  document.getElementById("logsDrawer").classList.remove("open");
  document.getElementById("logsBackdrop").classList.remove("open");

  if(logsTimer){
    clearInterval(logsTimer);
    logsTimer=null;
  }

  document.getElementById("logsAuto").checked=false;
}

function stripAnsi(text){
  return String(text || "")
    .replace(/\x1B\[[0-?]*[ -/]*[@-~]/g,"")
    .replace(/\x1B\][^\x07]*(?:\x07|\x1B\\)/g,"");
}

async function refreshLogs(){
  if(!logsContext) return;

  const component=document.getElementById("logsComponent").value;
  const tail=document.getElementById("logsTail").value;
  const status=document.getElementById("logsStatus");
  const output=document.getElementById("logsOutput");

  status.textContent=window.PCCI18n.t("Actualitzant...");

  try{
    const r=await fetch(
      `/api/apps/${logsContext.ct}/${encodeURIComponent(logsContext.name)}`+
      `/logs/${encodeURIComponent(component)}?tail=${tail}`,
      {cache:"no-store"}
    );

    const data=await r.json();

    if(!data.ok)
      throw new Error(data.error||window.PCCI18n.t("No s'han pogut obtenir els logs"));

    output.textContent=stripAnsi(data.logs)||window.PCCI18n.t("(sense logs)");
    status.textContent=
      `${component} · ${window.PCCI18n.t("últimes")} ${tail} ${window.PCCI18n.t("línies")} · ${window.PCCI18n.t("actualitzat")} ${new Date().toLocaleTimeString()}`;

    output.scrollTop=output.scrollHeight;

  }catch(e){
    status.textContent=window.PCCI18n.t("Error");
    output.textContent=pccDisplayMessage(e.message);
  }
}

document.getElementById("logsComponent")?.addEventListener(
  "change",refreshLogs
);

document.getElementById("logsTail")?.addEventListener(
  "change",refreshLogs
);

document.getElementById("logsAuto")?.addEventListener("change",e=>{
  if(logsTimer){
    clearInterval(logsTimer);
    logsTimer=null;
  }

  if(e.target.checked)
    logsTimer=setInterval(refreshLogs,5000);
});

document.getElementById("logsBackdrop")?.addEventListener(
  "click",closeLogs
);

document.addEventListener("keydown",e=>{
  if(e.key==="Escape" &&
     document.getElementById("logsDrawer")?.classList.contains("open"))
    closeLogs();
});


/* URIester application uninstall lifecycle */

window.appUninstallSessionId=null;
window.appUninstallContext=null;

function closeAppUninstallDialog(){
  const dialog=document.getElementById("appUninstallDialog");
  if(dialog)dialog.remove();
  closeDiscoverInstallConsole();
}

function setLifecycleConsoleTitle(title){
  const panel=ensureDiscoverInstallConsole();
  const heading=panel.querySelector(
    ".discover-install-console-header strong"
  );
  if(heading)heading.textContent=title;
}

function openAppUninstall(ct,name){
  closeAppUninstallDialog();

  window.appUninstallContext={
    ct:Number(ct),
    name:String(name)
  };

  const overlay=document.createElement("div");
  overlay.id="appUninstallDialog";
  overlay.className="discover-install-overlay";

  overlay.innerHTML=`
    <div class="discover-install-dialog"
         role="dialog"
         aria-modal="true"
         aria-labelledby="appUninstallTitle">

      <div class="discover-install-header">
        <div class="discover-install-app">
          <div>
            <strong id="appUninstallTitle">
              ${window.PCCI18n.t("Desinstal·lar")} ${esc(name)}
            </strong>
            <span>CT${Number(ct)} · URIester</span>
          </div>
        </div>
      </div>

      <div class="discover-install-body">
        <div class="discover-install-review">
          <div class="discover-install-review-row">
            <span>${esc(window.PCCI18n.t("Aplicació"))}</span>
            <strong>${esc(name)}</strong>
          </div>

          <div class="discover-install-review-row">
            <span>${esc(window.PCCI18n.t("Destí"))}</span>
            <strong>CT${Number(ct)}</strong>
          </div>
        </div>

        <div style="margin-top:18px">
          <strong>${esc(window.PCCI18n.t("Dades persistents"))}</strong>
          <p class="muted" style="margin:6px 0 12px">${esc(window.PCCI18n.t("Per defecte URIester eliminarà els serveis i el projecte, però conservarà totes les dades persistents."))}</p>

          <label style="display:flex;gap:10px;align-items:flex-start">
            <input type="checkbox"
                   id="appUninstallDeleteStorage"
                   onchange="updateAppUninstallDestructiveState()">
            <span>
              <strong>${esc(window.PCCI18n.t("Eliminar també les dades persistents"))}</strong><br>
              <span class="muted">${esc(window.PCCI18n.t("Aquesta opció elimina definitivament les dades gestionades per URIester per a aquesta aplicació."))}</span>
            </span>
          </label>

          <div id="appUninstallDanger"
               class="status ko"
               style="display:none;margin-top:14px">${esc(window.PCCI18n.t("Les dades persistents s'eliminaran definitivament. Aquesta acció no es pot desfer."))}</div>
        </div>
      </div>

      <div class="discover-install-footer">
        <button class="action-btn"
                type="button"
                onclick="closeAppUninstallDialog()">${esc(window.PCCI18n.t("Cancel·lar"))}</button>

        <button class="action-btn danger"
                type="button"
                data-uninstall-start
                onclick="startAppUninstall()">${esc(window.PCCI18n.t("Desinstal·lar"))}</button>
      </div>
    </div>
  `;

  document.body.appendChild(overlay);
}

function updateAppUninstallDestructiveState(){
  const checked=Boolean(
    document.getElementById(
      "appUninstallDeleteStorage"
    )?.checked
  );

  const warning=document.getElementById(
    "appUninstallDanger"
  );

  const button=document.querySelector(
    "#appUninstallDialog [data-uninstall-start]"
  );

  if(warning){
    warning.style.display=checked?"block":"none";
  }

  if(button){
    button.textContent=checked
      ?window.PCCI18n.t("Desinstal·lar i eliminar dades")
      :window.PCCI18n.t("Desinstal·lar");
  }
}

async function startAppUninstall(){
  const context=window.appUninstallContext;
  if(!context)return;

  const deleteStorage=Boolean(
    document.getElementById(
      "appUninstallDeleteStorage"
    )?.checked
  );

  if(deleteStorage){
    const confirmed=await showConfirm({
      title:window.PCCI18n.t("Eliminar aplicació i dades"),
      text:
        window.PCCI18n.t("URIester eliminarà l'aplicació i totes les seves dades persistents gestionades. Aquesta acció no es pot desfer."),
      target:`${context.name} · CT${context.ct}`,
      icon:"×",
      confirmText:window.PCCI18n.t("Eliminar app i dades")
    });

    if(!confirmed)return;
  }

  const button=document.querySelector(
    "#appUninstallDialog [data-uninstall-start]"
  );

  if(button){
    button.disabled=true;
    button.textContent=window.PCCI18n.t("Preparant…");
  }

  try{
    const response=await fetch(
      `/api/apps/${context.ct}/${encodeURIComponent(context.name)}/uninstall-session`,
      {
        method:"POST",
        headers:{
          "Content-Type":"application/json"
        },
        body:JSON.stringify({
          delete_storage:deleteStorage
        })
      }
    );

    const result=await response.json();

    if(!response.ok || !result?.ok){
      throw new Error(
        result?.error
        || window.PCCI18n.t("No s'ha pogut iniciar la desinstal·lació.")
      );
    }

    window.appUninstallSessionId=result.session_id;

    showAppUninstallProgress(result.session);
  }catch(error){
    if(button){
      button.disabled=false;
      button.textContent=deleteStorage
        ?window.PCCI18n.t("Desinstal·lar i eliminar dades")
        :window.PCCI18n.t("Desinstal·lar");
    }

    const body=document.querySelector(
      "#appUninstallDialog .discover-install-body"
    );

    if(body){
      let errorBox=document.getElementById(
        "appUninstallInlineError"
      );

      if(!errorBox){
        errorBox=document.createElement("div");
        errorBox.id="appUninstallInlineError";
        errorBox.className="status ko";
        errorBox.style.marginTop="16px";
        body.appendChild(errorBox);
      }

      errorBox.textContent=pccDisplayMessage(error.message);
    }
  }
}

function updateAppUninstallProgress(session){
  if(!session)return;

  setLifecycleConsoleTitle(
    window.PCCI18n.t("Consola de desinstal·lació")
  );
  updateDiscoverInstallConsole(session);

  const dialog=document.getElementById(
    "appUninstallDialog"
  );
  if(!dialog)return;

  (session.progress||[]).forEach(item=>{
    const row=dialog.querySelector(
      `[data-uninstall-progress="${CSS.escape(String(item.id))}"]`
    );
    if(!row)return;

    const state=row.querySelector("strong");
    if(state){
      state.textContent=
        discoverInstallStatusLabel(item.status);
      state.dataset.status=item.status||"pending";
    }
  });

  const heading=dialog.querySelector(
    "[data-uninstall-heading]"
  );
  const detail=dialog.querySelector(
    "[data-uninstall-detail]"
  );
  const timer=dialog.querySelector(
    "[data-uninstall-total-time]"
  );
  const cancelButton=dialog.querySelector(
    "[data-uninstall-cancel]"
  );
  const closeButton=dialog.querySelector(
    "[data-uninstall-close]"
  );

  if(timer){
    timer.textContent=
      `${window.PCCI18n.t("Temps total")} · ${discoverInstallFormatElapsed(
        discoverInstallTotalElapsed(session)
      )}`;
  }

  const terminal=[
    "completed",
    "failed",
    "cancelled"
  ].includes(session.status);

  if(cancelButton){
    const cancelAllowed=
      session.cancel_allowed!==false;

    cancelButton.hidden=
      terminal
      || (!cancelAllowed && session.status!=="cancelling");

    if(session.status==="cancelling"){
      cancelButton.hidden=false;
      cancelButton.disabled=true;
      cancelButton.textContent=window.PCCI18n.t("Cancel·lant…");
    }else if(!terminal && cancelAllowed){
      cancelButton.disabled=false;
      cancelButton.textContent=window.PCCI18n.t("Cancel·lar");
    }
  }

  if(closeButton){
    closeButton.hidden=!terminal;
  }

  if(session.status==="completed"){
    if(heading){
      heading.textContent=
        window.PCCI18n.t("Desinstal·lació completada");
    }

    if(detail){
      detail.textContent=session.delete_storage
        ?window.PCCI18n.t("L'aplicació i les dades persistents s'han eliminat.")
        :window.PCCI18n.t("L'aplicació s'ha eliminat i les dades persistents s'han conservat.");
    }

    return;
  }

  if(session.status==="failed"){
    if(heading){
      heading.textContent=
        window.PCCI18n.t("La desinstal·lació ha fallat");
    }

    if(detail){
      detail.textContent=
        window.PCCI18n.t("No s'ha pogut completar. Consulta la consola per al detall tècnic.");
    }

    return;
  }

  if(session.status==="cancelling"){
    if(heading){
      heading.textContent=
        window.PCCI18n.t("Cancel·lant desinstal·lació");
    }

    if(detail){
      detail.textContent=
        window.PCCI18n.t("URIester està interrompent l'operació en un punt segur.");
    }

    return;
  }

  if(session.status==="cancelled"){
    if(heading){
      heading.textContent=
        window.PCCI18n.t("Desinstal·lació cancel·lada");
    }

    if(detail){
      detail.textContent=
        window.PCCI18n.t("La desinstal·lació s'ha interromput. Les dades persistents s'han conservat.");
    }

    return;
  }

  const current=(session.progress||[]).find(
    item=>item.status==="running"
  );

  if(current){
    if(heading)heading.textContent=current.label;

    if(detail){
      detail.textContent=
        current.detail
        || window.PCCI18n.t("URIester està executant aquesta fase.");
    }
  }
}

function showAppUninstallProgress(session){
  const context=window.appUninstallContext;
  if(!context || !session)return;

  closeAppUninstallDialog();

  const overlay=document.createElement("div");
  overlay.id="appUninstallDialog";
  overlay.className="discover-install-overlay";

  const rows=(session.progress||[]).map(item=>`
    <div class="discover-install-review-row"
         data-uninstall-progress="${esc(item.id)}">
      <span>${esc(item.label)}</span>
      <strong data-status="${esc(item.status||"pending")}">
        ${esc(discoverInstallStatusLabel(item.status))}
      </strong>
    </div>
  `).join("");

  overlay.innerHTML=`
    <div class="discover-install-dialog"
         role="dialog"
         aria-modal="true">

      <div class="discover-install-header">
        <div class="discover-install-app">
          <div>
            <strong data-uninstall-heading>
              ${window.PCCI18n.t("Desinstal·lant")} ${esc(context.name)}
            </strong>
            <span data-uninstall-total-time>
              ${window.PCCI18n.t("Temps total")} · 0:00
            </span>
          </div>
        </div>
      </div>

      <div class="discover-install-body">
        <div class="discover-install-review">
          ${rows}
        </div>

        <div class="muted"
             data-uninstall-detail
             style="margin-top:16px">${esc(window.PCCI18n.t("URIester està preparant la desinstal·lació."))}</div>
      </div>

      <div class="discover-install-footer">
        <button class="action-btn"
                type="button"
                onclick="openDiscoverInstallConsole()">${esc(window.PCCI18n.t("Consola"))}</button>

        <button class="action-btn danger"
                type="button"
                data-uninstall-cancel
                onclick="cancelAppUninstall()">${esc(window.PCCI18n.t("Cancel·lar"))}</button>

        <button class="action-btn"
                type="button"
                data-uninstall-close
                hidden
                onclick="closeAppUninstallDialog()">${esc(window.PCCI18n.t("Tancar"))}</button>
      </div>
    </div>
  `;

  document.body.appendChild(overlay);

  setLifecycleConsoleTitle(
    window.PCCI18n.t("Consola de desinstal·lació")
  );
  openDiscoverInstallConsole();
  updateAppUninstallProgress(session);

  pollAppUninstallProgress(session.id);
}

async function cancelAppUninstall(){
  const sessionId=window.appUninstallSessionId;
  if(!sessionId)return;

  const button=document.querySelector(
    "#appUninstallDialog [data-uninstall-cancel]"
  );

  if(button){
    button.disabled=true;
    button.textContent=window.PCCI18n.t("Cancel·lant…");
  }

  try{
    const response=await fetch(
      `/api/uninstall/session/${encodeURIComponent(sessionId)}/cancel`,
      {method:"POST"}
    );

    const result=await response.json();

    if(!response.ok || !result?.ok){
      throw new Error(
        result?.error
        || window.PCCI18n.t("No s'ha pogut cancel·lar la desinstal·lació.")
      );
    }

    updateAppUninstallProgress(result.session);
  }catch(error){
    if(button){
      button.disabled=false;
      button.textContent=window.PCCI18n.t("Cancel·lar");
    }

    const detail=document.querySelector(
      "#appUninstallDialog [data-uninstall-detail]"
    );

    if(detail){
      detail.textContent=
        `${window.PCCI18n.t("No s'ha pogut cancel·lar")}: ${error.message}`;
    }
  }
}

async function pollAppUninstallProgress(sessionId){
  if(!sessionId)return;

  try{
    const response=await fetch(
      `/api/uninstall/session/${encodeURIComponent(sessionId)}`,
      {cache:"no-store"}
    );

    const result=await response.json();

    if(!response.ok || !result?.ok){
      throw new Error(
        result?.error
        || window.PCCI18n.t("No s'ha pogut consultar la desinstal·lació.")
      );
    }

    const session=result.session;
    updateAppUninstallProgress(session);

    if(session.status==="completed"){
      if(
        appsView==="installed"
        && typeof loadApps==="function"
      ){
        await loadApps();
      }else if(
        appsView==="discover"
        && typeof loadDiscoverApps==="function"
      ){
        await loadDiscoverApps();
      }
      return;
    }

    if(
      session.status==="failed"
      || session.status==="cancelled"
    ){
      return;
    }

    window.setTimeout(
      ()=>pollAppUninstallProgress(sessionId),
      500
    );
  }catch(error){
    const detail=document.querySelector(
      "#appUninstallDialog [data-uninstall-detail]"
    );

    if(detail){
      detail.textContent=
        `${window.PCCI18n.t("No s'ha pogut actualitzar el progrés")}: ${error.message}`;
    }

    window.setTimeout(
      ()=>pollAppUninstallProgress(sessionId),
      1500
    );
  }
}

/* Floating lifecycle console: draggable desktop panel */

function makeLifecycleConsoleDraggable(){
  const panel=ensureDiscoverInstallConsole();

  if(panel.dataset.draggableReady==="1")return;
  panel.dataset.draggableReady="1";

  const header=panel.querySelector(
    ".discover-install-console-header"
  );

  if(!header)return;

  header.classList.add("is-draggable");

  let dragging=false;
  let offsetX=0;
  let offsetY=0;

  header.addEventListener("pointerdown",event=>{
    if(event.button!==0)return;

    if(event.target.closest(
      "button,input,label,.discover-install-console-actions"
    )){
      return;
    }

    const rect=panel.getBoundingClientRect();

    panel.style.left=`${rect.left}px`;
    panel.style.top=`${rect.top}px`;
    panel.style.right="auto";
    panel.style.bottom="auto";

    offsetX=event.clientX-rect.left;
    offsetY=event.clientY-rect.top;
    dragging=true;

    header.setPointerCapture(event.pointerId);
    panel.classList.add("is-dragging");
    event.preventDefault();
  });

  header.addEventListener("pointermove",event=>{
    if(!dragging)return;

    const rect=panel.getBoundingClientRect();

    const maxLeft=Math.max(
      0,
      window.innerWidth-rect.width
    );
    const maxTop=Math.max(
      0,
      window.innerHeight-header.offsetHeight
    );

    const left=Math.min(
      maxLeft,
      Math.max(0,event.clientX-offsetX)
    );

    const top=Math.min(
      maxTop,
      Math.max(0,event.clientY-offsetY)
    );

    panel.style.left=`${left}px`;
    panel.style.top=`${top}px`;
  });

  const stopDragging=event=>{
    if(!dragging)return;

    dragging=false;
    panel.classList.remove("is-dragging");

    try{
      header.releasePointerCapture(event.pointerId);
    }catch(_error){}
  };

  header.addEventListener("pointerup",stopDragging);
  header.addEventListener("pointercancel",stopDragging);
}

const _uriesterOpenLifecycleConsole=
  openDiscoverInstallConsole;

openDiscoverInstallConsole=function(){
  _uriesterOpenLifecycleConsole();
  makeLifecycleConsoleDraggable();
};

const _uriesterShowInstallProgress=
  showDiscoverInstallProgress;

showDiscoverInstallProgress=function(session){
  setLifecycleConsoleTitle(window.PCCI18n.t("Consola d'instal·lació"));

  _uriesterShowInstallProgress(session);

  setLifecycleConsoleTitle(window.PCCI18n.t("Consola d'instal·lació"));
  makeLifecycleConsoleDraggable();
};

// Display the revision baked into the running image, never the remote branch tip.
fetch("/api/health",{cache:"no-store"}).then(r=>r.json()).then(h=>{const el=document.querySelector(".ui-build");if(el){const known=/^[a-f0-9]{40}$/.test(h.source_commit||"");el.textContent+=" · "+(known?h.source_commit.slice(0,12):"Commit no identificat");el.title=known?h.source_commit:"La imatge no conté la revisió de construcció";}}).catch(()=>{});

async function renderSshSettings(storage=false){
 const root=document.getElementById(storage?"storageConnections":"sshSettings"); if(!root)return;
 const api=async(path,body)=>{const response=await fetch("/api/security/ssh"+path,body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{cache:"no-store"});if(!response.ok)throw Error("Error HTTP "+response.status);return response.json();};
 try{
 const data=await api("");
 root.innerHTML=`<div class="settings-list"><h2>${storage?window.PCCI18n.t("Emmagatzematge extern"):window.PCCI18n.t("Seguretat / SSH")}</h2><p>${storage?window.PCCI18n.t("Integració opcional de servidors d’emmagatzematge. Actualment compatible amb TrueNAS."):window.PCCI18n.t("Gestiona les identitats i els accessos als servidors des d’un únic lloc.")}</p><h3>${esc(window.PCCI18n.t("Connexions"))}</h3>${data.connections.filter(x=>!storage||x.module==="TrueNAS / Discos").length?data.connections.filter(x=>!storage||x.module==="TrueNAS / Discos").map(x=>`<div class="settings-row"><div><strong>${esc(x.host||"")}</strong><p>${esc(x.user||"")} · ${esc(x.ref||window.PCCI18n.t("Identitat antiga"))}</p></div><span>${esc(x.module)}</span></div>`).join(""):`<p>${esc(window.PCCI18n.t("No hi ha connexions SSH registrades a l'inventari central."))}</p>`}<h3>${esc(window.PCCI18n.t("Identitats SSH"))}</h3>${data.identities.length?data.identities.map(x=>`<div class="settings-row"><strong>${esc(x.label||x.ref)}</strong><span>${esc(x.fingerprint||"SSH")}</span></div>`).join(""):`<p>${esc(window.PCCI18n.t("No hi ha identitats SSH reutilitzables registrades."))}</p>`}<div class="setup-actions">${storage?`<button class="action-btn" id="sshTrueNAS">${esc(window.PCCI18n.t("Afegir o configurar emmagatzematge extern"))}</button>`:`<button class="action-btn" id="sshOpen">${esc(window.PCCI18n.t("Configurar accés a Proxmox"))}</button>`}</div><div id="sshWizard" hidden><div class="setup-method"><h3 id="sshTitle">${esc(window.PCCI18n.t("Accés a Proxmox"))}</h3><div class="setup-form"><label>${esc(window.PCCI18n.t("Host"))}<input id="sshHost" value="${esc(data.proxmox_host||"")}"></label><label>${esc(window.PCCI18n.t("Usuari"))}<input id="sshUser" value="root"></label><label class="setup-wide">${esc(window.PCCI18n.t("Identitat"))}<select id="sshIdentity"><option value="">${esc(window.PCCI18n.t("Selecciona una identitat"))}</option>${data.identities.map(x=>`<option value="${esc(x.ref)}">${esc(x.label||x.ref)}</option>`).join("")}</select></label></div><div class="setup-actions"><label>${esc(window.PCCI18n.t("Nom de la identitat"))}<input id="sshLabel" maxlength="100"></label><button class="action-btn" id="sshImport">${esc(window.PCCI18n.t("Importar clau"))}</button><input type="file" id="sshFile" hidden><button class="action-btn" id="sshGenerate">${esc(window.PCCI18n.t("Nova identitat"))}</button><button class="action-btn" id="sshNext">${esc(window.PCCI18n.t("Continuar"))}</button></div><div id="sshStep2" hidden><h3>${esc(window.PCCI18n.t("Autorització i verificació"))}</h3><p id="sshConsoleTarget"></p><p>${esc(window.PCCI18n.t("Executa les instruccions a la consola del servidor amb l’usuari indicat. Compara el fingerprint retornat amb el detectat per PCC."))}</p><div class="setup-form"><label class="setup-wide">${esc(window.PCCI18n.t("Instruccions per a la consola del servidor"))}<textarea id="sshPublic" readonly rows="3" style="width:100%;background:transparent;color:inherit;border:1px solid #334155;border-radius:6px;padding:8px"></textarea></label></div><div class="setup-actions"><button class="action-btn" id="sshCopy">${esc(window.PCCI18n.t("Copiar instruccions"))}</button></div><div class="setup-form"><label class="setup-wide">${esc(window.PCCI18n.t("Fingerprint detectat"))} <strong id="sshFingerprint"></strong></label><label class="setup-wide">${esc(window.PCCI18n.t("Enganxa el fingerprint SHA256 retornat per la consola del servidor"))}<textarea id="sshHostKey" rows="2" style="width:100%;background:transparent;color:inherit;border:1px solid #334155;border-radius:6px;padding:8px"></textarea></label></div><div class="setup-actions"><button class="action-btn" id="sshVerify">${esc(window.PCCI18n.t("Verificar i desar"))}</button></div></div><p class="setup-feedback" id="sshResult"></p><button class="mini-btn" id="sshClose" data-i18n="Tancar">Tancar</button></div></div></div>`;
 const el=id=>root.querySelector("#"+id);
 let prepared=null,target="proxmox";
 const payload=()=>({target,host:el("sshHost").value,user:el("sshUser").value,ref:el("sshIdentity").value});
 const update=()=>{prepared=null;el("sshStep2").hidden=true;el("sshHostKey").value="";};
 el("sshIdentity").onchange=update;el("sshHost").oninput=update;el("sshUser").oninput=update;
 if(el("sshOpen"))el("sshOpen").onclick=()=>{target="proxmox";el("sshTitle").textContent=window.PCCI18n.t("Accés a Proxmox");el("sshHost").value=data.proxmox_host||"";el("sshUser").value="root";update();el("sshWizard").hidden=false;};
 if(el("sshTrueNAS"))el("sshTrueNAS").onclick=()=>{target="truenas";el("sshTitle").textContent=window.PCCI18n.t("Emmagatzematge extern · TrueNAS");const existing=data.connections.find(x=>x.module==="TrueNAS / Discos");el("sshHost").value=existing?.host||"";el("sshUser").value=existing?.user||"";el("sshIdentity").value=existing?.ref||"";update();el("sshWizard").hidden=false;};
 el("sshClose").onclick=()=>{el("sshWizard").hidden=true;};
 el("sshNext").onclick=async()=>{if(!el("sshIdentity").value){el("sshResult").textContent=window.PCCI18n.t("Selecciona o genera una identitat.");return;}try{const selected=payload();const reuse=await api("/reuse",selected);if(!reuse.ok)throw Error(reuse.error);if(reuse.reused){el("sshResult").textContent=window.PCCI18n.t("Connexió existent verificada i reutilitzada.");return;}const x=await api("/prepare",selected);if(!x.ok)throw Error(x.error);if(JSON.stringify(selected)!==JSON.stringify(payload()))return;prepared=x;el("sshPublic").value=x.command;el("sshConsoleTarget").textContent=window.PCCI18n.t("Executa la comanda a {host} amb l’usuari {user} (no a la consola d’un altre servidor).",{host:selected.host,user:selected.user});el("sshFingerprint").textContent=x.fingerprint;el("sshStep2").hidden=false;el("sshResult").textContent="";}catch(e){el("sshResult").textContent=pccDisplayMessage(e.message);}};
 el("sshGenerate").onclick=async()=>{try{const x=await api("/identity",{label:el("sshLabel").value});data.identities.push(x);el("sshIdentity").add(new Option(x.label,x.ref));el("sshIdentity").value=x.ref;update();}catch(e){el("sshResult").textContent=pccDisplayMessage(e.message);}};
 el("sshImport").onclick=()=>{if(location.protocol!=="https:"){el("sshResult").textContent=window.PCCI18n.t("La importació de claus privades requereix HTTPS.");return;}el("sshFile").click();};
 el("sshFile").onchange=async()=>{try{const file=el("sshFile").files[0];if(!file)return;if(file.size>65536)throw Error(window.PCCI18n.t("Fitxer massa gran"));const x=await api("/import",{label:el("sshLabel").value,private_key:await file.text()});if(!x.ok)throw Error(x.error);if(!Array.from(el("sshIdentity").options).some(o=>o.value===x.ref))el("sshIdentity").add(new Option(x.label,x.ref));el("sshIdentity").value=x.ref;update();el("sshResult").textContent=x.reused?window.PCCI18n.t("Identitat existent reutilitzada."):window.PCCI18n.t("Identitat importada.");}catch(e){el("sshResult").textContent=pccDisplayMessage(e.message);}finally{el("sshFile").value="";}};
 el("sshCopy").onclick=async()=>{if(!prepared)return;if(navigator.clipboard&&window.isSecureContext){await navigator.clipboard.writeText(prepared.command);}else{el("sshPublic").select();document.execCommand("copy");}};
 el("sshVerify").onclick=async()=>{try{if(!prepared)throw Error(window.PCCI18n.t("Primer detecta el servidor."));const fingerprint=el("sshHostKey").value.match(/SHA256:[A-Za-z0-9+/]+/)?.[0];if(fingerprint!==prepared.fingerprint)throw Error(window.PCCI18n.t("El fingerprint no coincideix."));const x=await api("/network",{...payload(),host_key_records:prepared.record,confirmed_fingerprint:fingerprint});el("sshResult").textContent=x.ok?window.PCCI18n.t("Connexió verificada i desada."):pccDisplayMessage(x.error);}catch(e){el("sshResult").textContent=pccDisplayMessage(e.message);}};
 }catch(e){root.textContent=pccDisplayMessage(e.message);}
}


let backupsView="summary", backupsData=null, backupsUpdated=null, backupsRequest=0;
let backupsFilter="all", backupsLimit=15;
async function loadBackups(){
  const request=++backupsRequest;
  setHead(window.PCCI18n.t("Backups"),window.PCCI18n.t("Protecció de dades · Només lectura"));
  if(backupsData)renderBackups();
  else document.getElementById("content").innerHTML='<div class="card">'+storageEsc(window.PCCI18n.t("Consultant backups…"))+'</div>';
  try{
    const response=await pageRead("/api/backups",{cache:"no-store"});
    if(!response.ok)throw Error("HTTP "+response.status);
    const data=await response.json();
    if(currentPage!=="backups"||request!==backupsRequest)return;
    backupsData=data;backupsUpdated=new Date();renderBackups();
  }catch(error){
    if(currentPage!=="backups"||request!==backupsRequest)return;
    document.getElementById("content").innerHTML='<div class="card">'+storageEsc(window.PCCI18n.t("No s’han pogut consultar els backups."))+' <button class="action-btn" id="backupRetry" data-i18n="Actualitzar">Actualitzar</button></div>';
    document.getElementById("backupRetry").onclick=loadBackups;
  }
}
function renderBackups(){
  const d=backupsData,e=storageEsc;
  const date=v=>v?new Date(Number(v)*1000).toLocaleString():"—";
  const table=(title,headers,rows,empty=window.PCCI18n.t("Cap element detectat."))=>`<section class="card" style="margin-bottom:12px;overflow:auto"><h3>${e(title)}</h3><table style="width:100%;text-align:left"><thead><tr>${headers.map(x=>`<th style="padding:8px">${e(x)}</th>`).join("")}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(x=>`<td style="padding:8px;border-top:1px solid rgba(130,150,180,.15)">${e(x??"—")}</td>`).join("")}</tr>`).join("")}</tbody></table>${rows.length?"":"<p>"+e(empty)+"</p>"}</section>`;
  const retention=x=>{
    const v=x["prune-backups"];
    if(!v)return x.maxfiles?window.PCCI18n.t("Últimes")+" "+x.maxfiles:window.PCCI18n.t("Per defecte");
    const labels={"keep-last":window.PCCI18n.t("Últimes"),"keep-hourly":window.PCCI18n.t("Horàries"),"keep-daily":window.PCCI18n.t("Diàries"),"keep-weekly":window.PCCI18n.t("Setmanals"),"keep-monthly":window.PCCI18n.t("Mensuals"),"keep-yearly":window.PCCI18n.t("Anuals"),"keep-all":window.PCCI18n.t("Totes")};
    const entries=typeof v==="object"?Object.entries(v):String(v).split(",").map(s=>s.split("="));
    return entries.map(([k,n])=>(labels[k]||k)+": "+n).join(" · ");
  };
  const names=Object.fromEntries(d.coverage.map(x=>[x.vmid,x.name]));
  const resource=id=>[id,names[id]].filter(Boolean).join(" · ")||"—";
  const taskRows=rows=>rows.map(x=>[resource(x.id),date(x.starttime),date(x.endtime),x.status||window.PCCI18n.t("En curs / desconegut")]);
  const scheduled=d.coverage.filter(x=>x.coverage==="Programat").length;
  const completed=d.tasks.filter(x=>x.endtime);
  const latest=completed[0];
  const metrics=[[window.PCCI18n.t("Programats"),scheduled+" / "+d.coverage.length,"VM / CT"],[window.PCCI18n.t("Jobs actius"),d.jobs.filter(x=>String(x.enabled??1)!=="0").length,"Proxmox"],[window.PCCI18n.t("Última execució"),latest?.status||"—",latest?resource(latest.id)+" · "+date(latest.endtime):window.PCCI18n.t("Sense historial")],[window.PCCI18n.t("Destinacions"),d.storages.length,window.PCCI18n.t("Storage de backup")],...(d.external?.configured?[[window.PCCI18n.t("Tasques externes"),Object.values(d.external.tasks||{}).flat().length,Object.keys(d.external.errors||{}).length?window.PCCI18n.t("Consulta parcial"):window.PCCI18n.t("Emmagatzematge extern")]]:[])];
  const tabs=[["summary",window.PCCI18n.t("Resum")],["schedule",window.PCCI18n.t("Programació")],["coverage",window.PCCI18n.t("Cobertura")],["history",window.PCCI18n.t("Historial")],["storage",window.PCCI18n.t("Storage")],...(d.external?.configured?[["external",window.PCCI18n.t("Emmagatzematge extern")]]:[])];
  let body="";
  if(backupsView==="summary"){
    body=`<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:12px">${metrics.map(([label,value,detail])=>`<div class="card"><small>${e(label)}</small><h2>${e(value)}</h2><small>${e(detail)}</small></div>`).join("")}</div>`+table(window.PCCI18n.t("Últimes execucions"),[window.PCCI18n.t("Recurs"),window.PCCI18n.t("Inici"),window.PCCI18n.t("Fi"),window.PCCI18n.t("Resultat")],taskRows(d.tasks.slice(0,5)))+ '<p>'+e(window.PCCI18n.t("La cobertura reflecteix la programació Proxmox detectada, no una garantia de recuperació."))+'</p>';
  }else if(backupsView==="schedule"){
    body=table(window.PCCI18n.t("Backups programats"),[window.PCCI18n.t("Recursos"),window.PCCI18n.t("Horari"),window.PCCI18n.t("Destinació"),window.PCCI18n.t("Retenció"),window.PCCI18n.t("Estat")],d.jobs.map(x=>[String(x.all)==="1"?window.PCCI18n.t("Tots · exclou")+" "+(x.exclude||"—"):x.pool?"Pool "+x.pool:String(x.vmid||"").split(/[ ,;]+/).map(resource).join(", "),x.schedule||x.starttime||"—",x.storage,retention(x),String(x.enabled??1)==="0"?window.PCCI18n.t("Desactivat"):window.PCCI18n.t("Actiu")]));
  }else if(backupsView==="coverage"){
    body=table(window.PCCI18n.t("Cobertura VM / CT"),[window.PCCI18n.t("Recurs"),window.PCCI18n.t("Node"),window.PCCI18n.t("Programació"),window.PCCI18n.t("Última còpia visible"),window.PCCI18n.t("Última execució OK")],d.coverage.map(x=>[resource(x.vmid),x.node,window.PCCI18n.t(x.coverage),date(x.latest),date(d.tasks.find(t=>String(t.id)===String(x.vmid)&&t.status==="OK")?.endtime)]));
  }else if(backupsView==="external"){
    const ext=d.external||{}, labels={snapshots:window.PCCI18n.t("Snapshots periòdics"),replications:window.PCCI18n.t("Replicacions"),cloud:"Cloud Sync",rsync:"Rsync"};
    body=Object.entries(labels).map(([kind,label])=>table(label,[window.PCCI18n.t("Tasca"),window.PCCI18n.t("Origen"),window.PCCI18n.t("Destinació"),window.PCCI18n.t("Horari (cron)"),window.PCCI18n.t("Retenció"),window.PCCI18n.t("Estat"),window.PCCI18n.t("Últim estat informat")],(ext.tasks?.[kind]||[]).map(x=>[x.name||x.id,x.source,x.target,x.automatic===false?window.PCCI18n.t("Manual"):x.schedule||"—",x.lifetime.trim()||"—",x.enabled?window.PCCI18n.t("Actiu"):window.PCCI18n.t("Desactivat"),x.state||"—"]),ext.errors?.[kind]||ext.errors?.connection||window.PCCI18n.t("Cap tasca detectada."))).join("")+'<p>'+e(window.PCCI18n.t("Les tasques configurades no acrediten per si soles l’existència de còpies recuperables."))+'</p>';
  }else if(backupsView==="history"){
    const rows=d.tasks.filter(x=>backupsFilter==="all"|| (backupsFilter==="errors"?x.endtime&&x.status!=="OK":String(x.id)===backupsFilter));
    body=`<div style="display:flex;gap:12px;align-items:center;margin-bottom:12px"><select id="backupFilter"><option value="all">${e(window.PCCI18n.t("Tots els recursos"))}</option><option value="errors">${e(window.PCCI18n.t("Només errors"))}</option>${d.coverage.map(x=>`<option value="${e(x.vmid)}">${e(resource(x.vmid))}</option>`).join("")}</select><small>${Math.min(rows.length,backupsLimit)} de ${rows.length} ${e(window.PCCI18n.t("execucions consultades"))}</small></div>`+table(window.PCCI18n.t("Historial"),[window.PCCI18n.t("Recurs"),window.PCCI18n.t("Inici"),window.PCCI18n.t("Fi"),window.PCCI18n.t("Resultat")],taskRows(rows.slice(0,backupsLimit)))+(rows.length>backupsLimit?'<button class="action-btn" id="backupMore">'+e(window.PCCI18n.t("Mostrar més"))+'</button>':"");
  }else{
    body=table(window.PCCI18n.t("Destinacions"),[window.PCCI18n.t("Storage"),window.PCCI18n.t("Node"),window.PCCI18n.t("Ocupat"),window.PCCI18n.t("Capacitat"),window.PCCI18n.t("Estat")],d.storages.map(x=>[x.storage,x.node,storageBytes(x.used),storageBytes(x.total),x.active?window.PCCI18n.t("Actiu"):window.PCCI18n.t("No disponible")]))+table(window.PCCI18n.t("Replicacions Proxmox"),["ID",window.PCCI18n.t("Destinació"),window.PCCI18n.t("Horari"),window.PCCI18n.t("Estat")],d.replication.map(x=>[x.id,x.target,x.schedule||"—",x.disable?window.PCCI18n.t("Desactivat"):window.PCCI18n.t("Configurat")]),d.errors.Replicacions?window.PCCI18n.t("Consulta no disponible."):window.PCCI18n.t("Cap replicació detectada."))+'<p>'+e(window.PCCI18n.t("Inventari de còpies externes i còpies lògiques: descoberta pendent."))+'</p>';
  }
  document.getElementById("content").innerHTML=`<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px"><div style="display:flex;gap:4px;flex-wrap:wrap">${tabs.map(([id,label])=>`<button class="action-btn ${id===backupsView?"active":""}" style="${id===backupsView?"background:#334155":""}" data-backup-view="${id}">${label}</button>`).join("")}</div><div style="display:flex;gap:12px;align-items:center"><small>${e(window.PCCI18n.t("Actualitzat"))}: ${e(backupsUpdated.toLocaleTimeString())}</small><button class="action-btn" id="backupRefresh">↻ ${e(window.PCCI18n.t("Actualitzar"))}</button></div></div><div style="max-height:calc(100dvh - 245px);overflow:auto;padding-bottom:12px">${Object.keys(d.errors).length?'<p style="color:#f59e0b">'+e(window.PCCI18n.t("Consulta parcial"))+': '+e(Object.keys(d.errors).join(", "))+'</p>':""}${body}</div>`;
  document.querySelectorAll("[data-backup-view]").forEach(b=>b.onclick=()=>{backupsView=b.dataset.backupView;renderBackups();});
  document.getElementById("backupRefresh").onclick=()=>{pageReadCache.delete("/api/backups");loadBackups();};
  const filter=document.getElementById("backupFilter");
  if(filter){filter.value=backupsFilter;filter.onchange=()=>{backupsFilter=filter.value;backupsLimit=15;renderBackups();};}
  const more=document.getElementById("backupMore");if(more)more.onclick=()=>{backupsLimit+=15;renderBackups();};
}
