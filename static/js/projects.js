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
  @media(max-width:950px){.pj-workspace{grid-template-columns:1fr}}
  @media(max-width:760px){.pj-flow{grid-template-columns:1fr}.pj-arrow{transform:rotate(90deg)}.pj-node{min-height:0}.pj-hero{align-items:stretch}}
  `;
  if (!document.getElementById("pj-style")) {
    const style=document.createElement("style");style.id="pj-style";style.textContent=css;document.head.appendChild(style);
  }
  let filter="all", last=null, selected=null, busy=false, result=null, polling=null, fetching=false;
  const pendingKey="pcc-projects-pending-action";
  const actionButtons=p=>p.manifest!=="valid" ? '<span class="pj-muted">Manifest invàlid</span>' : ["prepare","deploy"].map(a=>'<button type="button" data-pj-action="'+a+'" data-pj-project="'+esc(p.id)+'" '+(busy?"disabled":"")+'>'+(a==="prepare"?"Preparar":"Desplegar a T01")+"</button>").join(" ");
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
      '<td><strong>'+esc(p.id)+'</strong></td><td>'+pill(status(p).label,status(p).type)+'</td>'+
      '<td>'+sha(p.prepared_commit)+'</td><td>'+sha(p.deployed_commit)+'</td>'+
      '<td>'+sha(p.validated_commit)+'</td><td>'+actionButtons(p)+'</td></tr>').join("");
    const root=document.getElementById("content");
    const opened=new Set(Array.from(root.querySelectorAll("details[open]")).map((d,i)=>d.closest("[data-project]")?.dataset.project||"selected"));
    root.innerHTML='<div class="pj-root">'+
      '<div class="pj-hero"><div><h2 class="pj-title">Centre de lliuraments</h2><div class="pj-muted">REPO → T01 → P01 · '+esc(data.environment||"Entorn no indicat")+'</div></div>'+
      '<div class="pj-stats"><div class="pj-stat"><strong>'+projects.length+'</strong><span>Projectes</span></div><div class="pj-stat"><strong>'+attention+'</strong><span>Requereixen atenció</span></div><div class="pj-stat"><strong>'+projects.filter(p=>status(p).type==="good").length+'</strong><span>Validats T01</span></div></div></div>'+
      '<div class="pj-toolbar"><strong>Projectes</strong><div class="pj-filter" role="group" aria-label="Filtrar projectes">'+
      [['all','Tots'],['attention','Requereixen atenció'],['ready','Validats T01']].map(([id,label])=>'<button type="button" data-pj-filter="'+id+'" aria-pressed="'+(filter===id)+'">'+label+'</button>').join("")+
      '</div></div>'+
      (busy?'<div class="pj-notice" role="status" aria-live="polite">Executant acció a T01…</div>':"")+
      (result?'<div class="pj-notice" role="status" aria-live="polite"><strong>'+esc(result.title)+'</strong><pre class="pj-result">'+esc(result.output)+'</pre></div>':"")+
      '<div class="pj-workspace"><div class="pj-table-wrap"><table class="pj-table"><thead><tr><th>PROJECTE</th><th>ESTAT T01</th><th>PREPARAT</th><th>DESPLEGAT</th><th>VALIDAT</th><th>ACCIÓ</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+
      '<aside class="pj-side" aria-label="Detall del projecte">'+(current?projectCard(current):'<p>Selecciona un projecte</p>')+'</aside></div>'+
      '<div class="pj-muted">Accions limitades a T01. REPO i P01 requereixen estat verificat.</div></div>';
    if(opened.has("selected") || opened.has(selected)) root.querySelectorAll(".pj-side details").forEach(d=>d.open=true);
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
      if(changed && !busy) paint(last);
      const pending=JSON.parse(sessionStorage.getItem(pendingKey)||"null");
      if(pending && pending.project) {
        const p=data.projects?.find(x=>x.id===pending.project);
        if(p && p.deployed_commit && p.deployed_commit!==pending.before && p.deployed_commit===p.prepared_commit) {
          sessionStorage.removeItem(pendingKey);
          busy=false;
          result={title:"Desplegament detectat · "+pending.project,output:"O01 informa del commit desplegat: "+p.deployed_commit+". Consulta les validacions a l'orquestrador."};
          paint(last);
        }
      }
    } catch (_) {
      // Temporary network interruption: preserve last known UI and retry.
    } finally {fetching=false;}
  }
  async function runAction(action,project) {
    if(busy || !last?.projects?.some(p=>p.id===project && p.manifest==="valid")) return;
    const verb=action==="prepare"?"preparar":"DESPLEGAR";
    if(!(await confirmProjectAction(verb,project))) return;
    const before=last.projects.find(p=>p.id===project)?.deployed_commit||null;
    busy=true;result=null;paint(last);
    sessionStorage.setItem(pendingKey,JSON.stringify({action,project,before}));
    try {
      const response=await fetch("/api/projects/"+encodeURIComponent(project)+"/"+action,{
        method:"POST",headers:{"Accept":"application/json"},cache:"no-store"
      });
      const data=await response.json();
      result={title:(data.ok?"Correcte: ":"Error: ")+action+" · "+project,
        output:[data.stdout,data.stderr,data.error,data.detail].filter(Boolean).join("\\n") || (response.ok?"Acció completada; sense sortida.":"HTTP "+response.status)};
      sessionStorage.removeItem(pendingKey);
    } catch (_) {
      result={title:"Comprovant resultat · "+project,output:"La connexió s'ha interromput. El desplegament pot continuar a O01; no el repeteixis fins que es confirmi l'estat."};
    } finally {
      busy=false;
      if(currentPage==="projects") {paint(last);await refreshProjects();}
    }
  }
  async function renderProjects() {
    document.getElementById("title").textContent="Projectes";
    document.getElementById("subtitle").textContent="Centre de lliuraments · REPO → T01 → P01";
    document.getElementById("summary").textContent="Inventari i accions de lliurament";
    if(polling) clearInterval(polling);
    if(!last) document.getElementById("content").innerHTML='<div class="pj-card" role="status">Carregant projectes…</div>';
    await refreshProjects();
    if(currentPage==="projects" && !last) document.getElementById("content").innerHTML='<div class="pj-card" role="status">Inventari no disponible. Reintentant automàticament…</div>';
    polling=setInterval(()=>{
      if(currentPage!=="projects"){clearInterval(polling);polling=null;return;}
      refreshProjects();
    },5000);
  }
  window.renderProjectsTemplate=renderProjects;
})();
