/* Projects delivery cockpit: restricted T01 actions via PCC backend. */
(function () {
  "use strict";
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const sha = v => v ? '<code title="'+esc(v)+'">'+esc(v.slice(0,10))+'</code>' : '<span class="pj-muted">Sense dades</span>';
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
  .pj-notice{padding:13px 16px;border:1px solid #92400e;border-radius:10px;color:#fcd34d;background:rgba(146,64,14,.1)}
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
  /* Compact chevron delivery pipeline: one line per project. */
  .pj-pipeline-table{width:100%;border-collapse:collapse;table-layout:fixed}
  .pj-pipeline-table th{padding:9px 10px;text-align:left;background:#162235;color:#94a3b8;font-size:11px;letter-spacing:.04em}
  .pj-pipeline-table td{padding:5px 8px;border-bottom:1px solid var(--border,#334155);vertical-align:middle}
  .pj-pipeline-table tr[data-id]{cursor:pointer}
  .pj-pipeline-table tr[data-id]:hover{background:#1d2d45}
  .pj-pipeline-table tr.selected{background:#203451}
  .pj-project-name{font-size:12px;font-weight:700;overflow-wrap:anywhere}
  .pj-stages{display:flex;align-items:stretch;width:100%;min-width:0;height:46px;gap:2px}
  .pj-stage{flex:1;min-width:0;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;gap:3px;padding:3px 11px 3px 15px;clip-path:polygon(0 0,calc(100% - 11px) 0,100% 50%,calc(100% - 11px) 100%,0 100%,11px 50%);background:#26384d;color:#dbe5f2}
  .pj-stage:first-child{clip-path:polygon(0 0,calc(100% - 11px) 0,100% 50%,calc(100% - 11px) 100%,0 100%);padding-left:5px}
  .pj-stage:last-child{clip-path:polygon(0 0,100% 0,100% 100%,0 100%,11px 50%);padding-right:5px}
  .pj-stage strong{font-size:11px;line-height:1.1;white-space:nowrap}
  .pj-stage small{font-size:10px;line-height:1.1;white-space:nowrap;color:inherit;opacity:.85}
  .pj-stage.pending{background:#704510;color:#ffdf98}
  .pj-stage.good{background:#075b47;color:#b6f7df}
  .pj-stage.deploy{background:#155cbd;color:white}
  .pj-stage .pj-stage-button{background:transparent;border:0;color:inherit;font:inherit;font-size:11px;font-weight:750;cursor:pointer;padding:0 3px;white-space:nowrap}
  .pj-stage .pj-stage-button:disabled{opacity:.55;cursor:wait}
  .pj-stage .pj-stage-button:not(:disabled):hover{text-decoration:underline}
  .pj-pipeline-table th:first-child{width:26%}
  .pj-pipeline-table td:last-child{padding-left:0}
  @media(max-width:1100px){.pj-pipeline-table th:first-child{width:30%}.pj-stage{padding-left:12px;padding-right:7px}.pj-stage strong{font-size:10px}}
  /* Refined delivery board: compact, tactile chevrons and clear hierarchy. */
  .pj-pipeline-table{border-collapse:separate;border-spacing:0 7px;padding:2px 9px 10px}
  .pj-pipeline-table thead th{background:transparent;border:0;padding:9px 12px 5px;font-size:10px;letter-spacing:.11em}
  .pj-pipeline-table tbody tr{filter:drop-shadow(0 2px 4px rgba(0,0,0,.12))}
  .pj-pipeline-table tbody td{height:63px;border-top:1px solid #283e59;border-bottom:1px solid #283e59;background:#101e30;padding:6px 9px}
  .pj-pipeline-table tbody td:first-child{border-left:1px solid #283e59;border-radius:11px 0 0 11px;padding-left:13px}
  .pj-pipeline-table tbody td:last-child{border-right:1px solid #283e59;border-radius:0 11px 11px 0;padding-right:10px}
  .pj-pipeline-table tbody tr.selected td{background:#1b324d;border-color:#3c6593}
  .pj-pipeline-table tbody tr:hover td{background:#203651}
  .pj-project-name{font-size:13px;letter-spacing:-.015em}
  .pj-stages{height:47px;gap:3px}
  .pj-stage{border-radius:4px;gap:4px;transition:filter .15s ease;clip-path:polygon(0 0,calc(100% - 12px) 0,100% 50%,calc(100% - 12px) 100%,0 100%,12px 50%);background:#283b52}
  .pj-stage:first-child{border-radius:7px 0 0 7px}
  .pj-stage:last-child{border-radius:0 7px 7px 0}
  .pj-stage strong{font-size:11px;font-weight:750;letter-spacing:.015em}
  .pj-stage small{font-size:10px;opacity:.8}
  .pj-stage.pending{background:linear-gradient(120deg,#805119,#a26918);color:#fff0cb}
  .pj-stage.good{background:linear-gradient(120deg,#08634f,#0b8065);color:#d3ffed}
  .pj-stage.deploy{background:linear-gradient(120deg,#155fc6,#167de8);color:white}
  .pj-stage .pj-stage-button{font-size:11px;line-height:1.15}
  .pj-stage.deploy:hover{filter:brightness(1.17)}
  .pj-pipeline-table th:first-child{width:25%}
  .pj-side{border-color:#30445e;background:linear-gradient(180deg,rgba(24,41,64,.55),rgba(13,24,39,.12));border-radius:14px}
  .pj-side .pj-flow{gap:5px}
  .pj-side .pj-node{border-radius:9px}
  .pj-hero{background:linear-gradient(110deg,#14263b,#101b2c)}
  .pj-pipeline-table .pj-stage{min-width:0}
  @media(max-width:950px){.pj-root{height:auto;min-height:0;display:grid;grid-template-rows:auto auto auto auto}.pj-workspace{height:auto;overflow:visible}.pj-side{height:auto;max-height:60vh}}
  @media(max-width:950px){.pj-workspace{grid-template-columns:1fr}}
  @media(max-width:760px){.pj-flow{grid-template-columns:1fr}.pj-arrow{transform:rotate(90deg)}.pj-node{min-height:0}.pj-hero{align-items:stretch}}
  `;
  if (!document.getElementById("pj-style")) {
    const style=document.createElement("style");style.id="pj-style";style.textContent=css;document.head.appendChild(style);
  }
  let filter="all", last=null, selected=null, busy=false, result=null, polling=null, fetching=false, successSeenAt=null;
  const pendingKey="pcc-projects-pending-action";
  const actionButtons=p=>{
    const actions=Array.isArray(p.available_actions) ? p.available_actions : [];
    return actions.filter(a=>a==="deploy").map(a=>
      '<button type="button" data-pj-action="'+a+'" data-pj-project="'+esc(p.id)+'" '+(busy?"disabled":"")+'>Desplegar a T01</button>'
    ).join(" ");
  };
  function stageMarkup(p) {
    const canDeploy=Array.isArray(p.available_actions)&&p.available_actions.includes("deploy");
    const valid=!!p.deployed_commit&&p.validated_commit===p.deployed_commit;
    const t01Class=canDeploy?"deploy":valid?"good":"pending";
    const t01Title=canDeploy
      ?'<button type="button" class="pj-stage-button" data-pj-action="deploy" data-pj-project="'+esc(p.id)+'" '+(busy?"disabled":"")+'>Desplegar a T01</button>'
      :'<strong>'+(valid?"T01 · Validat":p.deployed_commit?"T01 · Per validar":"T01 · Pendent")+'</strong>';
    const t01Sha=canDeploy?(p.qa_commit||p.prepared_commit):p.deployed_commit;
    return '<div class="pj-stages">'+
      '<div class="pj-stage" title="Últim commit QA conegut per O01"><strong>◇ REPO</strong><small>'+(p.qa_commit?esc(p.qa_commit.slice(0,10)):"Sense dades QA")+'</small></div>'+
      '<div class="pj-stage '+t01Class+'" title="Entorn de proves T01">'+t01Title+'<small>'+(t01Sha?esc(t01Sha.slice(0,10)):"Sense versió")+'</small></div>'+
      '<div class="pj-stage" title="O01 encara no publica la versió de producció"><strong>▣ P01 · Sense dades</strong><small>Versió no verificada</small></div>'+
      '</div>';
  }
  const pill=(text,type)=>'<span class="pj-pill '+type+'">'+esc(text)+'</span>';
  function status(p) {
    if (p.manifest==="invalid") return {label:"Manifest invàlid",type:"warn",next:"Revisar manifest",rank:0};
    if (!p.deployed_commit) return {label:"Pendent de desplegar",type:"warn",next:p.prepared_commit?"Desplegar a T01":"Preparar a T01",rank:1};
    if (p.prepared_commit && p.prepared_commit!==p.deployed_commit) return {label:"Preparat, no desplegat",type:"warn",next:"Desplegar a T01",rank:1};
    if (p.validated_commit!==p.deployed_commit) return {label:"Validació pendent",type:"warn",next:"Validar T01",rank:2};
    return {label:"T01 validat",type:"good",next:"Consultar promoció",rank:3};
  }
  function projectCard(p) {
    const s=status(p), valid=p.validated_commit===p.deployed_commit&&!!p.deployed_commit;
    const step=p.manifest==="invalid"?"Revisar manifest":s.next;
    return '<article class="pj-card" data-project="'+esc(p.id)+'">'+
      '<div class="pj-card-head"><div><div class="pj-name">'+esc(p.id)+'</div><div class="pj-muted">Manifest: '+esc(p.manifest||"desconegut")+'</div></div>'+pill(s.label,s.type)+'</div>'+
      '<div class="pj-flow">'+
      '<div class="pj-node"><h4>① REPO · QA / MAIN</h4><strong>Estat no disponible</strong><div class="pj-muted">Cal consultar les branques remotes</div></div>'+
      '<div class="pj-arrow" aria-hidden="true">→</div>'+
      '<div class="pj-node '+(valid?"good":s.type==="warn"?"active":"")+'"><h4>② T01 · PROVES</h4><strong>'+(valid?"Desplegat i validat":p.deployed_commit?"Desplegat · validació pendent":"No desplegat")+'</strong><div>'+sha(p.deployed_commit)+'</div><div class="pj-muted">Preparat: '+sha(p.prepared_commit)+'</div></div>'+
      '<div class="pj-arrow" aria-hidden="true">→</div>'+
      '<div class="pj-node"><h4>③ P01 · PRODUCCIÓ</h4><strong>Estat no disponible</strong><div class="pj-muted">No es pot inferir del SHA de T01</div></div>'+
      '</div>'+
      '<div class="pj-actions"><div><strong>Següent pas:</strong> '+esc(step)+'<div class="pj-muted">Accions disponibles exclusivament a T01</div></div><div>'+actionButtons(p)+'</div></div>'+
      '<div class="pj-details"><strong>Commits i detalls</strong><dl>'+
      '<dt>Preparat T01</dt><dd>'+sha(p.prepared_commit)+'</dd><dt>Desplegat T01</dt><dd>'+sha(p.deployed_commit)+'</dd><dt>Validat T01</dt><dd>'+sha(p.validated_commit)+'</dd><dt>Manifest</dt><dd>'+esc(p.manifest||"—")+'</dd></dl></div>'+
      '</article>';
  }
  function paint(data) {
    const projects=(Array.isArray(data.projects)?data.projects:[]).slice().sort((a,b)=>status(a).rank-status(b).rank||a.id.localeCompare(b.id));
    if (!projects.some(p=>p.id===selected)) selected=projects[0]?.id||null;
    const attention=projects.filter(p=>status(p).type==="warn").length;
    const shown=projects.filter(p=>filter==="all"||(filter==="attention"?status(p).type==="warn":status(p).type==="good"));
    const current=projects.find(p=>p.id===selected);
    const rows=shown.map(p=>'<tr tabindex="0" role="button" aria-label="Detalls de '+esc(p.id)+'" data-id="'+esc(p.id)+'" class="'+(p.id===selected?"selected":"")+'">'+
      '<td class="pj-project-name">'+esc(p.id)+'</td><td>'+stageMarkup(p)+'</td></tr>').join("");
    const root=document.getElementById("content");
    root.innerHTML='<div class="pj-root">'+
      '<div class="pj-hero"><div><h2 class="pj-title">Centre de lliuraments</h2><div class="pj-muted">REPO → T01 → P01 · '+esc(data.environment||"Entorn no indicat")+'</div></div>'+
      '<div class="pj-stats"><div class="pj-stat"><strong>'+projects.length+'</strong><span>Projectes</span></div><div class="pj-stat"><strong>'+attention+'</strong><span>Requereixen atenció</span></div><div class="pj-stat"><strong>'+projects.filter(p=>status(p).type==="good").length+'</strong><span>Validats T01</span></div></div></div>'+
      '<div class="pj-toolbar"><strong>Projectes</strong><div class="pj-filter" role="group" aria-label="Filtrar projectes">'+
      [['all','Tots'],['attention','Requereixen atenció'],['ready','Validats T01']].map(([id,label])=>'<button type="button" data-pj-filter="'+id+'" aria-pressed="'+(filter===id)+'">'+label+'</button>').join("")+
      '</div></div>'+
      (busy?'<div class="pj-notice" role="status" aria-live="polite">Executant acció a T01…</div>':"")+
      (result?'<div class="pj-notice" role="status" aria-live="polite"><strong>'+esc(result.title)+'</strong><button type="button" data-pj-dismiss style="float:right;background:transparent;border:1px solid currentColor;border-radius:6px;color:inherit;cursor:pointer" aria-label="Tancar avís">×</button>'+(result.output?'<pre class="pj-result">'+esc(result.output)+'</pre>':"")+'</div>':"")+
      '<div class="pj-workspace"><div class="pj-table-wrap"><table class="pj-pipeline-table"><thead><tr><th>PROJECTE</th><th>FLUX DE LLIURAMENT · REPO → T01 → P01</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+
      '<aside class="pj-side" aria-label="Detall del projecte">'+(current?projectCard(current):'<p>Selecciona un projecte</p>')+'</aside></div>'+
      '<div class="pj-muted">Accions limitades a T01. REPO i P01 requereixen estat verificat.</div></div>';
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
      d.innerHTML='<h3>Confirmar acció a T01</h3><p>Vols '+esc(verb)+' <strong>'+esc(project)+'</strong> a T01?</p><p>P01 i producció no es modificaran.</p><button type="button" data-cancel>Cancel·lar</button><button type="button" data-confirm>Confirmar</button>';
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
      if(result?.success && successSeenAt!==null && Date.now()-successSeenAt>=10000){result=null;successSeenAt=null;}
      if(changed && !busy) paint(last);
      await checkPendingOperation();
    } catch (_) {
      // Temporary network interruption: preserve last known UI and retry.
    } finally {fetching=false;}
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
        result={title:"Operació "+operation.status+" · "+pending.project,output:"O01 està executant l'operació "+pending.operation_id};
      } else {
        sessionStorage.removeItem(pendingKey);
        busy=false;
        const ok=operation.status==="succeeded";
        result={title:(ok?"Desplegament completat: ":operation.status==="unknown"?"Resultat desconegut: ":"Error: ")+pending.project,
          success:ok,
          output:ok?"O01 ha confirmat el desplegament.":([operation.result?.stdout,operation.result?.stderr,operation.result?.error].filter(Boolean).join("\\n") || "Estat confirmat per O01: "+operation.status)};
        successSeenAt=ok?Date.now():null;
      }
      if(currentPage==="projects" && last) paint(last);
    } catch (_) { /* O01/PCC may restart; retry next poll */ }
  }
  async function runAction(action,project) {
    const item=last?.projects?.find(p=>p.id===project);
    if(busy || action!=="deploy" || !item || !Array.isArray(item.available_actions) || !item.available_actions.includes(action)) return;
    if(!(await confirmProjectAction("DESPLEGAR",project))) return;
    busy=true;result={title:"Sol·licitant desplegament · "+project,output:"Esperant confirmació d'O01"};paint(last);
    try {
      const response=await fetch("/api/projects/"+encodeURIComponent(project)+"/"+action,{
        method:"POST",headers:{"Accept":"application/json"},cache:"no-store"
      });
      const data=await response.json();
      if(response.status===202 && data.accepted && /^[0-9a-f]{32}$/.test(data.operation_id)) {
        sessionStorage.setItem(pendingKey,JSON.stringify({action,project,operation_id:data.operation_id}));
        await checkPendingOperation();
      } else {
        result={title:"No s'ha iniciat el desplegament · "+project,
          output:[data.error,data.detail,data.stderr].filter(Boolean).join("\\n") || "HTTP "+response.status};
        busy=false;
      }
    } catch (_) {
      result={title:"Confirmació pendent · "+project,output:"La connexió s'ha interromput abans de rebre l'identificador. No repeteixis l'acció fins a comprovar O01."};
      busy=false;
    } finally {
      if(currentPage==="projects") {paint(last);await refreshProjects();}
    }
  }
  async function renderProjects() {
    document.getElementById("title").textContent="Projectes";
    document.getElementById("subtitle").textContent="Centre de lliuraments · REPO → T01 → P01";
    document.getElementById("summary").textContent="Inventari i accions de lliurament";
    if(polling) clearInterval(polling);
    if(sessionStorage.getItem(pendingKey)) busy=true;
    if(last) paint(last);
    if(!last) document.getElementById("content").innerHTML='<div class="pj-card" role="status">Carregant projectes…</div>';
    await refreshProjects();
    if(currentPage==="projects" && !last) document.getElementById("content").innerHTML='<div class="pj-card" role="status">Inventari no disponible. Reintentant automàticament…</div>';
    if(currentPage!=="projects") return;
    polling=setInterval(()=>{
      if(currentPage!=="projects"){clearInterval(polling);polling=null;return;}
      refreshProjects();
    },10000);
  }
  window.renderProjectsTemplate=renderProjects;
})();
