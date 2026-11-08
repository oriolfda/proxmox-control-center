/* Projects delivery cockpit. Read-only until authenticated action API exists. */
(function () {
  "use strict";
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const sha = v => v ? '<code title="'+esc(v)+'">'+esc(v.slice(0,10))+'</code>' : '<span class="pj-muted">Sense dades</span>';
  const css = `
  .pj-root{max-width:1500px;margin:auto;display:grid;gap:20px;color:var(--text,#e5e7eb)}
  .pj-hero,.pj-card{border:1px solid var(--border,#334155);background:var(--surface,#101827);border-radius:16px;padding:22px}
  .pj-hero{display:flex;justify-content:space-between;gap:16px;align-items:center;flex-wrap:wrap}
  .pj-title{font-size:22px;font-weight:750;margin:0 0 7px}.pj-muted{color:var(--text-muted,#94a3b8);font-size:13px}
  .pj-stats{display:flex;gap:12px;flex-wrap:wrap}.pj-stat{min-width:110px;padding:12px 16px;border:1px solid var(--border,#334155);border-radius:12px;text-align:center}
  .pj-stat strong{display:block;font-size:24px}.pj-stat span{font-size:12px;color:var(--text-muted,#94a3b8)}
  .pj-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
  .pj-filter{display:flex;gap:8px;flex-wrap:wrap}.pj-filter button{background:transparent;border:1px solid var(--border,#334155);color:inherit;border-radius:20px;padding:7px 14px;cursor:pointer}
  .pj-filter button[aria-pressed=true]{background:#2563eb;border-color:#2563eb;color:white}
  .pj-card{display:grid;gap:18px}.pj-card-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
  .pj-name{font-weight:750;font-size:18px;overflow-wrap:anywhere}.pj-pill{font-size:12px;font-weight:700;border-radius:20px;padding:6px 11px;background:#334155;color:#e2e8f0}
  .pj-pill.warn{background:#78350f;color:#fde68a}.pj-pill.good{background:#064e3b;color:#a7f3d0}.pj-pill.unknown{background:#334155;color:#cbd5e1}
  .pj-flow{display:grid;grid-template-columns:minmax(0,1fr) 24px minmax(0,1fr) 24px minmax(0,1fr);gap:8px;align-items:center}
  .pj-node{border:1px solid var(--border,#334155);background:rgba(148,163,184,.05);border-radius:12px;padding:14px;min-width:0;min-height:114px}
  .pj-node.active{border-color:#d97706}.pj-node.good{border-color:#059669}.pj-node h4{margin:0 0 9px;font-size:12px;letter-spacing:.09em;color:#94a3b8}
  .pj-node strong{display:block;font-size:14px;margin-bottom:8px}.pj-node code{font-size:12px;overflow-wrap:anywhere}.pj-arrow{text-align:center;color:#64748b;font-size:23px}
  .pj-actions{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding-top:12px;border-top:1px solid var(--border,#334155)}
  .pj-actions button{border:1px solid var(--border,#334155);border-radius:9px;padding:9px 14px;background:#1e293b;color:#cbd5e1;opacity:.6;cursor:not-allowed}
  .pj-details summary{cursor:pointer;color:#93c5fd;font-size:13px}.pj-details dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:7px 14px;font-size:13px}
  .pj-details dt{color:#94a3b8}.pj-details dd{margin:0;overflow-wrap:anywhere}
  .pj-notice{padding:13px 16px;border:1px solid #92400e;border-radius:10px;color:#fcd34d;background:rgba(146,64,14,.1)}
  @media(max-width:760px){.pj-flow{grid-template-columns:1fr}.pj-arrow{transform:rotate(90deg)}.pj-node{min-height:0}.pj-hero{align-items:stretch}}
  `;
  if (!document.getElementById("pj-style")) {
    const style=document.createElement("style");style.id="pj-style";style.textContent=css;document.head.appendChild(style);
  }
  let filter="all", last=null;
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
      '<div class="pj-actions"><div><strong>Següent pas:</strong> '+esc(step)+'<div class="pj-muted">Accions pendents d’API autenticada i autorització</div></div><div><button disabled title="Cal una API d’accions segura">'+esc(step)+'</button></div></div>'+
      '<details class="pj-details"><summary>Veure commits i detalls</summary><dl>'+
      '<dt>Preparat T01</dt><dd>'+sha(p.prepared_commit)+'</dd><dt>Desplegat T01</dt><dd>'+sha(p.deployed_commit)+'</dd><dt>Validat T01</dt><dd>'+sha(p.validated_commit)+'</dd><dt>Manifest</dt><dd>'+esc(p.manifest||"—")+'</dd></dl></details>'+
      '</article>';
  }
  function paint(data) {
    const projects=(Array.isArray(data.projects)?data.projects:[]).slice().sort((a,b)=>status(a).rank-status(b).rank||a.id.localeCompare(b.id));
    const attention=projects.filter(p=>status(p).type==="warn").length;
    const shown=projects.filter(p=>filter==="all"||(filter==="attention"?status(p).type==="warn":status(p).type==="good"));
    const root=document.getElementById("content");
    root.innerHTML='<div class="pj-root">'+
      '<div class="pj-hero"><div><h2 class="pj-title">Centre de lliuraments</h2><div class="pj-muted">REPO → T01 → P01 · '+esc(data.environment||"Entorn no indicat")+' · inventari de només lectura</div></div>'+
      '<div class="pj-stats"><div class="pj-stat"><strong>'+projects.length+'</strong><span>Projectes</span></div><div class="pj-stat"><strong>'+attention+'</strong><span>Requereixen atenció</span></div><div class="pj-stat"><strong>'+projects.filter(p=>status(p).type==="good").length+'</strong><span>Validats a T01</span></div></div></div>'+
      (data.stale?'<div class="pj-notice" role="status">⚠ Inventari desactualitzat · '+esc(data.generated_at||"data desconeguda")+'. No s’han de prendre decisions de desplegament amb dades antigues.</div>':'')+
      '<div class="pj-toolbar"><strong>Pipeline per projecte</strong><div class="pj-filter" role="group" aria-label="Filtrar projectes">'+
      [['all','Tots'],['attention','Requereixen atenció'],['ready','Validats T01']].map(([id,label])=>'<button type="button" data-pj-filter="'+id+'" aria-pressed="'+(filter===id)+'">'+label+'</button>').join("")+
      '</div></div>'+
      (shown.length?shown.map(projectCard).join(""):'<div class="pj-card">No hi ha projectes en aquest filtre.</div>')+
      '<div class="pj-muted">REPO i P01 es mostren com a desconeguts fins que l’orquestrador proporcioni dades verificades. Cap promoció ni validació es pot executar des d’aquesta vista encara.</div></div>';
    root.querySelectorAll("[data-pj-filter]").forEach(b=>b.addEventListener("click",()=>{filter=b.dataset.pjFilter;paint(last);}));
  }
  async function renderProjects() {
    document.getElementById("title").textContent="Projectes";
    document.getElementById("subtitle").textContent="Centre de lliuraments · REPO → T01 → P01";
    document.getElementById("summary").textContent="Inventari i accions de lliurament";
    document.getElementById("content").innerHTML='<div class="pj-card" role="status">Carregant projectes…</div>';
    let response,data;
    try {
      response=await fetch("/api/projects",{headers:{"Accept":"application/json"},cache:"no-store"});
      data=await response.json();
    } catch (_) {data={ok:false};}
    if (currentPage!=="projects") return;
    if (!response?.ok||!data?.ok) {
      document.getElementById("content").innerHTML='<div class="pj-card"><h2>Inventari no disponible</h2><p>Comprova la configuració HTTPS del proveïdor i la disponibilitat de l’orquestrador.</p></div>';
      return;
    }
    last=data;paint(data);
  }
  window.renderProjectsTemplate=renderProjects;
})();
