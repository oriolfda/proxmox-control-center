/* Default Deployer QA project table. Independent of the O01 cockpit. */
(function(){
"use strict";
const endpoint=(p,t)=>"/api/orchestrators/default/qa/"+encodeURIComponent(p)+"/"+encodeURIComponent(t);
async function get(url,opts){const r=await fetch(url,{cache:"no-store",...opts});const d=await r.json();if(!r.ok)throw Error("HTTP "+r.status+" "+(d.status||""));return d;}
const cell=(row,value)=>{const td=document.createElement("td");td.textContent=value;row.appendChild(td);return td;};
const button=(row,label,disabled,action)=>{const td=document.createElement("td");const b=document.createElement("button");b.type="button";b.textContent=label;b.disabled=disabled;b.onclick=action;td.appendChild(b);row.appendChild(td);return b;};
let rendering=false;
const pendingKey="pcc-dev-projects-operations-v1";
const readPending=()=>{try{return JSON.parse(sessionStorage.getItem(pendingKey)||"{}");}catch(_){return {};}};
const writePending=value=>sessionStorage.setItem(pendingKey,JSON.stringify(value));
async function operationState(id){return get("/api/projects/operations/"+encodeURIComponent(id));}
async function render(){
 const mount=document.getElementById("pcc-default-qa");
 if(!mount||rendering)return;
 rendering=true;
 try{
  const inventory=await get("/api/deployer/inventory");
  mount.replaceChildren();
  const title=document.createElement("h3");title.textContent="Projectes · Cicle de desplegament";mount.appendChild(title);
  const refresh=document.createElement("button");refresh.type="button";refresh.textContent="Actualitzar estats";refresh.onclick=render;mount.appendChild(refresh);

  let versions=[];
  try{versions=(await get("/api/deployer/git-qa")).versions||[];}catch(_){/* Git may be temporarily unavailable */}
  const statuses=await Promise.all((inventory.bindings||[]).map(async b=>{
   try{return {binding:b,status:await get(endpoint(b.project_id,b.target_id))};}
   catch(error){return {binding:b,error:error.message};}
  }));
  let discovered=[], discoveryError=null;
  try{const data=await get("/api/projects");discovered=Array.isArray(data.projects)?data.projects:[];}
  catch(error){discoveryError=error.message;}
  const configuredById=new Map(statuses.map(entry=>[entry.binding.project_id,entry]));
  const pending=readPending();
  const operationStates={};
  await Promise.all(Object.entries(pending).map(async ([id,operation])=>{
   if(!/^[0-9a-f]{32}$/.test(operation.operation_id))return;
   try{const status=await operationState(operation.operation_id);operationStates[id]=status;
    if(["succeeded","failed","unknown"].includes(status.status)){delete pending[id];writePending(pending);}
   }catch(_){operationStates[id]={status:"unavailable"};}
  }));
  const projects=[...discovered.map(project=>({project,engine:"O01",configured:configuredById.get(project.id)}))];
  for(const entry of statuses){
   if(!discovered.some(project=>project.id===entry.binding.project_id)){
    projects.push({project:{id:entry.binding.project_id},engine:"Default",configured:entry});
   }
  }
  if(discoveryError){const msg=document.createElement("p");msg.className="pj-muted";msg.textContent="Inventari O01 no disponible: "+discoveryError;mount.appendChild(msg);}
  if(!projects.length){const msg=document.createElement("p");msg.className="pj-muted";msg.textContent="Encara no hi ha projectes descoberts ni configurats.";mount.appendChild(msg);return;}
  const wrapper=document.createElement("div");wrapper.style.cssText="width:100%;overflow-x:auto";
  const table=document.createElement("table");table.className="pj-table";table.style.width="100%";
  const head=document.createElement("thead");const header=document.createElement("tr");
  for(const label of ["Projecte","Orquestrador","Git/qa","T01 desplegat","Estat","Accions"]){const th=document.createElement("th");th.textContent=label;header.appendChild(th);}
  head.appendChild(header);table.appendChild(head);
  const body=document.createElement("tbody");
  for(const {project:p,engine,configured:entry} of projects){
   const row=document.createElement("tr"),b=entry?.binding,s=entry?.status;
   const gitVersion=versions.find(v=>v.project_id===p.id&&v.target_id===b?.target_id);
   cell(row,p.id);cell(row,engine+(b&&engine==="O01"?" · Default configurat":""));
   cell(row,p.qa_commit?.slice(0,12)||gitVersion?.commit?.slice(0,12)||"—");
   cell(row,p.deployed_commit?.slice(0,12)||s?.commit?.slice(0,12)||"—");
   const validated=!!p.deployed_commit&&p.validated_commit===p.deployed_commit;
   const newerQA=/^[0-9a-f]{40}$/.test(p.qa_commit||"")&&p.qa_commit!==p.deployed_commit;
   cell(row,engine==="O01"?(newerQA?"Nova QA pendent":validated?"Validat":p.deployed_commit?"Pendent de validar":"Sense desplegament verificat"):entry?.error?"Estat no disponible":s?.requires_manual_recovery?"Recuperació pendent":s?.validated?"Validat":s?.ready_for_manual_validation?"Pendent de validar":s?.state||"Sense desplegament");
   const actions=document.createElement("td");row.appendChild(actions);
   const operation=operationStates[p.id];
   if(operation){const state=document.createElement("span");state.textContent="Operació: "+operation.status+" · ";actions.appendChild(state);}
   if(pending[p.id]&&["queued","running","unavailable"].includes(operation?.status||"queued")){const waiting=document.createElement("span");waiting.textContent="Seguiment en curs";actions.appendChild(waiting);body.appendChild(row);continue;}
   if(engine==="O01"){
    const allowed=Array.isArray(p.available_actions)?p.available_actions:[];
    const permitted=newerQA?(allowed.includes("deploy")?["deploy"]:[]):allowed.filter(a=>a==="deploy"||a==="approve");
    for(const action of permitted){
     const btn=document.createElement("button");btn.type="button";btn.textContent=action==="deploy"?"Desplegar T01":"Validar T01";
     btn.onclick=async()=>{
      const expectedSha=action==="approve"?p.deployed_commit:null;
      if(action==="approve"&&!/^[0-9a-f]{40}$/.test(expectedSha||""))return;
      if(!window.confirm((action==="deploy"?"Desplegar":"Validar")+" "+p.id+" a T01 via O01? Producció no es modificarà."))return;
      btn.disabled=true;
      try{
       const response=await fetch("/api/projects/"+encodeURIComponent(p.id)+"/"+action,{method:"POST",headers:{"Accept":"application/json","Content-Type":"application/json"},body:JSON.stringify(action==="approve"?{expected_sha:expectedSha}:{}),cache:"no-store"});
       const data=await response.json();
       if(response.status!==202||!data.accepted||!/^[0-9a-f]{32}$/.test(data.operation_id))throw Error(data.error||data.detail||"HTTP "+response.status);
       window.alert("Operació acceptada per O01 ("+data.operation_id+"). Consulta'n el seguiment a Projectes.");
       await render();
      }catch(error){window.alert("Operació no confirmada: "+error.message+". Comprova l'estat a Projectes abans de reintentar.");btn.disabled=false;}
     };
     actions.appendChild(btn);
    }
   }else if(b){
    const approve=document.createElement("button");approve.type="button";approve.textContent="Validar QA";approve.disabled=!s?.ready_for_manual_validation;
    approve.onclick=async()=>{
     if(!window.confirm("Validar "+p.id+" al Default Deployer?"))return;
     const token=window.prompt("Token QA:");if(!token)return;
     approve.disabled=true;
     try{await get(endpoint(b.project_id,b.target_id)+"/approve",{method:"POST",headers:{"Content-Type":"application/json","X-PCC-QA-Approval-Token":token},body:JSON.stringify({operation_id:s.operation_id,commit:s.commit,approved:true})});await render();}
     catch(error){window.alert("Validació no confirmada: "+error.message);approve.disabled=false;}
    };
    actions.appendChild(approve);
    const deploy=document.createElement("button");deploy.type="button";deploy.textContent="Desplegar prova";
    deploy.disabled=!!entry.error||!!s?.requires_manual_recovery||!b.project_id.startsWith("test-")||!b.target_id.startsWith("test-");
    deploy.onclick=async()=>{
     const commit=gitVersion?.available?gitVersion.commit:window.prompt("SHA QA exacte (40 caràcters):");
     if(!/^[0-9a-f]{40}$/.test(commit||""))return;
     if(!window.confirm("Desplegar "+commit.slice(0,12)+" al sandbox "+b.target_id+"?"))return;
     const token=window.prompt("Token QA:");if(!token)return;
     deploy.disabled=true;
     try{await get(endpoint(b.project_id,b.target_id)+"/deploy-test",{method:"POST",headers:{"Content-Type":"application/json","X-PCC-QA-Approval-Token":token},body:JSON.stringify({operation_id:"op-"+Date.now(),commit,confirmed:true})});await render();}
     catch(error){window.alert("Desplegament no confirmat: "+error.message);deploy.disabled=false;}
    };
    actions.appendChild(deploy);
   }
   if(!actions.children.length)actions.textContent="Sense accions disponibles";
   body.appendChild(row);
  }
  table.appendChild(body);wrapper.appendChild(table);mount.appendChild(wrapper);
  if(Object.keys(pending).length){const refreshPending=document.createElement("button");refreshPending.type="button";refreshPending.textContent="Actualitzar operacions";refreshPending.onclick=render;mount.appendChild(refreshPending);}
  const note=document.createElement("p");note.className="pj-muted";note.textContent="Accions segons l'orquestrador assignat i els permisos retornats pel backend. Sense promoció automàtica.";mount.appendChild(note);
 }catch(e){mount.textContent="Default QA no disponible: "+e.message;}
 finally{rendering=false;}
}
window.renderDevProjectsPage=function(){
 document.getElementById("title").textContent="Dev-Projects";
 document.getElementById("subtitle").textContent="Projectes · Git → QA → Validació";
 document.getElementById("summary").textContent="Gestió del cicle de desplegament";
 const content=document.getElementById("content");
 content.replaceChildren();
 const panel=document.createElement("section");panel.id="pcc-default-qa";panel.className="pj-card";panel.style.cssText="padding:18px;border:1px solid var(--border,#334155);border-radius:12px";content.appendChild(panel);render();
};
})();
