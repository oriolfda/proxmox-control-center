/* Default Deployer QA project table. Independent of the O01 cockpit. */
(function(){
"use strict";
const endpoint=(p,t)=>"/api/orchestrators/default/qa/"+encodeURIComponent(p)+"/"+encodeURIComponent(t);
async function get(url,opts){const r=await fetch(url,{cache:"no-store",...opts});const d=await r.json();if(!r.ok)throw Error("HTTP "+r.status+" "+(d.status||""));return d;}
const cell=(row,value)=>{const td=document.createElement("td");td.textContent=value;row.appendChild(td);return td;};
const button=(row,label,disabled,action)=>{const td=document.createElement("td");const b=document.createElement("button");b.type="button";b.textContent=label;b.disabled=disabled;b.onclick=action;td.appendChild(b);row.appendChild(td);return b;};
let rendering=false;
async function render(){
 const mount=document.getElementById("pcc-default-qa");
 if(!mount||rendering)return;
 rendering=true;
 try{
  const inventory=await get("/api/deployer/inventory");
  mount.replaceChildren();
  const title=document.createElement("h3");title.textContent="Default Deployer · Projectes QA";mount.appendChild(title);
  const refresh=document.createElement("button");refresh.type="button";refresh.textContent="Actualitzar estats";refresh.onclick=render;mount.appendChild(refresh);
  if(!inventory.configured||!inventory.bindings.length){const empty=document.createElement("p");empty.className="pj-muted";empty.textContent=!inventory.configured?"Default Deployer encara no configurat: cal definir PCC_DEPLOYER_CONFIG_FILE i PCC_DEPLOYER_STATE_ROOT al servei PCC. Els projectes del circuit O01 es consulten a la pestanya Projectes.":"La configuració del Default Deployer no conté cap projecte.";mount.appendChild(empty);return;}
  let versions=[];
  try{versions=(await get("/api/deployer/git-qa")).versions||[];}catch(_){/* Git may be temporarily unavailable */}
  const statuses=await Promise.all(inventory.bindings.map(async b=>{
   try{return {binding:b,status:await get(endpoint(b.project_id,b.target_id))};}
   catch(error){return {binding:b,error:error.message};}
  }));
  const wrapper=document.createElement("div");wrapper.style.cssText="width:100%;overflow-x:auto";
  const table=document.createElement("table");table.className="pj-table";table.style.width="100%";
  const head=document.createElement("thead");const header=document.createElement("tr");
  for(const name of ["Projecte","Entorn","Git/qa disponible","SHA desplegat","Estat QA","Accions"]){const th=document.createElement("th");th.textContent=name;header.appendChild(th);}
  head.appendChild(header);table.appendChild(head);
  const body=document.createElement("tbody");
  for(const {binding:b,status:s,error} of statuses){
   const row=document.createElement("tr");
   cell(row,b.project_id);cell(row,b.target_id);
   const version=versions.find(v=>v.project_id===b.project_id&&v.target_id===b.target_id);
   cell(row,version?.available?version.commit.slice(0,12):"No disponible");
   cell(row,s?.commit?s.commit.slice(0,12):"—");
   cell(row,error?"No disponible: "+error:s?.requires_manual_recovery?"Recuperació pendent":s?.validated?"Validat":s?.ready_for_manual_validation?"Pendent de validar":s?.state||"Sense desplegament");
   const actions=document.createElement("td");row.appendChild(actions);
   const approve=document.createElement("button");approve.type="button";approve.textContent="Validar QA";
   approve.disabled=!s?.ready_for_manual_validation;
   approve.onclick=async()=>{
    if(!window.confirm("Validar QA per al SHA "+s.commit+"?"))return;
    const token=window.prompt("Token d'aprovació QA:");if(!token)return;
    approve.disabled=true;
    try{await get(endpoint(b.project_id,b.target_id)+"/approve",{method:"POST",headers:{"Content-Type":"application/json","X-PCC-QA-Approval-Token":token},body:JSON.stringify({operation_id:s.operation_id,commit:s.commit,approved:true})});await render();}
    catch(e){window.alert("Validació no registrada: "+e.message);approve.disabled=false;}
   };
   actions.appendChild(approve);
   const deploy=document.createElement("button");deploy.type="button";deploy.textContent="Desplegar prova";
   deploy.disabled=!!error||!!s?.requires_manual_recovery||!b.project_id.startsWith("test-")||!b.target_id.startsWith("test-");
   deploy.onclick=async()=>{
    const commit=version?.available?version.commit:window.prompt("SHA exacte (40 caràcters) del commit QA a Git:");
    if(!/^[0-9a-f]{40}$/.test(commit||""))return;
    if(!window.confirm("Desplegar SHA "+commit.slice(0,12)+" al sandbox descartable "+b.project_id+"/"+b.target_id+"?"))return;
    const token=window.prompt("Token de desplegament QA:");if(!token)return;
    deploy.disabled=true;
    try{await get(endpoint(b.project_id,b.target_id)+"/deploy-test",{method:"POST",headers:{"Content-Type":"application/json","X-PCC-QA-Approval-Token":token},body:JSON.stringify({operation_id:"op-"+Date.now(),commit,confirmed:true})});await render();}
    catch(e){window.alert("Desplegament no confirmat: "+e.message);deploy.disabled=false;}
   };
   actions.appendChild(deploy);
   body.appendChild(row);
  }
  table.appendChild(body);wrapper.appendChild(table);mount.appendChild(wrapper);
  const note=document.createElement("p");note.className="pj-muted";note.textContent="Consulta de tots els projectes configurats. Desplegament només en sandboxes test-*. Sense promoció automàtica.";mount.appendChild(note);
 }catch(e){mount.textContent="Default QA no disponible: "+e.message;}
 finally{rendering=false;}
}
window.renderDevProjectsPage=function(){
 document.getElementById("title").textContent="Dev-Projects";
 document.getElementById("subtitle").textContent="Default Deployer · Desenvolupament i QA";
 document.getElementById("summary").textContent="Inventari Git i desplegaments de prova";
 const content=document.getElementById("content");
 content.replaceChildren();
 const panel=document.createElement("section");panel.id="pcc-default-qa";panel.className="pj-card";panel.style.cssText="padding:18px;border:1px solid var(--border,#334155);border-radius:12px";content.appendChild(panel);render();
};
})();
