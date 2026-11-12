/* Default Orchestrator QA: optional panel, independent of O01. */
(function(){
"use strict";
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const endpoint=(p,t)=>"/api/orchestrators/default/qa/"+encodeURIComponent(p)+"/"+encodeURIComponent(t);
async function get(url,opts){const r=await fetch(url,{cache:"no-store",...opts});const d=await r.json();if(!r.ok)throw Error("HTTP "+r.status+" "+(d.status||""));return d;}
let selectedBinding=null;
async function render(){
 const mount=document.getElementById("pcc-default-qa");if(!mount)return;
 try{
  const inventory=await get("/api/deployer/inventory");
  if(!inventory.configured||!inventory.bindings.length){mount.textContent="Default Deployer sense projectes configurats.";return;}
  const select=document.createElement("select");
  for(const b of inventory.bindings){const o=document.createElement("option");o.value=JSON.stringify([b.project_id,b.target_id]);o.textContent=b.project_id+" / "+b.target_id;select.appendChild(o);}
  const saved=selectedBinding;if(saved&&[...select.options].some(o=>o.value===saved))select.value=saved;
  selectedBinding=select.value;
  const [p,t]=JSON.parse(select.value),status=await get(endpoint(p,t));
  mount.replaceChildren();
  const title=document.createElement("h3");title.textContent="Default Orchestrator · QA";mount.append(title,select);
  const info=document.createElement("p");info.className="pj-muted";
  info.textContent="Estat: "+(status.state||"Sense desplegament")+" · SHA: "+(status.commit||"—")+" · Operació: "+(status.operation_id||"—")+" · Validat: "+(status.validated?"Sí":"No");
  mount.append(info);
  const recovery=document.createElement("p");recovery.className="pj-muted";recovery.textContent=status.requires_manual_recovery?"Atenció: operació pendent de recuperació manual.":"Estat del desplegament consultat a PCC.";mount.append(recovery);
  const refresh=document.createElement("button");refresh.textContent="Actualitzar";refresh.onclick=render;mount.append(refresh);
  const approve=document.createElement("button");approve.textContent="Validar QA manualment";approve.disabled=!status.ready_for_manual_validation;
  approve.onclick=async()=>{
   if(!window.confirm("Validar QA per al SHA "+status.commit+"?"))return;
   const token=window.prompt("Token d'aprovació QA (no es desa):");if(!token)return;
   approve.disabled=true;
   try{await get(endpoint(p,t)+"/approve",{method:"POST",headers:{"Content-Type":"application/json","X-PCC-QA-Approval-Token":token},body:JSON.stringify({operation_id:status.operation_id,commit:status.commit,approved:true})});await render();}
   catch(e){window.alert("Validació no registrada: "+e.message);approve.disabled=false;}
  };
  mount.append(approve);
  const deploy=document.createElement("button");deploy.textContent="Desplegar prova QA";deploy.disabled=!p.startsWith("test-")||!t.startsWith("test-")||status.requires_manual_recovery;
  deploy.onclick=async()=>{
    const commit=window.prompt("SHA exacte (40 caràcters) del commit QA a Git:");
    if(!/^[0-9a-f]{40}$/.test(commit||""))return;
    if(!window.confirm("Desplegar al sandbox descartable "+p+"/"+t+"?"))return;
    const token=window.prompt("Token per al desplegament de proves:");if(!token)return;
    deploy.disabled=true;
    try{await get(endpoint(p,t)+"/deploy-test",{method:"POST",headers:{"Content-Type":"application/json","X-PCC-QA-Approval-Token":token},body:JSON.stringify({operation_id:"op-"+Date.now(),commit,confirmed:true})});await render();}
    catch(e){window.alert("Desplegament no confirmat: "+e.message);deploy.disabled=false;}
  };mount.append(deploy);
  const note=document.createElement("p");note.className="pj-muted";note.textContent="Desplegament disponible només en sandboxes de proves test-*. Sense promoció automàtica.";mount.append(note);
  select.onchange=()=>{selectedBinding=select.value;render();};
 }catch(e){mount.textContent="Default QA no disponible: "+e.message;}
}
window.renderDefaultQAPanel=function(){
 const content=document.getElementById("content");
 if(!content||document.getElementById("pcc-default-qa"))return;
 const panel=document.createElement("section");panel.id="pcc-default-qa";panel.className="pj-hero";panel.style.marginTop="16px";content.append(panel);render();
};
})();
