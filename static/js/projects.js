/* Projects delivery cockpit: restricted T01 actions via PCC backend. */
(function () {
  "use strict";
  const t=(key,params)=>window.PCCI18n.t(key,params);
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const sha = v => v ? '<code title="'+esc(v)+'">'+esc(v.slice(0,10))+'</code>' : '<span class="pj-muted">'+esc(t("Sense dades"))+'</span>';
  const css = `
  .pj-root{width:100%;max-width:none;margin:0;display:grid;gap:12px;color:var(--text,#e5e7eb)}
  .pj-workspace{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(330px,1fr);gap:14px;min-height:460px}
  .pj-table-wrap{overflow:auto;min-width:0;border:1px solid var(--border,#334155);border-radius:12px}
  .pj-table{border-collapse:collapse;width:100%;text-align:left;font-size:13px}
  .pj-table th,.pj-table td{padding:13px 11px;border-bottom:1px solid var(--border,#334155);white-space:nowrap}
  .pj-table th{font-size:11px;color:#94a3b8;letter-spacing:.05em;background:#162235}
  .pj-table tr[data-id]{cursor:pointer}.pj-table tr[data-id]:hover{background:#1d2d45}.pj-table tr.selected{background:#203451}
  .pj-side{border:1px solid var(--border,#334155);border-radius:12px;padding:18px;min-width:0;align-self:start;display:grid;gap:14px}
  .pj-side .pj-flow{grid-template-columns:1fr;gap:4px}.pj-side .pj-arrow{transform:rotate(90deg);font-size:15px}
  .pj-side .pj-node{min-height:0;padding:11px}.pj-side .pj-details dl{grid-template-columns:1fr;gap:3px}.pj-side .pj-details dt{margin-top:8px}
  .pj-hero,.pj-card{border:1px solid var(--border,#334155);background:var(--surface,#101827);border-radius:16px;padding:22px}
  .pj-hero{display:flex;justify-content:space-between;gap:16px;align-items:center;flex-wrap:wrap}
  .pj-title{font-size:22px;font-weight:750;margin:0 0 7px}.pj-muted{color:var(--text-muted,#94a3b8);font-size:13px}
  .pj-stats{display:flex;gap:12px;flex-wrap:wrap}.pj-stat{min-width:110px;padding:12px 16px;border:1px solid var(--border,#334155);border-radius:12px;text-align:center}
  .pj-stat strong{display:block;font-size:24px}.pj-stat span{font-size:12px;color:var(--text-muted,#94a3b8)}
  .pj-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
  .pj-filter{display:flex;gap:8px;flex-wrap:wrap}.pj-filter button{background:transparent;border:1px solid var(--border,#334155);color:inherit;border-radius:20px;padding:7px 14px;cursor:pointer}
  .pj-filter button[aria-pressed=true]{background:#2563eb;border-color:#2563eb;color:white}
  .pj-card{display:grid;gap:12px;border:0;padding:0;background:transparent}.pj-card-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
  .pj-name{font-weight:750;font-size:18px;overflow-wrap:anywhere}.pj-pill{font-size:12px;font-weight:700;border-radius:20px;padding:6px 11px;background:#334155;color:#e2e8f0}
  .pj-pill.warn{background:#78350f;color:#fde68a}.pj-pill.good{background:#064e3b;color:#a7f3d0}.pj-pill.unknown{background:#334155;color:#cbd5e1}
  .pj-flow{display:grid;grid-template-columns:minmax(0,1fr) 24px minmax(0,1fr) 24px minmax(0,1fr);gap:8px;align-items:center}
  .pj-node{border:1px solid var(--border,#334155);background:rgba(148,163,184,.05);border-radius:12px;padding:14px;min-width:0;min-height:114px}
  .pj-node.active{border-color:#d97706}.pj-node.good{border-color:#059669}.pj-node h4{margin:0 0 9px;font-size:12px;letter-spacing:.09em;color:#94a3b8}
  .pj-node strong{display:block;font-size:14px;margin-bottom:8px}.pj-node code{font-size:12px;overflow-wrap:anywhere}.pj-arrow{text-align:center;color:#64748b;font-size:23px}
  .pj-actions{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding-top:12px;border-top:1px solid var(--border,#334155)}
  .pj-table button{border:1px solid var(--border,#334155);background:#1e293b;color:#94a3b8;padding:7px 9px;border-radius:8px}
  .pj-actions button{border:1px solid var(--border,#334155);border-radius:9px;padding:9px 14px;background:#1e293b;color:#cbd5e1;cursor:pointer}
  .pj-actions button:disabled,.pj-table button:disabled{opacity:.5;cursor:not-allowed}
  .pj-actions button:not(:disabled):hover,.pj-table button:not(:disabled):hover{background:#2563eb;color:#fff}
  .pj-dialog{border:1px solid #475569;border-radius:16px;background:#101827;color:#e5e7eb;padding:24px;max-width:520px}.pj-dialog::backdrop{background:#000a}.pj-dialog button{padding:10px;margin:8px;border-radius:8px}\n  .pj-result{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;max-height:250px;overflow:auto}
  .pj-details summary{cursor:pointer;color:#93c5fd;font-size:13px}.pj-details dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:7px 14px;font-size:13px}
  .pj-details dt{color:#94a3b8}.pj-details dd{margin:0;overflow-wrap:anywhere}
  .pj-notice{display:flex;align-items:center;gap:10px;min-width:0;max-width:65%;padding:6px 10px;border:1px solid #365273;border-radius:8px;color:#cbd5e1;background:#17273c;font-size:11px;line-height:1.35}.pj-notice.success{border-color:#17634f;color:#a7f3d0;background:#10332d}.pj-notice.error{border-color:#92400e;color:#fcd34d;background:#35261b}.pj-notice strong{font-size:11px}.pj-notice .pj-result{display:none}.pj-notice button{background:transparent;border:0;color:inherit;cursor:pointer;font-size:15px;line-height:1;margin-left:auto}.pj-toolbar{min-height:30px}.pj-toolbar-status{display:flex;align-items:center;justify-content:flex-end;gap:8px;min-width:0;flex-wrap:wrap}
  /* Fit Projects into the available workspace, like Apps/Containers. */
  .pj-root{height:100%;min-height:0;grid-template-rows:auto auto minmax(0,1fr) auto;gap:10px}
  .pj-hero{padding:12px 16px;border-radius:12px}
  .pj-hero .pj-title{font-size:17px;margin:0 0 3px}
  .pj-stat{min-width:86px;padding:7px 10px}
  .pj-stat strong{font-size:19px}
  .pj-workspace{min-height:0;height:100%;overflow:hidden;grid-template-columns:minmax(0,1.7fr) minmax(340px,1fr);gap:10px}
  .pj-table-wrap{min-height:0;overflow:auto}
  .pj-table th,.pj-table td{padding:9px 8px}
  .pj-side{height:100%;min-height:0;overflow:auto;align-self:stretch;padding:12px;gap:9px}
  .pj-side .pj-card{gap:9px}
  .pj-side .pj-flow{gap:2px}
  .pj-side .pj-node{padding:8px;min-height:0}
  .pj-side .pj-node h4{margin-bottom:4px}
  .pj-side .pj-node strong{margin-bottom:4px}
  .pj-side .pj-details dl{display:grid;grid-template-columns:minmax(95px,auto) minmax(0,1fr);gap:5px 9px}
  .pj-side .pj-details dt{margin-top:0}
  .pj-side .pj-details dd{min-width:0}
  .pj-side .pj-actions{padding-top:8px}
  #content:has(> .pj-root){height:100%;min-height:0;overflow:hidden}
  /* Delivery board — understated operational UI, no decorative chevrons. */
  .pj-board{width:100%;border-collapse:collapse;table-layout:fixed}
  .pj-board thead th{position:sticky;top:0;z-index:2;text-align:left;padding:15px 16px;background:#142238;border-bottom:1px solid #304158;color:#9fb1c9;font-size:10px;font-weight:750;letter-spacing:.09em}
  .pj-board thead th:first-child{width:28%}
  .pj-board thead th:nth-child(2){width:22%}
  .pj-board thead th:nth-child(3){width:27%}
  .pj-board tbody td{padding:14px 16px;border-bottom:1px solid #24364b;vertical-align:middle;height:74px}
  .pj-board tbody tr{cursor:pointer;transition:background .12s ease}
  .pj-board tbody tr:hover{background:#192a40}
  .pj-board tbody tr.selected{background:#1c304b;box-shadow:inset 3px 0 #60a5fa}
  .pj-board-name{font-size:13px;font-weight:750;line-height:1.4;overflow-wrap:anywhere}
  .pj-board-meta{font-size:10px;color:#8298b3;margin-top:4px}
  .pj-env{display:flex;flex-direction:column;align-items:flex-start;gap:5px;min-width:0}
  .pj-env-top{display:flex;align-items:center;gap:7px;min-width:0;font-size:12px;font-weight:650}
  .pj-env-sub{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11px;color:#a7b8ce}
  .pj-env-dot{width:7px;height:7px;flex:none;border-radius:50%;background:#64748b}
  .pj-env-dot.good{background:#34d399;box-shadow:0 0 0 3px rgba(52,211,153,.09)}
  .pj-env-dot.warn{background:#fbbf24;box-shadow:0 0 0 3px rgba(251,191,36,.09)}
  .pj-env-dot.info{background:#60a5fa;box-shadow:0 0 0 3px rgba(96,165,250,.09)}
  .pj-env-muted{color:#8298b3}
  .pj-board-action{background:#2563eb;border:1px solid #3b82f6;border-radius:7px;padding:7px 10px;color:white;font-size:11px;font-weight:700;cursor:pointer;white-space:nowrap}
  .pj-board-action:hover{background:#1d4ed8}
  .pj-board-action:disabled{opacity:.5;cursor:wait}
  .pj-board-arrow{font-size:17px;color:#57718e;margin-left:auto}
  .pj-board th:last-child{width:23%}
  .pj-side{border-color:#30445e;background:#101c2d;border-radius:12px}
  .pj-hero{background:#111e30}
  .pj-side .pj-flow{gap:5px}
  .pj-side .pj-node{border-radius:9px}
  @media(max-width:1100px){.pj-board thead th,.pj-board tbody td{padding-left:10px;padding-right:10px}.pj-board-name{font-size:12px}}
  @media(max-width:950px){.pj-root{height:auto;min-height:0;display:grid;grid-template-rows:auto auto auto auto}.pj-workspace{height:auto;overflow:visible}.pj-side{height:auto;max-height:60vh}}
  @media(max-width:950px){.pj-workspace{grid-template-columns:1fr}}
  @media(max-width:760px){.pj-flow{grid-template-columns:1fr}.pj-arrow{transform:rotate(90deg)}.pj-node{min-height:0}.pj-hero{align-items:stretch}}
  `;
  if (!document.getElementById("pj-style")) {
    const style=document.createElement("style");style.id="pj-style";style.textContent=css;document.head.appendChild(style);
  }
  let filter="all", last=null, selected=null, busy=false, result=null, polling=null, fetching=false, successSeenAt=null;
  const DEFAULT_POLL_MS=10000;
  let nextPollMs=DEFAULT_POLL_MS;
  const pollDelay=value=>Number.isInteger(value)&&value>=1000&&value<=60000?value:DEFAULT_POLL_MS;
  function schedulePoll(){
    if(polling) clearTimeout(polling);
    polling=null;
    if(currentPage!=="projects") return;
    polling=setTimeout(()=>{polling=null;refreshProjects();},nextPollMs);
  }
  const pendingKey="pcc-projects-pending-action";
  // A newer QA commit supersedes approval of a previously deployed revision.
  const newerQa=p=>/^[0-9a-f]{40}$/.test(p.qa_commit||"") &&
    p.qa_commit!==p.deployed_commit;
  const permittedActions=p=>{
    const actions=Array.isArray(p.available_actions)?p.available_actions:[];
    if(newerQa(p)) return actions.includes("deploy")?["deploy"]:[];
    return actions.filter(a=>a==="deploy"||a==="approve");
  };
  const actionButtons=p=>permittedActions(p).map(a=>
    '<button type="button" data-pj-action="'+a+'" data-pj-project="'+esc(p.id)+'" '+(busy?"disabled":"")+'>'+(a==="approve"?t("Aprovar T01"):t("Desplegar a T01"))+'</button>'
  ).join(" ");
  function boardCells(p) {
    const actions=permittedActions(p);
    const canDeploy=actions.includes("deploy");
    const canApprove=actions.includes("approve");
    const deployed=!!p.deployed_commit;
    const validated=deployed&&p.validated_commit===p.deployed_commit;
    const state=newerQa(p)?t("Nova QA pendent de desplegar"):validated?t("Validat a T01"):deployed?t("Desplegat · pendent de validar"):t("Sense desplegament verificat");
    const dot=newerQa(p)?"warn":validated?"good":deployed?"warn":"";
    const t01='<div class="pj-env"><div class="pj-env-top"><span class="pj-env-dot '+dot+'"></span>'+esc(state)+'</div>'+
      '<div class="pj-env-sub">'+(deployed?esc(p.deployed_commit.slice(0,10)):"—")+'</div></div>';
    const p01='<div class="pj-env"><div class="pj-env-top"><span class="pj-env-dot"></span><span class="pj-env-muted">'+esc(t("Promoció no configurada"))+'</span></div>'+
      '<div class="pj-board-meta">'+esc(t("Promoció T01 → P01 no implementada · estat productiu no verificat"))+'</div></div>';
    const action=canDeploy
      ?'<button type="button" class="pj-board-action" data-pj-action="deploy" data-pj-project="'+esc(p.id)+'" '+(busy?"disabled":"")+'>'+esc(t("Desplegar a T01"))+'</button>'
      :canApprove
      ?'<button type="button" class="pj-board-action" data-pj-action="approve" data-pj-project="'+esc(p.id)+'" '+(busy?"disabled":"")+'>'+esc(t("Aprovar T01"))+'</button>'
      :'<span class="pj-board-arrow" aria-hidden="true">›</span>';
    return '<td>'+t01+'</td><td>'+p01+'</td><td>'+action+'</td>';
  }
  const pill=(text,type)=>'<span class="pj-pill '+type+'">'+esc(text)+'</span>';
  function status(p) {
    if (p.manifest==="invalid") return {label:t("Manifest invàlid"),type:"warn",next:t("Revisar manifest"),rank:0};
    if (!p.deployed_commit) return {label:t("Pendent de desplegar"),type:"warn",next:p.prepared_commit?t("Desplegar a T01"):t("Preparar a T01"),rank:1};
    if (p.prepared_commit && p.prepared_commit!==p.deployed_commit) return {label:t("Preparat, no desplegat"),type:"warn",next:t("Desplegar a T01"),rank:1};
    if (p.validated_commit!==p.deployed_commit) return {label:t("Validació pendent"),type:"warn",next:t("Validar T01"),rank:2};
    return {label:t("T01 validat"),type:"good",next:t("Consultar promoció"),rank:3};
  }
  function projectCard(p) {
    const s=status(p), valid=p.validated_commit===p.deployed_commit&&!!p.deployed_commit;
    return '<article class="pj-card" data-project="'+esc(p.id)+'">'+
      '<div class="pj-card-head"><div><div class="pj-name">'+esc(p.id)+'</div><div class="pj-muted">'+esc(t("Manifest: "))+esc(t(p.manifest||"desconegut"))+'</div></div></div>'+
      '<div class="pj-flow">'+
      '<div class="pj-node '+(p.qa_commit&&p.qa_commit===p.deployed_commit?'good':p.qa_commit?'active':'')+'"><h4>① REPO · QA / MAIN</h4><strong>'+esc(!p.qa_commit?'QA no informat':p.qa_commit===p.deployed_commit?'QA desplegat a T01':'QA pendent de desplegar')+'</strong><div>'+esc(t("QA observat: "))+sha(p.qa_commit)+'</div><div class="pj-muted">'+esc(t("Últim push Forgejo/qa observat · no verificació remota en temps real"))+'</div></div>'+
      '<div class="pj-arrow" aria-hidden="true">→</div>'+
      '<div class="pj-node '+(valid?"good":s.type==="warn"?"active":"")+'"><h4>'+esc(t("② T01 · PROVES"))+'</h4><div>Commit: '+sha(p.deployed_commit)+'</div><div class="pj-muted">'+esc(t("Preparat: "))+sha(p.prepared_commit)+'</div></div>'+
      '<div class="pj-arrow" aria-hidden="true">→</div>'+
      '<div class="pj-node"><h4>'+esc(t("③ P01 · PRODUCCIÓ"))+'</h4><strong>'+esc(t("Promoció no configurada"))+'</strong><div class="pj-muted">'+esc(t("Promoció T01 → P01 no implementada · estat productiu no verificat"))+'</div></div>'+
      '</div>'+
      (actionButtons(p)?'<div class="pj-actions"><div>'+actionButtons(p)+'</div></div>':"") +
      '<div class="pj-details"><strong>'+esc(t("Commits i detalls"))+'</strong><dl>'+
      '<dt>'+esc(t("Preparat T01"))+'</dt><dd>'+sha(p.prepared_commit)+'</dd><dt>'+esc(t("Desplegat T01"))+'</dt><dd>'+sha(p.deployed_commit)+'</dd><dt>'+esc(t("Aprovat T01"))+'</dt><dd>'+sha(p.validated_commit)+'</dd><dt>'+esc(t("Manifest"))+'</dt><dd>'+esc(t(p.manifest||"—"))+'</dd></dl></div>'+
      '</article>';
  }
  function paint(data) {
    const projects=(Array.isArray(data.projects)?data.projects:[]).slice().sort((a,b)=>status(a).rank-status(b).rank||a.id.localeCompare(b.id));
    if (!projects.some(p=>p.id===selected)) selected=projects[0]?.id||null;
    const attention=projects.filter(p=>status(p).type==="warn").length;
    const shown=projects.filter(p=>filter==="all"||(filter==="attention"?status(p).type==="warn":status(p).type==="good"));
    const current=projects.find(p=>p.id===selected);
    const rows=shown.map(p=>'<tr tabindex="0" role="button" aria-label="'+esc(t("Detalls de "))+esc(p.id)+'" data-id="'+esc(p.id)+'" class="'+(p.id===selected?"selected":"")+'">'+
      '<td><div class="pj-board-name">'+esc(p.id)+'</div><div class="pj-board-meta">'+(p.qa_commit?'QA '+esc(p.qa_commit.slice(0,10)):'QA no informat')+'</div></td>'+boardCells(p)+'</tr>').join("");
    const root=document.getElementById("content");
    root.innerHTML='<div class="pj-root">'+
      '<div class="pj-hero"><div><h2 class="pj-title">'+esc(t("Centre de lliuraments"))+'</h2><div class="pj-muted">REPO → T01 → P01 · '+esc(data.environment||t("Entorn no indicat"))+'</div></div>'+
      '<div class="pj-stats"><div class="pj-stat"><strong>'+projects.length+'</strong><span>'+esc(t("Projectes"))+'</span></div><div class="pj-stat"><strong>'+attention+'</strong><span>'+esc(t("Requereixen atenció"))+'</span></div><div class="pj-stat"><strong>'+projects.filter(p=>status(p).type==="good").length+'</strong><span>'+esc(t("Aprovats T01"))+'</span></div></div></div>'+
      '<div class="pj-toolbar"><strong>'+esc(t("Projectes"))+'</strong><div class="pj-toolbar-status">'+
      (result?'<div class="pj-notice '+(result.success?"success":busy?"":"error")+'" role="status" aria-live="polite"><strong>'+esc(result.title)+'</strong><button type="button" data-pj-dismiss aria-label=t("Tancar avís")>×</button></div>':busy?'<div class="pj-notice" role="status" aria-live="polite">'+esc(t("Operació en curs a T01…"))+'</div>':"")+
      '<div class="pj-filter" role="group" aria-label=t("Filtrar projectes")>'+
      [['all',t("Tots")],['attention',t("Requereixen atenció")],['ready',t("Validats T01")]].map(([id,label])=>'<button type="button" data-pj-filter="'+id+'" aria-pressed="'+(filter===id)+'">'+esc(t(label))+'</button>').join("")+
      '</div></div></div>'+
      '<div class="pj-workspace"><div class="pj-table-wrap"><table class="pj-board"><thead><tr><th>'+esc(t("PROJECTE"))+'</th><th>'+esc(t("T01 · PROVES"))+'</th><th>'+esc(t("P01 · PRODUCCIÓ"))+'</th><th>'+esc(t("ACCIÓ DISPONIBLE"))+'</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+
      '<aside class="pj-side" aria-label=t("Detall del projecte")>'+(current?projectCard(current):'<p>'+esc(t("Selecciona un projecte"))+'</p>')+'</aside></div>'+
      '<div class="pj-muted">'+esc(t("Accions limitades a T01. REPO i P01 requereixen estat verificat."))+'</div></div>';
    root.querySelector("[data-pj-dismiss]")?.addEventListener("click",()=>{result=null;successSeenAt=null;paint(last);});
    root.querySelectorAll("[data-pj-filter]").forEach(b=>b.addEventListener("click",()=>{filter=b.dataset.pjFilter;paint(last);}));
    root.querySelectorAll("[data-pj-action]").forEach(b=>b.addEventListener("click",e=>{e.stopPropagation();runAction(b.dataset.pjAction,b.dataset.pjProject);}));
    root.querySelectorAll("tr[data-id]").forEach(tr=>{
      const choose=()=>{selected=tr.dataset.id;paint(last);};
      tr.addEventListener("click",choose);
      tr.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();choose();}});
    });
  }
  function confirmProjectAction(verb,project) {
    return new Promise(resolve=>{
      const d=document.createElement("dialog");
      d.className="pj-dialog";
      d.innerHTML='<h3>'+esc(t("Confirmar acció a T01"))+'</h3><p>'+esc(t("Vols "))+esc(verb)+' <strong>'+esc(project)+'</strong>'+esc(t(" a T01?"))+'</p><p>'+esc(t("P01 i producció no es modificaran."))+'</p><button type="button" data-cancel>'+esc(t("Cancel·lar"))+'</button><button type="button" data-confirm>'+esc(t("Confirmar"))+'</button>';
      document.body.appendChild(d);
      let confirmed=false;
      d.querySelector("[data-confirm]").addEventListener("click",()=>{confirmed=true;d.close();});
      d.querySelector("[data-cancel]").addEventListener("click",()=>d.close());
      d.addEventListener("close",()=>{d.remove();resolve(confirmed);},{once:true});
      d.showModal();
    });
  }
  async function refreshProjects() {
    if(fetching || currentPage!=="projects") return;
    fetching=true;
    try {
      const response=await fetch("/api/projects",{headers:{"Accept":"application/json"},cache:"no-store"});
      if(!response.ok) throw new Error("HTTP "+response.status);
      const data=await response.json();
      if(!data.ok || currentPage!=="projects") return;
      const changed=JSON.stringify(last?.projects)!==JSON.stringify(data.projects) || last?.environment!==data.environment;
      last=data;
      nextPollMs=pollDelay(data.next_poll_ms);
      if(result?.success && successSeenAt!==null && Date.now()-successSeenAt>=10000){result=null;successSeenAt=null;}
      if(changed && !busy) paint(last);
      await checkPendingOperation();
    } catch (_) {
      // Temporary network interruption: preserve last known UI and retry.
    } finally {fetching=false;schedulePoll();}
  }
  async function checkPendingOperation() {
    let pending;
    try { pending=JSON.parse(sessionStorage.getItem(pendingKey)||"null"); } catch (_) { sessionStorage.removeItem(pendingKey);return; }
    if(!pending?.operation_id || !/^[0-9a-f]{32}$/.test(pending.operation_id)) return;
    try {
      const response=await fetch("/api/projects/operations/"+pending.operation_id,{headers:{"Accept":"application/json"},cache:"no-store"});
      if(!response.ok) return;
      const operation=await response.json();
      if(!operation.ok || operation.id!==pending.operation_id || operation.project!==pending.project) return;
      if(operation.status==="queued" || operation.status==="running") {
        busy=true;
        result={title:t("Operació {status} · {project}",{status:t(operation.status),project:pending.project}),output:t("O01 està executant l'operació {id}",{id:pending.operation_id})};
      } else {
        sessionStorage.removeItem(pendingKey);
        busy=false;
        const ok=operation.status==="succeeded";
        result={title:(ok?(pending.action==="approve"?t("Aprovació registrada: "):t("Desplegament completat: ")):operation.status==="unknown"?t("Resultat desconegut: "):t("Error: "))+pending.project,
          success:ok,
          output:ok?(pending.action==="approve"?t("O01 ha registrat l’aprovació."):t("O01 ha confirmat el desplegament.")):([operation.result?.stdout,operation.result?.stderr,operation.result?.error].filter(Boolean).join("\\n") || "Estat confirmat per O01: "+operation.status)};
        successSeenAt=ok?Date.now():null;
      }
      if(currentPage==="projects" && last) paint(last);
    } catch (_) { /* O01/PCC may restart; retry next poll */ }
  }
  async function runAction(action,project) {
    const item=last?.projects?.find(p=>p.id===project);
    if(busy || !["deploy","approve"].includes(action) || !item || !Array.isArray(item.available_actions) || !permittedActions(item).includes(action)) return;
    const expectedSha=action==="approve"?item.deployed_commit:null;
    if(action==="approve" && !/^[0-9a-f]{40}$/.test(expectedSha||"")) return;
    if(!(await confirmProjectAction(action==="approve"?t("APROVAR el commit {sha} de",{sha:expectedSha.slice(0,10)}):t("DESPLEGAR"),project))) return;
    busy=true;result={title:t("Sol·licitant {action} · {project}",{action:action==="approve"?t("aprovació"):t("desplegament"),project}),output:t("Esperant confirmació d'O01")};paint(last);
    try {
      const response=await fetch("/api/projects/"+encodeURIComponent(project)+"/"+action,{
        method:"POST",headers:{"Accept":"application/json","Content-Type":"application/json"},body:JSON.stringify(action==="approve"?{expected_sha:expectedSha}:{}),cache:"no-store"
      });
      const data=await response.json();
      if(response.status===202 && data.accepted && /^[0-9a-f]{32}$/.test(data.operation_id)) {
        sessionStorage.setItem(pendingKey,JSON.stringify({action,project,operation_id:data.operation_id}));
        await checkPendingOperation();
      } else {
        result={title:t("No s'ha iniciat el desplegament · {project}",{project}),
          output:[data.error,data.detail,data.stderr].filter(Boolean).join("\\n") || "HTTP "+response.status};
        busy=false;
      }
    } catch (_) {
      result={title:t("Confirmació pendent · {project}",{project}),output:t("La connexió s'ha interromput abans de rebre l'identificador. No repeteixis l'acció fins a comprovar O01.")};
      busy=false;
    } finally {
      if(currentPage==="projects") {paint(last);await refreshProjects();}
    }
  }
  async function renderProjects() {
    document.getElementById("title").textContent=t("Projectes");
    document.getElementById("subtitle").textContent=t("Centre de lliuraments · REPO → T01 → P01");
    document.getElementById("summary").textContent=t("Inventari i accions de lliurament");
    if(polling) clearTimeout(polling);
    polling=null;
    if(sessionStorage.getItem(pendingKey)) busy=true;
    if(last) paint(last);
    if(!last) document.getElementById("content").innerHTML='<div class="pj-card" role="status">'+esc(t("Carregant projectes…"))+'</div>';
    await refreshProjects();
    if(currentPage==="projects" && !last) {
      document.getElementById("content").innerHTML='<div class="pj-card" role="status">'+esc(t("Inventari O01 no disponible. Reintentant automàticament…"))+'</div>';
    }
    if(currentPage!=="projects") return;
    schedulePoll();
  }
  window.renderProjectsTemplate=renderProjects;
})();
