/* Default Deployer QA project table. Independent of the O01 cockpit. */
(function(){
"use strict";
const endpoint=(p,t)=>"/api/orchestrators/default/qa/"+encodeURIComponent(p)+"/"+encodeURIComponent(t);
async function get(url,opts){const r=await fetch(url,{cache:"no-store",...opts});let d;try{d=await r.json();}catch(_){throw Error(window.PCCI18n.t("HTTP {status} · resposta no JSON",{status:r.status}));}if(!r.ok)throw Error("HTTP "+r.status+" "+(d.status||d.detail||""));return d;}
const targetLabel=b=>b.target_id.replace(/^(test|prod)-/,"").toUpperCase();
const cell=(row,value)=>{const td=document.createElement("td");td.textContent=value;row.appendChild(td);return td;};
const button=(row,label,disabled,action)=>{const td=document.createElement("td");const b=document.createElement("button");b.type="button";b.textContent=window.PCCI18n.t(label);b.disabled=disabled;b.onclick=action;td.appendChild(b);row.appendChild(td);return b;};
let rendering=false;
let selectedProject=null;
let projectFilter="all";
function projectMatches(row){return projectFilter==="all"||(projectFilter==="attention"&&row.dataset.status!=="green")||(projectFilter==="ready"&&row.dataset.qaValidated==="true");}
function applyProjectFilter(root){for(const row of root.querySelectorAll("tr[data-project-status]"))row.hidden=!projectMatches(row);}
function projectLed(status){const led=document.createElement("span");const labels={green:"Sense accions pendents",yellow:"Accions pendents",red:"Error"};led.title=window.PCCI18n.t(labels[status]);led.setAttribute("aria-label",window.PCCI18n.t(labels[status]));led.setAttribute("role","img");led.style.cssText="display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:8px;vertical-align:1px;background:"+({green:"#22c55e",yellow:"#eab308",red:"#ef4444"}[status]);return led;}
const saveProjectView=payload=>get("/api/deployer/project-view",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
let simulationRunning=false, simulationResult=null;
function styledButton(b){
 b.style.cssText="width:auto;padding:7px 12px;border:1px solid var(--border,#334155);border-radius:7px;background:var(--panel,#1e293b);color:inherit;font:inherit;cursor:pointer";
 return b;
}
function paintSimulation(output){
 output.replaceChildren();
 if(simulationRunning){output.textContent=window.PCCI18n.t("Simulació en curs…");return;}
 if(!simulationResult)return;
 const heading=document.createElement("strong");heading.textContent=simulationResult.error?window.PCCI18n.t("Simulació no confirmada: {error}",{error:simulationResult.error}):window.PCCI18n.t("Simulació transaccional OK (només dades temporals)");output.appendChild(heading);
 if(simulationResult.steps){const list=document.createElement("ul");list.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:6px 24px;margin:10px 0;padding-left:20px";for(const step of simulationResult.steps){const item=document.createElement("li");item.textContent=step;list.appendChild(item);}output.appendChild(list);}
}

const pendingKey="pcc-dev-projects-operations-v1";
const readPending=()=>{try{return JSON.parse(sessionStorage.getItem(pendingKey)||"{}");}catch(_){return {};}};
const writePending=value=>sessionStorage.setItem(pendingKey,JSON.stringify(value));
let lastOperationMessage="";
let lastOperationError=false;
const defaultInFlight=new Map();
const adoptedTracking=new Map();
let refreshAfterOperation=false;
const rowResults=new Map();
function projectRow(mount,id){return Array.from(mount?.querySelectorAll("tr[data-key]")||[]).find(r=>r.dataset.key===id)||Array.from(mount?.querySelectorAll("tr[data-key]")||[]).find(r=>r.dataset.key===id.replace(/^test-/,""));}
function paintRowResult(row,result){
 if(!row)return;
 const cell=document.createElement("td");cell.colSpan=4;
 cell.style.cssText="padding:8px 10px;background:"+(result.success?"rgba(34,197,94,.14);color:#86efac":"rgba(239,68,68,.14);color:#fca5a5");
 cell.setAttribute("role","status");cell.textContent=(result.success?"✓ ":"✕ ")+row.dataset.key+" · "+result.message;
 if(!result.success){const close=document.createElement("button");close.textContent=window.PCCI18n.t("Tancar");close.style.marginLeft="12px";close.onclick=e=>{e.stopPropagation();rowResults.delete(result.id);render();};cell.appendChild(close);}
 row.replaceChildren(cell);
}
function recordRowResult(mount,key,success,message){
 const id=key.split(" / ")[0],result={id,success,message};
 rowResults.set(id,result);const row=projectRow(mount,id);if(row&&!success){row.dataset.status="red";row.hidden=!projectMatches(row);}paintRowResult(row,result);
 if(success)setTimeout(()=>{if(rowResults.get(id)===result){rowResults.delete(id);void render();}},5000);
}

function paintProjectProgress(row,label){
 if(!row)return;
 const existing=row.querySelector("[data-project-progress]");if(existing){existing.querySelector("span").textContent=label;return;}
 const height=row.getBoundingClientRect().height||36;
 row.replaceChildren();
 const cell=document.createElement("td");cell.colSpan=4;cell.style.cssText="padding:0;height:"+height+"px;box-sizing:border-box";
 const line=document.createElement("div");line.dataset.projectProgress="true";line.setAttribute("role","status");line.style.cssText="position:relative;display:flex;flex-direction:column;justify-content:center;min-height:"+Math.max(32,height)+"px;box-sizing:border-box;overflow:hidden;background:rgba(56,189,248,.09)";
 const progress=document.createElement("div");progress.setAttribute("role","progressbar");progress.setAttribute("aria-label",label);progress.style.cssText="display:block!important;position:relative!important;height:6px!important;min-height:6px!important;width:100%!important;background:#334155!important;overflow:hidden!important";
 const fill=document.createElement("div");fill.style.cssText="display:block!important;height:6px!important;width:35%!important;background:#38bdf8!important";
 progress.appendChild(fill);
 fill.animate([{transform:"translateX(-100%)"},{transform:"translateX(300%)"}],{duration:1400,iterations:Infinity});
 const text=document.createElement("span");text.textContent=label;text.style.cssText="position:relative;padding:4px 10px;font-size:12px";
 line.append(text,progress);cell.appendChild(line);row.appendChild(cell);
}
function defaultOperationBanner(mount){
 for(const [key,operation] of defaultInFlight){
  const id=key.split(" / ")[0];
  const row=Array.from(mount.querySelectorAll("tr[data-key]")).find(r=>r.dataset.key===id||r.dataset.key===id.replace(/^test-/,""));
  paintProjectProgress(row,(row?.dataset.key||id)+" · "+operation.action);
 }
}
function beginDefaultOperation(mount,key,action){rowResults.delete(key.split(" / ")[0]);lastOperationMessage="";lastOperationError=false;mount.querySelector(".pj-notice")?.remove();defaultInFlight.set(key,{action,state:"executant"});defaultOperationBanner(mount);}
function finishDefaultOperation(mount,key,success,message){defaultInFlight.delete(key);recordRowResult(mount,key,success,message);if(!success)notice(mount,message,true);setTimeout(()=>{if(document.getElementById("pcc-default-qa"))render();},0);}

let operationRefresh=null;
function scheduleOperationRefresh(){
 if(operationRefresh)clearTimeout(operationRefresh);
 if(Object.keys(readPending()).length||adoptedTracking.size||refreshAfterOperation)operationRefresh=setTimeout(pollOperations,3000);
}
async function pollOperations(){
 operationRefresh=null;
 const mount=document.getElementById("pcc-default-qa");
 if(!mount)return;
 const rowFor=id=>Array.from(mount.querySelectorAll("tr[data-key]")).find(r=>r.dataset.key===id||r.dataset.key===id.replace(/^test-/,""));
 for(const [key,op] of adoptedTracking){
  try{
   const status=await get(endpoint(op.project,op.target)+"/adopted-operation",{signal:AbortSignal.timeout(25000)});
   if(status.commit===op.commit&&["succeeded","manual_recovery","rolled_back"].includes(status.state)){
    adoptedTracking.delete(key);defaultInFlight.delete(key);refreshAfterOperation=true;
    recordRowResult(mount,key,status.state==="succeeded",(status.state==="succeeded"? "Desplegament completat · ":status.state==="rolled_back"?"Error · versió anterior restaurada · ":"Recuperació pendent · ")+op.target.replace(/^(test|prod)-/,"").toUpperCase());
   }else paintProjectProgress(rowFor(op.project),op.project+" · Desplegant a "+op.target.replace(/^(test|prod)-/,"").toUpperCase());
  }catch(_){paintProjectProgress(rowFor(op.project),op.project+window.PCCI18n.t(" · Connexió temporalment no disponible…"));}
 }
 const pending=readPending();
 for(const [id,op] of Object.entries(pending)){
  try{const status=await operationState(op.operation_id);if(["succeeded","failed","unknown"].includes(status.status)){delete pending[id];writePending(pending);recordRowResult(mount,id,status.status==="succeeded",status.status==="succeeded"?window.PCCI18n.t("Operació completada · T01"):window.PCCI18n.t("Operació no confirmada · {status}",{status:window.PCCI18n.t(status.status)}));refreshAfterOperation=true;}else paintProjectProgress(rowFor(id),id+window.PCCI18n.t(" · Operació en curs"));}catch(_){paintProjectProgress(rowFor(id),id+window.PCCI18n.t(" · Connexió temporalment no disponible…"));}
 }
 if(refreshAfterOperation&&!adoptedTracking.size&&!Object.keys(readPending()).length){void render();}
 scheduleOperationRefresh();
}
async function operationState(id){return get("/api/projects/operations/"+encodeURIComponent(id));}
async function moveProduction(id, source, qa, mount){
 const t=window.PCCI18n.t;
 const title=t("Canviar entorn de producció");
 const candidates=(await get("/api/deployer/hosts")).hosts.filter(x=>
   "prod-"+x.id!==source.target_id && "test-"+x.id!==qa.target_id);
 if(!candidates.length) return notice(mount,t("Cap entorn alternatiu disponible"),true);
 const commit=source.adoption.commit;
 const selection=await dialog(title,id+" · main · "+commit.slice(0,12),{
   fields:[{name:"host",label:"Entorn",options:candidates}],confirmLabel:"Comprovar"});
 if(!selection)return;
 const host=selection.host;
 const route=source.target_id.slice(5)+" → "+host+" · "+commit.slice(0,12);
 const call=(action,extra={})=>get("/api/deployer/production-move",{
   method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify({id,host,current:source.target_id,commit,action,...extra})});
 try{
   notice(mount,route+" · "+t("Comprovant la destinació"));
   let info=await call("inspect");
   if(info.state==="new"){
     const fields=[{name:"path",label:"Directori PROD",value:info.path,required:true}];
     for(const key of info.keys){
       const port=key==="PCC_PORT"&&id==="proxmox-control-center";
       if(!port&&location.protocol!=="https:")throw Error("https");
       fields.push({name:"env_"+key,label:key,secret:!port,value:port?"8081":"",required:true});
     }
     const v=await dialog(title,route+" · "+info.ip+"\n"+t("Instal·lació nova sense dades ni secrets. La producció actual continuarà activa."),
       {fields,confirmLabel:"Instal·lar còpia"});
     if(!v)return;
     const env=info.keys.map(k=>k+"="+v["env_"+k]).join("\n");
     notice(mount,route+" · "+t("Preparant la instal·lació"));
     info=await call("stage",{confirmed:true,path:v.path,env});
   }
   if(info.state==="running"){
     await dialog(title,route+"\n"+t("Instal·lació en curs. Torna a obrir aquesta opció per verificar-la."),{confirmLabel:"Tancar"});
     return;
   }
   if(info.state!=="ready")throw Error("check");
   const confirmed=await dialog(title,route+"\n"+info.ip+" · "+info.path+"\n"+
     t("Comprova l’accés, les dades i la configuració. Només canviarà el destí dels desplegaments. L’altre servidor continuarà actiu."),
     {confirmLabel:"He validat la instal·lació. Canviar destí"});
   if(!confirmed)return;
   const result=await call("switch",{confirmed:true,path:info.path});
   if(result.state!=="active")throw Error("check");
   await render();
   notice(mount,route+" · "+t("Destí de producció actualitzat"));
 }catch(e){
   const code=e.message.split(" ").pop();
   const reason={
     tools:"SSH · Git · Docker · Compose · flock",
     drift:"El commit de producció ha canviat",busy:"Hi ha una operació pendent o fallida",
     git:"Comprova la identitat Git de l’entorn",health:"Revisa els serveis de destinació",
     target:"Revisa els entorns QA i PROD",port:"Port de producció no disponible",
     path:"Directori de producció no vàlid",env:"Revisa les variables de producció",https:"Cal HTTPS per enviar secrets"
   }[code]||"Comprova SSH, Git, Docker, el directori i el commit de producció";
   notice(mount,route+" · "+t(reason),true);
   await dialog(title,route+"\n"+t(reason),{confirmLabel:"Tancar"});
 }
}

function dialog(title,message,{confirmLabel="Continuar",fields=[]}={}){
 return new Promise(resolve=>{
  const d=document.createElement("dialog");d.className="pj-dialog";d.style.cssText="background:#101827;color:#e5e7eb;border:1px solid #475569;border-radius:14px;padding:24px;max-width:520px;width:min(90vw,520px)";
  const heading=document.createElement("h3");heading.textContent=window.PCCI18n.t(title);d.appendChild(heading);
  const body=document.createElement("p");body.style.whiteSpace="pre-line";body.textContent=window.PCCI18n.t(message);d.appendChild(body);
  const inputs={};
  for(const field of fields){
   const label=document.createElement("label");label.textContent=window.PCCI18n.t(field.label);label.style.cssText="display:block;margin:12px 0";
   const input=document.createElement(field.options?"select":field.multiline?"textarea":"input");if(field.options){for(const option of field.options){const o=document.createElement("option");o.value=option.id;o.textContent=option.name;input.appendChild(o);}}if(!field.options){if(!field.multiline)input.type=field.secret?"password":"text";input.value=field.value||"";}else if(field.value!==undefined){input.value=field.value;}input.placeholder=window.PCCI18n.t(field.placeholder||field.label);input.style.cssText="display:block;width:100%;padding:9px;margin-top:5px;color:inherit;background:#17273c;border:1px solid #475569;border-radius:7px";
   label.appendChild(input);if(field.hint){const hint=document.createElement("small");hint.textContent=window.PCCI18n.t(field.hint);hint.style.cssText="display:block;margin-top:5px;color:#a6b6cc";label.appendChild(hint);}d.appendChild(label);inputs[field.name]=input;
  }
  const controls=document.createElement("div");controls.style.cssText="display:flex;justify-content:flex-end;gap:10px;margin-top:20px";
  const cancel=document.createElement("button");cancel.textContent=window.PCCI18n.t("Cancel·lar");cancel.type="button";
  const confirm=document.createElement("button");confirm.textContent=window.PCCI18n.t(confirmLabel);confirm.type="button";
  controls.append(cancel,confirm);d.appendChild(controls);document.body.appendChild(d);
  const projectTable=document.querySelector("#pcc-default-qa table.pj-table");
  const anchor=projectTable?.parentElement;
  const reposition=()=>{
   if(!anchor||!anchor.isConnected||!anchor.getClientRects().length)return;
   const r=anchor.getBoundingClientRect(),vw=document.documentElement.clientWidth,vh=document.documentElement.clientHeight;
   const left=Math.max(0,r.left),right=Math.min(vw,r.right),top=Math.max(0,r.top),bottom=Math.min(vh,r.bottom);
   if(right<=left||bottom<=top)return;
   Object.assign(d.style,{position:"fixed",inset:"auto",margin:"0",boxSizing:"border-box",width:"min(520px, calc(100vw - 32px), "+Math.max(1,right-left-16)+"px)",maxHeight:"calc(100dvh - 32px)",overflowY:"auto"});
   const w=d.offsetWidth,h=d.offsetHeight;
   d.style.left=Math.max(16,Math.min(vw-w-16,(left+right-w)/2))+"px";
   d.style.top=Math.max(16,Math.min(vh-h-16,(top+bottom-h)/2))+"px";
  };
  const observer=anchor&&typeof ResizeObserver!=="undefined"?new ResizeObserver(reposition):null;
  const close=value=>{observer?.disconnect();window.removeEventListener("resize",reposition);window.removeEventListener("scroll",reposition,true);d.close();d.remove();resolve(value);};
  cancel.onclick=()=>close(null);confirm.onclick=()=>{for(const field of fields){if(field.required&&!inputs[field.name].value.trim()){inputs[field.name].focus();return;}}close(Object.fromEntries(Object.entries(inputs).map(([name,input])=>[name,input.value])));};
  d.oncancel=e=>{e.preventDefault();close(null);};d.showModal();if(anchor){reposition();observer?.observe(anchor);observer?.observe(d);window.addEventListener("resize",reposition);window.addEventListener("scroll",reposition,true);}
 });
}
function notice(mount,message,error=false){
 lastOperationMessage=message;lastOperationError=error;
 let banner=mount.querySelector(".pj-notice");if(!banner){banner=document.createElement("div");banner.className="pj-notice";mount.prepend(banner);}
 banner.className="pj-notice"+(error?" error":" success");banner.textContent=window.PCCI18n.t(message);
 if(error){const close=document.createElement("button");close.textContent=window.PCCI18n.t("Tancar");close.onclick=()=>{lastOperationMessage="";lastOperationError=false;document.getElementById("pcc-default-qa")?.querySelector(".pj-notice")?.remove();void render();};banner.appendChild(close);}
}
function reconcileProjectView(mount,draft){
 const oldTable=mount.querySelector("table"),newTable=draft.querySelector("table");
 if(!oldTable||!newTable){mount.replaceChildren(...draft.childNodes);return;}
 const oldBody=oldTable.tBodies[0],newBody=newTable.tBodies[0];
 const oldRows=new Map(Array.from(oldBody.rows,r=>[r.dataset.key,r]));
 let cursor=oldBody.firstElementChild;
 for(const next of Array.from(newBody.rows)){
  const old=oldRows.get(next.dataset.key);
  let row=next;
  if(old){oldRows.delete(next.dataset.key);if(old.dataset.revision===next.dataset.revision&&old.outerHTML===next.outerHTML)row=old;else {old.replaceWith(next);if(cursor===old)cursor=next;}}
  if(row!==cursor)oldBody.insertBefore(row,cursor);
  cursor=row.nextElementSibling;
 }
 for(const row of oldRows.values())row.remove();
 const oldWrapper=oldTable.parentElement,newWrapper=newTable.parentElement;
 // Preserve the table, its horizontal scroll, and unchanged controls.
 const before=Array.from(draft.children).slice(0,Array.from(draft.children).indexOf(newWrapper));
 const after=Array.from(draft.children).slice(Array.from(draft.children).indexOf(newWrapper)+1);
 function sync(nodes,existing,anchor){
  for(let i=0;i<nodes.length;i++){const next=nodes[i],old=existing[i];if(old){if(old.outerHTML!==next.outerHTML)old.replaceWith(next);}else mount.insertBefore(next,anchor);}
  for(const old of existing.slice(nodes.length))old.remove();
 }
 const current=Array.from(mount.children),index=current.indexOf(oldWrapper);
 sync(before,current.slice(0,index),oldWrapper);
 sync(after,current.slice(index+1),null);
}
async function render(snapshotOnly=false){
 snapshotOnly=snapshotOnly===true;
 const mount=snapshotOnly?document.createElement("section"):document.getElementById("pcc-default-qa");
 if(!mount||rendering)return;
 if(mount.querySelector("table")&&(defaultInFlight.size||adoptedTracking.size||Object.keys(readPending()).length)){scheduleOperationRefresh();return;}
 rendering=true;
 try{
  const inventory=await get("/api/deployer/inventory");
  const defaultConfigured=inventory.configured===true;
  const draft=document.createElement("section");
  if(lastOperationMessage&&!defaultInFlight.size&&!adoptedTracking.size)notice(draft,lastOperationMessage,lastOperationError);
  const title=document.createElement("h3");title.textContent=window.PCCI18n.t("Projectes · Cicle de desplegament");const toolbar=document.createElement("div");toolbar.style.cssText="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap";toolbar.appendChild(title);const filter=document.createElement("select");filter.setAttribute("aria-label",window.PCCI18n.t("Filtrar projectes"));filter.style.cssText="margin-left:auto;max-width:180px;padding:4px 8px;background:transparent;color:inherit;border:1px solid var(--border,#334155);border-radius:6px;font-size:12px";for(const [id,label] of [["all","Tots"],["attention","Requereixen atenció"],["ready",window.PCCI18n.t("Validats T01")]]){const option=document.createElement("option");option.value=id;option.textContent=window.PCCI18n.t(label);option.selected=projectFilter===id;filter.appendChild(option);}filter.onchange=()=>{projectFilter=filter.value;applyProjectFilter(mount);};toolbar.appendChild(filter);draft.appendChild(toolbar);


  const add=document.createElement("button");add.textContent=window.PCCI18n.t("+ Nou projecte");add.type="button";add.disabled=!defaultConfigured;toolbar.appendChild(styledButton(add));
  add.onclick=async()=>{try{const hosts=(await get("/api/deployer/hosts")).hosts;if(!hosts.length){notice(mount,"Configura primer un entorn Default",true);return;}const services=(await get("/api/deployer/git-services")).services;if(!services.length){notice(mount,"Configura primer un servei Git a Settings → Infraestructura",true);return;}const values=await dialog("Afegir projecte Default","Selecciona el servei Git i els entorns QA i producció. El registre no desplega res.",{confirmLabel:"Registrar",fields:[{name:"host_id",label:"Entorn QA (branca qa)",options:hosts},{name:"production_host_id",label:window.PCCI18n.t("Entorn producció"),options:hosts},{name:"production_branch",label:window.PCCI18n.t("Branca producció"),value:"main"},{name:"id",label:window.PCCI18n.t("Identificador del projecte")},{name:"repository",label:"URL SSH o HTTPS del repositori"},{name:"git_service",label:"Servei Git",options:services.map(x=>({id:x.id,name:x.id+" · "+x.url}))}]});if(!values)return;if(values.host_id===values.production_host_id)throw Error("Selecciona entorns QA i producció diferents");await get("/api/deployer/register",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});lastOperationMessage="Projecte registrat";lastOperationError=false;await render();}catch(error){notice(mount,error.message,true);}};

  const versionsTask=get("/api/deployer/git-qa?include_production=true",{signal:AbortSignal.timeout(20000)}).then(x=>x.versions||[]).catch(()=>[]);
  const discoveryTask=(async()=>{try{const source=await get("/api/projects/source",{signal:AbortSignal.timeout(5000)});if(!source.source?.configured)return {projects:[]};const data=await get("/api/projects",{signal:AbortSignal.timeout(10000)});return {projects:Array.isArray(data.projects)?data.projects:[]};}catch(error){return {projects:[],error:error.message};}})();
  const statusesTask=Promise.all((inventory.bindings||[]).map(async b=>{
   try{return {binding:b,status:await get(endpoint(b.project_id,b.target_id),{signal:AbortSignal.timeout(10000)})};}
   catch(error){return {binding:b,error:error.message};}
  }));
  const [versions,statuses,discovery]=await Promise.all([versionsTask,statusesTask,discoveryTask]);
  const discovered=discovery.projects,discoveryError=discovery.error;
  const pending=readPending();
  const operationStates={};
  await Promise.all(Object.entries(pending).map(async ([id,operation])=>{
   if(!/^[0-9a-f]{32}$/.test(operation.operation_id))return;
   try{const status=await operationState(operation.operation_id);operationStates[id]=status;
    if(["succeeded","failed","unknown"].includes(status.status)){delete pending[id];writePending(pending);recordRowResult(mount,id,status.status==="succeeded",status.status==="succeeded"?window.PCCI18n.t("Operació completada · T01"):window.PCCI18n.t("Operació no confirmada · {status}",{status:window.PCCI18n.t(status.status)}));}
   }catch(_){operationStates[id]={status:"unavailable"};}
  }));

  defaultOperationBanner(draft);
  if(lastOperationMessage&&!defaultInFlight.size&&!adoptedTracking.size)notice(draft,lastOperationMessage,lastOperationError);
  const projects=[...discovered.map(project=>({project,engine:"O01",configured:null}))];
  for(const entry of statuses){
   if(!projects.some(item=>item.engine==="Default"&&item.project.id===entry.binding.project_id&&item.configured?.binding.target_id===entry.binding.target_id)){
    projects.push({project:{id:entry.binding.project_id},engine:"Default",configured:entry});
   }
  }
  if(discoveryError){const msg=document.createElement("p");msg.className="pj-muted";msg.textContent=window.PCCI18n.t("Inventari O01 no disponible: {error}",{error:discoveryError});draft.appendChild(msg);}
  if(!projects.length){const msg=document.createElement("p");msg.className="pj-muted";msg.textContent=window.PCCI18n.t("Encara no hi ha projectes descoberts ni configurats.");draft.appendChild(msg);}
  const wrapper=document.createElement("div");wrapper.style.cssText="width:100%;overflow-x:auto";
  const table=document.createElement("table");table.className="pj-table";table.style.width="100%";
  const head=document.createElement("thead");const header=document.createElement("tr");
  for(const label of ["Projecte","Orquestrador","Git / branca","Versió desplegada","Estat","Accions"]){const th=document.createElement("th");th.textContent=window.PCCI18n.t(label);header.appendChild(th);}
  head.appendChild(header);table.appendChild(head);
  const body=document.createElement("tbody");
  const grouped=new Map();
  for(const {project:p,engine,configured:entry} of projects){
   const row=document.createElement("tr"),b=entry?.binding,s=entry?.status;
   row.dataset.key=engine+":"+p.id+":"+(b?.target_id||"");
   row.dataset.revision=JSON.stringify([p,entry,versions.filter(v=>v.project_id===p.id),pending[p.id],operationStates[p.id],statuses.filter(x=>x.binding.project_id===p.id)]);
   const gitVersion=versions.find(v=>v.project_id===p.id&&v.target_id===b?.target_id);
   cell(row,b?.adoption?p.id.replace(/^test-/,""):p.id);cell(row,engine+(b&&engine==="Default"?" · "+b.target_id:""));
   cell(row,(b?(gitVersion?.branch||(b.target_id.startsWith("prod-")?"main":"qa"))+" · ":"qa · ")+(p.qa_commit?.slice(0,12)||gitVersion?.commit?.slice(0,12)||"—"));
   row.dataset.fullCommit=p.deployed_commit||b?.adoption?.commit||s?.commit||"";
   cell(row,row.dataset.fullCommit.slice(0,12)||"—");
   const validated=!!p.deployed_commit&&p.validated_commit===p.deployed_commit;
   const newerQA=/^[0-9a-f]{40}$/.test(p.qa_commit||"")&&p.qa_commit!==p.deployed_commit;
   cell(row,engine==="O01"?(newerQA?"Nova QA pendent":validated?"Validat":p.deployed_commit?"Pendent de validar":"Sense desplegament verificat"):entry?.error?"Estat no disponible":s?.requires_manual_recovery?"Recuperació pendent":b?.adoption?(b.adoption.pending_operation?"Desplegament en curs":b.adoption.last_operation?.state==="manual_recovery"?"Recuperació pendent":!b.adoption.commit?"Instal·lació no disponible":b.target_id.startsWith("prod-")?(b.adoption.last_successful_deployment===b.adoption.commit?"Desplegat a producció":"Instal·lació adoptada"):b.adoption.validated_commit===b.adoption.commit?"Validat":"Pendent de validar"):b?.target_id.startsWith("prod-")&&s?.commit?"Desplegat a producció":s?.validated?"Validat":s?.ready_for_manual_validation?"Pendent de validar":s?.state||"Sense desplegament");
   row.dataset.routeState=row.cells[4].textContent;
   row.cells[4].textContent=window.PCCI18n.t(row.dataset.routeState);
   const actions=document.createElement("td");row.appendChild(actions);
   const operation=operationStates[p.id];
   if(operation){const state=document.createElement("span");state.className="pj-notice"+(operation.status==="failed"?" error":"");state.setAttribute("role","status");state.setAttribute("aria-live","polite");state.textContent=window.PCCI18n.t("Operació {status} · {id}",{status:window.PCCI18n.t(operation.status),id:p.id});actions.appendChild(state);}
   if(pending[p.id]&&["queued","running","unavailable"].includes(operation?.status||"queued")){const waiting=document.createElement("span");waiting.textContent=window.PCCI18n.t("Seguiment en curs");actions.appendChild(waiting);body.appendChild(row);continue;}
   if(engine==="O01"){
    const allowed=Array.isArray(p.available_actions)?p.available_actions:[];
    const permitted=newerQA?(allowed.includes("deploy")?["deploy"]:[]):allowed.filter(a=>a==="deploy"||a==="approve");
    for(const action of permitted){
     const btn=document.createElement("button");btn.type="button";btn.dataset.actionKind=action==="deploy"?"deploy":"approve";btn.textContent=action==="deploy"?window.PCCI18n.t("Desplegar T01"):window.PCCI18n.t("Validar T01");
     btn.onclick=async()=>{
      const expectedSha=action==="approve"?p.deployed_commit:null;
      if(action==="approve"&&!/^[0-9a-f]{40}$/.test(expectedSha||""))return;
      const accepted=await dialog(window.PCCI18n.t("Confirmar operació"), window.PCCI18n.t(action==="deploy"?"Desplegar {project} a T01 amb O01. Producció no es modificarà.":"Validar {project} a T01 amb O01. Producció no es modificarà.",{project:p.id}),{confirmLabel:window.PCCI18n.t("Confirmar")});
      if(!accepted)return;
      btn.disabled=true;
      lastOperationMessage="";mount.querySelector(".pj-notice")?.remove();rowResults.delete(p.id);paintProjectProgress(projectRow(mount,p.id),p.id+" · "+(action==="deploy"?"Desplegant a T01":"Validant T01"));
      try{
       const response=await fetch("/api/projects/"+encodeURIComponent(p.id)+"/"+action,{method:"POST",headers:{"Accept":"application/json","Content-Type":"application/json"},body:JSON.stringify(action==="approve"?{expected_sha:expectedSha}:{}),cache:"no-store"});
       const data=await response.json();
       if(response.status!==202||!data.accepted||!/^[0-9a-f]{32}$/.test(data.operation_id))throw Error(data.error||data.detail||"HTTP "+response.status);
       const next=readPending();next[p.id]={operation_id:data.operation_id,action};writePending(next);
       lastOperationMessage="";lastOperationError=false;paintProjectProgress(projectRow(mount,p.id),p.id+" · Operació acceptada per O01");scheduleOperationRefresh();
       await render();
      }catch(error){recordRowResult(mount,p.id,false,window.PCCI18n.t("Operació no confirmada: {error}",{error:error.message}));btn.disabled=false;}
     };
     actions.appendChild(btn);
    }
   }else if(b?.adoption){
    actions.textContent=window.PCCI18n.t("Adoptat · ");
    const check=document.createElement("button");check.textContent=window.PCCI18n.t("Comprovar instal·lació");check.onclick=async()=>{try{const result=await get(endpoint(b.project_id,b.target_id)+"/adopted-preflight",{method:"POST"});notice(mount,window.PCCI18n.t("Instal·lació compatible · {target} · {commit}",{target:b.target_id,commit:result.commit.slice(0,12)}));}catch(e){notice(mount,e.message,true);}};actions.appendChild(check);
    if(b.target_id.startsWith("test-")){
     const approve=document.createElement("button");approve.dataset.actionKind="approve";approve.textContent=window.PCCI18n.t("Validar {target}",{target:targetLabel(b)});approve.disabled=!!b.adoption.pending_operation||b.adoption.last_operation?.state==="manual_recovery"||!b.adoption.commit||b.adoption.validated_commit===b.adoption.commit;
     approve.onclick=async()=>{if(!await dialog(window.PCCI18n.t("Validar {target}",{target:targetLabel(b)}),window.PCCI18n.t("Confirma que l’aplicació funciona correctament a QA."),{confirmLabel:window.PCCI18n.t("Validar {target}",{target:targetLabel(b)})}))return;try{await get(endpoint(b.project_id,b.target_id)+"/approve-adopted",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({commit:b.adoption.commit,approved:true})});finishDefaultOperation(mount,b.project_id+" / "+b.target_id,true,"QA validada");}catch(e){finishDefaultOperation(mount,b.project_id+" / "+b.target_id,false,e.message);}};actions.appendChild(approve);
     const deploy=document.createElement("button");deploy.dataset.actionKind="deploy";deploy.textContent=window.PCCI18n.t("Desplegar {target}",{target:targetLabel(b)});deploy.disabled=!gitVersion?.available||!!b.adoption.pending_operation||b.adoption.last_operation?.state==="manual_recovery";
     deploy.onclick=async()=>{const commit=gitVersion.commit;const v=await dialog("Desplegar instal·lació existent",window.PCCI18n.t("{target} · {commit} · Es preserven les dades i la configuració.",{target:b.target_id,commit}),{confirmLabel:window.PCCI18n.t("Desplegar {target}",{target:targetLabel(b)}),fields:[]});if(!v)return;const key=b.project_id+" / "+b.target_id;beginDefaultOperation(mount,key,window.PCCI18n.t("Desplegant a {target}",{target:targetLabel(b)}));adoptedTracking.set(key,{project:b.project_id,target:b.target_id,commit});scheduleOperationRefresh();try{await get(endpoint(b.project_id,b.target_id)+"/deploy-adopted",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({commit,confirmed:true})});}catch(e){if(/^HTTP 4(?!09)/.test(e.message)){adoptedTracking.delete(key);finishDefaultOperation(mount,key,false,e.message);}}};actions.appendChild(deploy);
    }
    if(b.target_id.startsWith("prod-")){
     const qa=statuses.find(x=>x.binding.project_id===b.project_id&&x.binding.target_id.startsWith("test-"))?.binding?.adoption;
     if(qa?.commit&&qa.validated_commit===qa.commit&&qa.last_successful_deployment===qa.commit&&(b.adoption.last_successful_deployment!==qa.commit||b.adoption.last_operation?.state==="manual_recovery")){
      const promote=document.createElement("button");promote.dataset.actionKind="promote";promote.textContent=window.PCCI18n.t("Promocionar a {target}",{target:targetLabel(b)});
      promote.onclick=async()=>{if(!await dialog(window.PCCI18n.t("Promocionar a {target}",{target:targetLabel(b)}),qa.commit+" → "+b.target_id+" · Instal·lació existent",{confirmLabel:window.PCCI18n.t("Promocionar i desplegar a {target}",{target:targetLabel(b)})}))return;promote.disabled=true;const key=b.project_id+" / "+b.target_id;beginDefaultOperation(mount,key,"Promoció i desplegament");try{await get(endpoint(b.project_id,b.target_id)+"/promote-adopted",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({commit:qa.commit,confirmed:true}),signal:AbortSignal.timeout(180000)});adoptedTracking.set(key,{project:b.project_id,target:b.target_id,commit:qa.commit});scheduleOperationRefresh();}catch(e){finishDefaultOperation(mount,key,false,window.PCCI18n.t("Promoció no confirmada: {error}",{error:e.message}));promote.disabled=false;}};actions.appendChild(promote);
     }
    }
   }else if(b?.target_id.startsWith("prod-")){
    const qa=statuses.find(x=>x.binding.project_id===b.project_id&&x.binding.target_id.startsWith("test-"));
    if(qa?.status?.validated&&!qa.status.requires_manual_recovery&&s?.commit!==qa.status.commit){
     const promote=document.createElement("button");promote.dataset.actionKind="promote";promote.textContent=window.PCCI18n.t("Promocionar a {target}",{target:targetLabel(b)});promote.onclick=async()=>{
      try{
       const services=(await get("/api/deployer/git-services")).services;
       const ids=[...new Set(services.flatMap(x=>Object.keys(x.identities||{})))];
       const preferred=[...new Set(services.map(x=>x.promoter).filter(Boolean))];
       if(!preferred.length)throw Error(window.PCCI18n.t("Configura una identitat de promoció a Settings"));
       const v=await dialog(window.PCCI18n.t("Promocionar a {target}",{target:targetLabel(b)}),b.project_id+" · "+qa.status.commit+" → "+b.target_id+(preferred.length===1?" · "+preferred[0]:""),{confirmLabel:window.PCCI18n.t("Promocionar i desplegar a {target}",{target:targetLabel(b)}),fields:preferred.length===1?[]:[{name:"identity",label:window.PCCI18n.t("Identitat de promoció"),options:ids.map(id=>({id,name:id}))}]});
       if(!v)return;
       promote.disabled=true;const key=b.project_id+" / "+b.target_id;beginDefaultOperation(mount,key,"Promoció i desplegament");
       try{await get(endpoint(b.project_id,b.target_id)+"/promote-deploy",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({commit:qa.status.commit,confirmed:true,identity:preferred.length===1?preferred[0]:v.identity})});finishDefaultOperation(mount,key,true,window.PCCI18n.t("Producció desplegada · {id}",{id:b.project_id}));}
       catch(e){finishDefaultOperation(mount,key,false,e.message);}
      }catch(e){notice(mount,e.message,true);}
     };actions.appendChild(promote);
    }else actions.textContent=window.PCCI18n.t(s?.state==="healthy"?"Producció desplegada":"Pendent de QA validada");
   }else if(b){
    const approve=document.createElement("button");approve.type="button";approve.dataset.actionKind="approve";approve.textContent=window.PCCI18n.t("Validar {target}",{target:targetLabel(b)});approve.disabled=!s?.ready_for_manual_validation;
    approve.onclick=async()=>{
     const values=await dialog(window.PCCI18n.t("Validar {target}",{target:targetLabel(b)}), window.PCCI18n.t("Validar {project} amb Default Deployer?",{project:p.id}),{confirmLabel:window.PCCI18n.t("Validar {target}",{target:targetLabel(b)}),fields:[]});
     if(!values)return;
     approve.disabled=true;
     const operationKey=b.project_id+" / "+b.target_id;beginDefaultOperation(mount,operationKey,"Validació");
     try{await get(endpoint(b.project_id,b.target_id)+"/approve",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({operation_id:s.operation_id,commit:s.commit,approved:true})});finishDefaultOperation(mount,operationKey,true,"QA validada · "+b.project_id);}
     catch(error){finishDefaultOperation(mount,operationKey,false,window.PCCI18n.t("Validació no confirmada: {error}",{error:error.message}));approve.disabled=false;}
    };
    actions.appendChild(approve);
    const deploy=document.createElement("button");deploy.type="button";deploy.dataset.actionKind="deploy";deploy.textContent=window.PCCI18n.t("Desplegar prova a {target}",{target:targetLabel(b)});
    deploy.disabled=!s?.deployment_execution_enabled||!!entry.error||!!s?.requires_manual_recovery||!b.project_id.startsWith("test-")||!b.target_id.startsWith("test-");
    deploy.onclick=async()=>{
     const available=gitVersion?.available?gitVersion.commit:"";
     const values=await dialog("Desplegar prova QA",window.PCCI18n.t("Desplegament a sandbox descartable {target}. Producció no es modificarà.",{target:b.target_id}),{confirmLabel:"Desplegar",fields:[{name:"commit",label:window.PCCI18n.t("SHA QA exacte (40 caràcters)"),value:available}]});
     if(!values||!/^[0-9a-f]{40}$/.test(values.commit||""))return;
     deploy.disabled=true;
     const operationKey=b.project_id+" / "+b.target_id;beginDefaultOperation(mount,operationKey,"Desplegament");
     try{await get(endpoint(b.project_id,b.target_id)+"/deploy-test",{method:"POST",headers:{"Content-Type":"application/json","X-PCC-QA-Approval-Token":values.token},body:JSON.stringify({operation_id:"op-"+Date.now(),commit:values.commit,confirmed:true})});finishDefaultOperation(mount,operationKey,true,"Desplegament QA completat · "+b.project_id);}
     catch(error){finishDefaultOperation(mount,operationKey,false,window.PCCI18n.t("Desplegament no confirmat: {error}",{error:error.message}));deploy.disabled=false;}
    };
    actions.appendChild(deploy);
   }
   if(engine==="Default"&&b){
    const edit=document.createElement("button");edit.textContent=window.PCCI18n.t(b.adoption?"Editar adopció":"Adoptar instal·lació");edit.onclick=async()=>{try{const a=b.adoption||{};const v=await dialog("Adoptar instal·lació existent",window.PCCI18n.t("{target} · Només lectura del servidor; no desplega.",{target:b.target_id}),{confirmLabel:window.PCCI18n.t("Verificar i desar"),fields:[{name:"path",label:"Directori",value:a.path||""},{name:"compose",label:"Fitxer Compose",value:a.compose||"compose.yml"},{name:"name",label:"Projecte Docker",value:a.name||""},{name:"lock",label:window.PCCI18n.t("Bloqueig compartit"),value:a.lock||""},{name:"persistence",label:window.PCCI18n.t("Directoris persistents (separats per comes)"),value:(a.persistence||[]).join(",")}]});if(!v)return;await get("/api/deployer/adoption",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...v,project_id:b.project_id,target_id:b.target_id})});lastOperationMessage=window.PCCI18n.t("Adopció registrada · {target}",{target:b.target_id});lastOperationError=false;await render();}catch(e){notice(mount,e.message,true);}};actions.appendChild(edit);
   }
   if(!actions.children.length)actions.textContent=window.PCCI18n.t("Sense accions disponibles");
   if(engine==="Default"&&b){
    const group=grouped.get(p.id)||[];group.push({row,b});grouped.set(p.id,group);
   }else body.appendChild(row);
  }
  const unified=new Map();
  function addRoute(id,engine,row,b=null){if(!unified.has(id))unified.set(id,[]);unified.get(id).push({engine,row,b});}
  for(const row of Array.from(body.rows))addRoute(row.cells[0].textContent,"O01",row);
  for(const group of grouped.values())for(const item of group)addRoute(item.row.cells[0].textContent,"Default",item.row,item.b);
  const projectView=await get("/api/deployer/project-view");
  const productionPlans=await get("/api/deployer/production-plans");
  for(const alias of inventory.unused_aliases||[])if(unified.get(alias)?.every(x=>x.engine==="Default"))unified.delete(alias);
  const hidden=projectView.hidden||[];
  for(const id of hidden)unified.delete(id);
  if(hidden.length){const restore=styledButton(document.createElement("button"));restore.textContent=window.PCCI18n.t("Restaurar projectes ocults ({count})",{count:hidden.length});restore.onclick=async()=>{if(await dialog("Restaurar projectes","Tornar a mostrar tots els projectes ocults?",{confirmLabel:"Restaurar"})){try{await saveProjectView({action:"restore"});render();}catch(e){notice(mount,e.message,true);}}};draft.appendChild(restore);}
  body.replaceChildren();header.replaceChildren();
  for(const label of [window.PCCI18n.t("Projecte"),"QA","PROD",window.PCCI18n.t("Acció")]){const th=document.createElement("th");th.textContent=label;header.appendChild(th);}
  const detail=document.createElement("aside");detail.style.cssText="min-width:0;display:grid;align-content:start;gap:12px;padding:14px;border:1px solid var(--border,#334155);border-radius:10px";
  const preferences=projectView.preferences||{};
  const activeEngines=(id,routes)=>{const all=[...new Set(routes.map(x=>x.engine))];const active=all.filter(e=>!(projectView.detached?.[id]||[]).includes(e));return active.length?active:all;};
  const effectiveEngine=(id,routes)=>{const engines=activeEngines(id,routes);return engines.includes(preferences[id])?preferences[id]:engines.includes("Default")?"Default":engines[0];};
  if(!unified.has(selectedProject))selectedProject=unified.keys().next().value;
  const rows=new Map();
  function choose(id){selectedProject=id;for(const [name,row] of rows)row.style.background=name===id?"#20334b":"";showDetail(id);}
  function sharedQA(routes){
   const actual=routes.find(x=>x.b?.target_id.startsWith("test-")&&x.b.adoption);
   const legacy=routes.find(x=>x.engine==="O01");
   const sandbox=routes.find(x=>x.b?.target_id.startsWith("test-"));
   const observed=actual||legacy||sandbox;
   const commit=observed?.row.cells[3].textContent;
   const status=observed?.row.dataset.routeState;
   // An adopted checkout is authoritative. Never transfer approval from a
   // different binding based solely on a matching abbreviated SHA.
   return {observed,commit,status};
  }
  function showDetail(id){
   detail.replaceChildren();const routes=unified.get(id);if(!routes)return;
   const title=document.createElement("h3");title.textContent=id;detail.appendChild(title);
   const menu=document.createElement("details");const summary=document.createElement("summary");summary.textContent=window.PCCI18n.t("Opcions del projecte");menu.appendChild(summary);const hide=styledButton(document.createElement("button"));hide.textContent=window.PCCI18n.t("Eliminar de la vista");hide.onclick=async()=>{if(await dialog("Eliminar de la vista",window.PCCI18n.t("{id} deixarà de mostrar-se a PCC. No s’elimina cap instal·lació, registre de desplegament, repositori ni dada. Les automatitzacions continuen actives.",{id}),{confirmLabel:window.PCCI18n.t("Eliminar de la vista")})){try{await saveProjectView({action:"hide",id});selectedProject=null;render();}catch(e){notice(mount,e.message,true);}}};menu.appendChild(hide);detail.appendChild(menu);
   if(!routes.some(x=>x.engine==="Default")){
    const attach=styledButton(document.createElement("button"));attach.textContent=window.PCCI18n.t("+ Afegir orquestrador");detail.appendChild(attach);
    attach.onclick=async()=>{try{
     const hosts=(await get("/api/deployer/hosts")).hosts,services=(await get("/api/deployer/git-services")).services;
     const repositories=(await Promise.all(services.map(async s=>{try{return (await get("/api/deployer/git-repositories?service_id="+encodeURIComponent(s.id))).repositories||[];}catch(_){return [];}}))).flat();
     const matchingRepo=repositories.find(x=>x.id.split("/").pop().replace(/\.git$/,"")===id)?.id;
     const source=discovered.find(p=>p.id===id)||{};
     const v=await dialog("Afegir Default Orchestrator","Configura el circuit existent. No es desplegarà res.",{fields:[{name:"git_service",label:"Servei Git",options:services.map(s=>({id:s.id,name:s.id}))},{name:"repository",label:"Repositori Git",value:matchingRepo||source.repository||source.repo||""},{name:"host_id",label:"Entorn QA",options:hosts},{name:"production_host_id",label:"Entorn PROD",options:hosts},{name:"production_branch",label:"Branca PROD",value:"main"}]});if(!v)return;
     if(v.host_id===v.production_host_id)throw Error(window.PCCI18n.t("Selecciona entorns diferents"));
     const configs=[];
     for(const [target,branch] of [["test-"+v.host_id,"qa"],["prod-"+v.production_host_id,v.production_branch]]){
      const found=await get("/api/deployer/discover-installation",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id,target_id:target})});
      if(!found.found){if(target.startsWith("prod-")){if(!await dialog("Producció encara no detectada",window.PCCI18n.t("{target} · Es registrarà només la instal·lació QA. Producció quedarà pendent de configurar; no es crearà cap sandbox ni es desplegarà res.",{target}),{confirmLabel:window.PCCI18n.t("Registrar només QA")}))return;continue;}await dialog("Instal·lació QA no detectada","No es pot adoptar una instal·lació QA no detectada.",{confirmLabel:window.PCCI18n.t("Tancar")});return;}
      const lockChoice=await dialog(window.PCCI18n.t("Bloqueig de desplegament · {target}",{target:target.replace(/^(test|prod)-/,"")}),"PCC proposa un nom propi. Si un altre orquestrador gestiona aquesta instal·lació, tots dos han d’utilitzar exactament el mateix bloqueig. Els fitxers detectats són candidats, no una prova d’ús.",{fields:[{name:"lock",label:"Bloqueig",options:[{id:found.lock,name:"PCC · "+found.lock},...found.lock_candidates.map(x=>({id:x,name:window.PCCI18n.t("Existent · {path}",{path:x})})),{id:"manual",name:window.PCCI18n.t("Un altre bloqueig…")}]}]});if(!lockChoice)return;
      if(lockChoice.lock==="manual"){const manual=await dialog("Bloqueig existent","Indica el camí confirmat per l’altre orquestrador.",{fields:[{name:"lock",label:window.PCCI18n.t("Camí del bloqueig")}]});if(!manual)return;lockChoice.lock=manual.lock;}
      const mounts=found.mounts.map(m=>m.type+" · "+m.source+" → "+m.destination).join("\n");
      const a=await dialog(window.PCCI18n.t("Instal·lació {target}",{target:target.replace(/^(test|prod)-/,"")}),window.PCCI18n.t("Configuració detectada. Revisa els mounts: {mounts} · .env: {env}.\nBloqueig seleccionat: {lock}.",{mounts,env:window.PCCI18n.t(found.env_exists?"detectat":"no detectat"),lock:lockChoice.lock}),{fields:[{name:"path",label:window.PCCI18n.t("Directori d’instal·lació"),value:found.path},{name:"compose",label:"Fitxer Compose",value:found.compose},{name:"name",label:"Projecte Docker",value:found.name},{name:"lock",label:window.PCCI18n.t("Bloqueig compartit (proposat)"),value:lockChoice.lock},{name:"persistence",label:window.PCCI18n.t("Directoris persistents (separats per comes)"),value:found.persistence.join(",")}]});if(!a)return;const coordinated=await dialog("Confirmar coordinació",window.PCCI18n.t("Abans de registrar: confirma que els altres orquestradors utilitzen {lock} o que ja no poden desplegar en aquest entorn. PCC no modifica la configuració dels altres motors.",{lock:a.lock}),{confirmLabel:window.PCCI18n.t("Coordinació confirmada")});if(!coordinated)return;configs.push({...a,target_id:target,lock_coordination_confirmed:true});
     }
     const send=(path,body)=>get("/api/deployer/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
     await send("attach-existing",{...v,id,installations:configs});notice(mount,window.PCCI18n.t("Orquestrador registrat · {id}",{id}));await render();
    }catch(e){notice(mount,e.message,true);}};
   }
   const engines=activeEngines(id,routes);const engine=effectiveEngine(id,routes);
   for(const name of [...new Set(routes.map(x=>x.engine))]){
    const detached=!engines.includes(name);
    if(!detached&&engines.length<2)continue;
    const toggle=styledButton(document.createElement("button"));toggle.textContent=window.PCCI18n.t(detached?"Reassociar {engine}":"Desvincular de PCC {engine}",{engine:name});
    toggle.onclick=async()=>{if(!await dialog(toggle.textContent,window.PCCI18n.t("{id} · Només modifica l’associació a Projectes. No atura automatitzacions externes ni elimina configuració, instal·lacions o dades.",{id}),{confirmLabel:toggle.textContent}))return;try{await saveProjectView({action:detached?"reattach":"detach",id,engine:name});await render();}catch(e){notice(mount,e.message,true);}};
    menu.appendChild(toggle);
   }
   const label=document.createElement("label");label.textContent=window.PCCI18n.t("Orquestrador per defecte");const select=document.createElement("select");for(const name of engines){const o=document.createElement("option");o.value=name;o.textContent=name;select.appendChild(o);}select.value=engine;select.className="pj-engine-select";select.style.cssText="display:block;width:100%;margin-top:6px";label.appendChild(select);detail.appendChild(label);
   select.onchange=async()=>{try{await saveProjectView({action:"select",id,engine:select.value});render();}catch(e){notice(mount,e.message,true);}};
   const actual=routes.filter(x=>x.engine==="Default");
   const activeProd=actual.find(x=>x.b?.target_id.startsWith("prod-"))?.b;
   const activeQA=actual.find(x=>x.b?.target_id.startsWith("test-"))?.b;
   if(engine==="Default"&&activeQA&&activeProd?.adoption?.commit&&activeQA.project_id===activeProd.project_id&&activeProd.adoption.branch==="main"){
    const move=styledButton(document.createElement("button"));
    move.type="button";
    move.textContent=window.PCCI18n.t("Canviar entorn de producció");
    move.onclick=async()=>{
     move.disabled=true;
     try{await moveProduction(activeProd.project_id,activeProd,activeQA,mount);}
     catch(e){notice(mount,e.message,true);}
     finally{move.disabled=false;}
    };
    menu.appendChild(move);
   }
   const git=document.createElement("div");git.textContent=window.PCCI18n.t("⑂ Repositori Git · {repo}",{repo:actual.map(x=>x.row.cells[2].textContent).join(" / ")||routes[0].row.cells[2].textContent});git.style.cssText="padding:12px;border:1px solid var(--border,#334155);border-radius:8px";detail.appendChild(git);
   for(const prod of [false,true]){
    const arrow=document.createElement("div");arrow.textContent=window.PCCI18n.t(prod?"↓ Promoció":"↓ Desplegament");arrow.style.textAlign="center";detail.appendChild(arrow);
    const route=routes.find(x=>x.engine===engine&&(prod?x.b?.target_id.startsWith("prod-"):!x.b||x.b.target_id.startsWith("test-")));
    const observed=actual.find(x=>prod?x.b.target_id.startsWith("prod-"):x.b.target_id.startsWith("test-"))||route;
    const panel=document.createElement("section");panel.style.cssText="padding:14px;border:1px solid var(--border,#334155);border-radius:8px;display:grid;gap:8px";
    const heading=document.createElement("strong");heading.textContent=(prod?"PROD":"QA")+" · "+(observed?.b?.target_id.replace(/^(test|prod)-/,"")||(prod?(productionPlans[id]?.host||window.PCCI18n.t("No verificat")):"T01"));panel.appendChild(heading);
    const status=document.createElement("div");status.textContent=observed?window.PCCI18n.t(prod?observed.row.dataset.routeState:sharedQA(routes).status)+" · "+observed.row.cells[3].textContent:window.PCCI18n.t(prod&&productionPlans[id]?"Pendent de primera instal·lació":"Sense estat verificat");panel.appendChild(status);
    if(prod&&engine==="Default"&&!observed&&actual.some(x=>x.b?.adoption)){const plan=styledButton(document.createElement("button"));plan.textContent=window.PCCI18n.t(productionPlans[id]?"Editar destinació PROD":"Assignar destinació PROD");plan.onclick=async()=>{try{const hosts=(await get("/api/deployer/hosts")).hosts.filter(x=>"test-"+x.id!==actual.find(y=>y.b?.target_id.startsWith("test-"))?.b.target_id);const v=await dialog("Destinació PROD","Només es desa la destinació. No es desplega res.",{fields:[{name:"host",label:"Entorn",options:hosts,value:productionPlans[id]?.host},{name:"branch",label:"Branca",value:productionPlans[id]?.branch||"main"}]});if(!v)return;await get("/api/deployer/production-plans",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id,...v})});render();}catch(e){notice(mount,e.message,true);}};panel.appendChild(plan);}
    detail.appendChild(panel);
   }
   const main=rows.get(id)?.cells[3]?.querySelector("button");if(main){const btn=styledButton(main.cloneNode(true));btn.onclick=()=>main.click();detail.appendChild(btn);}
  }
  for(const [id,routes] of unified){
   const row=document.createElement("tr");row.dataset.key=id;row.style.cursor="pointer";rows.set(id,row);
   const engine=effectiveEngine(id,routes);
   const shared=sharedQA(routes),qa=shared.observed,prod=routes.find(x=>x.b?.target_id.startsWith("prod-"));
   row.dataset.qaState=qa?shared.status:"No verificat";
   cell(row,id);cell(row,window.PCCI18n.t(row.dataset.qaState));cell(row,window.PCCI18n.t(prod?prod.row.dataset.routeState:productionPlans[id]?"Pendent d’instal·lació":"No verificat"));
   const actions=cell(row,"");const buttons=routes.filter(x=>x.engine===engine).flatMap(x=>Array.from(x.row.cells[5].querySelectorAll("button")));
   const qaValidated=shared.status==="Validat";
   const qaFull=qa?.b?.adoption?.commit||qa?.row.dataset.fullCommit;
   const prodFull=prod?.b?.adoption?.commit||prod?.row.dataset.fullCommit;
   const productionCurrent=qaValidated&&prod?.row.dataset.routeState==="Desplegat a producció"&&/^[a-f0-9]{40}$/.test(qaFull||"")&&qaFull===prodFull;
   const gitTip=qa?.row.cells[2].textContent.split(" · ").pop(),deployed=qa?.row.cells[3].textContent;
   const newer=!!gitTip&&/^[a-f0-9]{12}$/.test(gitTip)&&gitTip!==deployed;
   const busy=routes.some(x=>x.b?.adoption?.pending_operation||pending[x.b?.project_id||id]||[...defaultInFlight.keys()].some(k=>k.startsWith((x.b?.project_id||id)+" / ")));
   const recovery=routes.some(x=>x.b?.adoption?.last_operation?.state==="manual_recovery");
   const prodState=prod?.row.dataset.routeState;
   const prodTip=prod?.row.cells[2].textContent.split(" · ").pop();
   const knownProdTip=/^[a-f0-9]{12}$/.test(prodTip||"");
   const knownProdCommit=/^[a-f0-9]{40}$/.test(prodFull||"");
   const prodBusy=!!prod?.b?.adoption?.pending_operation||prodState==="Desplegament en curs";
   const prodError=prod?.b?.adoption?.last_operation?.state==="manual_recovery"||/Error|Recuperació pendent/i.test(prodState||"");
   row.dataset.prodState=prodError?"Error de desplegament":prodBusy?"Desplegament en curs":!prod?(productionPlans[id]?"Pendent d’instal·lació":"No verificat"):knownProdTip&&knownProdCommit&&prodTip!==prodFull.slice(0,12)?"Pendent de desplegament":productionCurrent&&!newer?"Al dia":qaValidated&&!newer&&knownProdCommit&&/^[a-f0-9]{40}$/.test(qaFull||"")&&qaFull!==prodFull?"Pendent de promoció":prodState==="Desplegat a producció"?"Versió desplegada":prodState||"No verificat";
   row.cells[2].textContent=window.PCCI18n.t(row.dataset.prodState);
   const qaRecovery=routes.some(x=>!x.b?.target_id?.startsWith("prod-")&&x.b?.adoption?.last_operation?.state==="manual_recovery");
   const available=buttons.filter(x=>!x.disabled&&!busy&&(!recovery||(!qaRecovery&&(["deploy","approve","promote"].includes(x.dataset.actionKind)))));
   const main=newer?available.find(x=>x.dataset.actionKind==="deploy"):productionCurrent&&!prodError?null:qaValidated?available.find(x=>x.dataset.actionKind==="promote"):available.find(x=>x.dataset.actionKind==="approve");
   if(!main&&engine==="Default"&&qaValidated&&!newer&&!prod&&!busy&&!recovery&&qa?.b?.adoption&&productionPlans[id]){
    const install=document.createElement("button");install.textContent=window.PCCI18n.t("Instal·lar a {target}",{target:productionPlans[id].host.toUpperCase()});
    install.onclick=async()=>{let requirements;try{requirements=await get("/api/deployer/production-requirements/"+encodeURIComponent(qa.b.project_id));}catch(e){recordRowResult(mount,qa.b.project_id+" / "+qa.b.target_id,false,e.message);return;}const v=await dialog("Primera instal·lació PROD","Es promocionarà el commit validat i es crearà una instal·lació nova. No es copiaran dades ni secrets de QA. El directori pare ha d’existir.",{confirmLabel:window.PCCI18n.t("Promocionar i instal·lar"),fields:[{name:"path",label:"Directori PROD",value:qa.b.adoption.path,hint:requirements.destination.path?"Disponible a PROD":"Directori no disponible; modifica’l",required:true},{name:"name",label:"Projecte Docker",value:qa.b.adoption.name,hint:requirements.destination.name?"Disponible a PROD":"Nom ocupat; modifica’l",required:true},...requirements.fields.map(f=>({name:"env_"+f.key,label:f.key,value:f.value,secret:f.secret,hint:f.hint,placeholder:"<your-value-here>",required:true}))]});if(!v)return;const env=requirements.fields.map(f=>f.key+"="+(f.secret?JSON.stringify(v["env_"+f.key]):v["env_"+f.key])).join("\n");const key=qa.b.project_id+" / prod-"+productionPlans[id].host;beginDefaultOperation(mount,key,"Primera instal·lació PROD");try{const accepted=await get("/api/deployer/install-production",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({path:v.path,name:v.name,env,id:qa.b.project_id,commit:qaFull,confirmed:true})});adoptedTracking.set(key,{project:qa.b.project_id,target:accepted.target,commit:qaFull});scheduleOperationRefresh();}catch(e){finishDefaultOperation(mount,key,false,e.message);}};
    actions.appendChild(install);
   }else if(main){const btn=main.cloneNode(true);btn.onclick=e=>{e.stopPropagation();main.click();};actions.appendChild(btn);}else actions.textContent=window.PCCI18n.t(recovery?"Recuperació pendent":busy?"En curs":productionCurrent&&!newer?"Al dia":"Sense acció disponible");
   row.onclick=()=>choose(id);body.appendChild(row);
   const result=rowResults.get(id)||routes.map(x=>rowResults.get(x.b?.project_id)).find(Boolean);const error=recovery||result?.success===false||routes.some(x=>/Error|Recuperació pendent|Estat no disponible/i.test(x.row.dataset.routeState||""));const status=error?"red":busy||newer||!qaValidated||!productionCurrent||actions.querySelector("button")?"yellow":"green";row.dataset.projectStatus="true";row.dataset.status=status;row.dataset.qaValidated=String(qaValidated);row.cells[0].prepend(projectLed(status));row.hidden=!projectMatches(row);if(result&&!busy&&!actions.querySelector("button"))paintRowResult(row,result);
   if(busy){const active=routes.find(x=>x.b?.adoption?.pending_operation);if(active){const b=active.b;adoptedTracking.set(b.project_id+" / "+b.target_id,{project:b.project_id,target:b.target_id,commit:b.adoption.pending_operation.commit});}const local=[...defaultInFlight.entries()].find(([k])=>routes.some(x=>k.startsWith((x.b?.project_id||id)+" / ")));paintProjectProgress(row,id+" · "+(local?.[1].action|| (active?window.PCCI18n.t("Desplegant a {target}",{target:targetLabel(active.b)}):window.PCCI18n.t("Operació en curs"))));}
  }
  if(snapshotOnly)return Array.from(body.rows).map(row=>{const action=row.cells[3]?.querySelector("button");const label=row.dataset.key||row.cells[0].textContent.trim();const qa=row.dataset.qaState,prod=row.dataset.prodState;return {id:label,label,qa,prod,value:qa+" · "+prod,status:row.dataset.status==="green"?"OK":row.dataset.status==="red"?"Crític":"Avís",actions:action?[action.textContent]:[]};});
  table.appendChild(body);wrapper.appendChild(table);
  const layout=document.createElement("div");layout.style.cssText="display:grid;grid-template-columns:minmax(0,1.4fr) minmax(300px,1fr);gap:14px;align-items:start";layout.append(wrapper);if(unified.size){layout.appendChild(detail);choose(selectedProject);}else{layout.style.gridTemplateColumns="minmax(0,1fr)";}draft.appendChild(layout);
  if(Object.keys(pending).length){const refreshPending=document.createElement("button");refreshPending.type="button";refreshPending.textContent=window.PCCI18n.t("Actualitzar operacions");refreshPending.onclick=render;draft.appendChild(refreshPending);}
  scheduleOperationRefresh();
  const note=document.createElement("p");note.className="pj-muted";note.textContent=window.PCCI18n.t("Accions segons l'orquestrador assignat i els permisos retornats pel backend. Sense promoció automàtica.");draft.appendChild(note);
  const labPanel=document.createElement("section");labPanel.style.cssText="margin-top:18px;padding:16px;border:1px solid var(--border,#334155);border-radius:10px;display:grid;gap:10px";
  const labTitle=document.createElement("h3");labTitle.textContent=window.PCCI18n.t("Default Deployer · Laboratori QA");labTitle.style.margin="0";labPanel.appendChild(labTitle);
  if(!statuses.some(entry=>entry.binding.project_id==="test-qa-suite-default-lab"&&entry.binding.target_id==="test-qa")){
   const candidate=document.createElement("p");candidate.className="pj-muted";candidate.style.margin="0";candidate.setAttribute("role","status");let candidateStatus="unavailable",physicalStatus="not_checked",contract={};
   try{const preview=await get("/api/deployer/lab-candidate");candidateStatus=preview.status;physicalStatus=preview.physical_isolation;contract=preview;}catch(_){}
   const labels={not_configured:window.PCCI18n.t("Default Deployer pendent de configuració"),compatible:window.PCCI18n.t("Configuració compatible (validació de rutes lèxica)"),conflict:window.PCCI18n.t("Conflicte amb la configuració existent"),registered:window.PCCI18n.t("Binding registrat però absent de l’inventari"),unavailable:window.PCCI18n.t("Validació no disponible")};
   candidate.textContent=window.PCCI18n.t("Laboratori candidat: qa-suite-default-lab · {state} · {status}",{state:candidateStatus==="registered"?window.PCCI18n.t("Inventari inconsistent · Sense accions de desplegament"):window.PCCI18n.t("No registrat · Sense accions de desplegament"),status:labels[candidateStatus]||labels.unavailable});const physicalLabels={verified:window.PCCI18n.t("Directoris verificats (comprovació puntual)"),not_verified:window.PCCI18n.t("Aïllament físic no verificat"),not_checked:window.PCCI18n.t("Aïllament físic no comprovat")};
   candidate.textContent+=" · "+(physicalLabels[physicalStatus]||physicalLabels.not_checked)+" · "+window.PCCI18n.t("Registre desactivat");labPanel.appendChild(candidate);
   const controls=document.createElement("div");controls.className="pj-muted";controls.style.cssText="display:flex;flex-wrap:wrap;gap:8px;align-items:center";
   const explanation=document.createElement("p");explanation.textContent=window.PCCI18n.t("Autorització explícita necessària · Registre i recuperació encara no habilitats");explanation.style.cssText="flex-basis:100%;margin:0";controls.appendChild(explanation);
   for(const label of [window.PCCI18n.t("Autoritzar registre"),window.PCCI18n.t("Registrar laboratori"),window.PCCI18n.t("Recuperar configuració")]){
    const button=document.createElement("button");button.type="button";button.disabled=true;button.textContent=label;styledButton(button);button.style.opacity=".45";controls.appendChild(button);
   }
   const simulation=document.createElement("button");simulation.type="button";simulation.textContent=window.PCCI18n.t("Simular registre i recuperació");
   const allowedSimulation=!(contract.simulation_enabled!==true||contract.registration_enabled!==false||contract.recovery_enabled!==false||contract.authorization?.state!=="disabled");
   simulation.disabled=!allowedSimulation||simulationRunning;styledButton(simulation);
   const output=document.createElement("div");output.style.cssText="flex-basis:100%;margin-top:4px";output.setAttribute("role","status");output.setAttribute("aria-live","polite");
   simulation.onclick=async()=>{
    if(simulationRunning||!allowedSimulation)return;
    simulationRunning=true;simulationResult=null;simulation.disabled=true;paintSimulation(output);
    try{
     const result=await get("/api/deployer/lab-simulation",{method:"POST"});
     if(result.status!=="succeeded"||result.mode!=="synthetic_transaction"||result.filesystem_transaction_checked!==true||result.temporary_isolation_checked!==true||result.restored_exactly!==true||result.registered!==false||result.deployable!==false)throw Error(window.PCCI18n.t("Resultat no confirmat"));
     const phases={candidate_validated:window.PCCI18n.t("Candidat validat"),temporary_isolation_verified:window.PCCI18n.t("Aïllament temporal verificat"),backup_verified:window.PCCI18n.t("Backup verificat"),atomic_registration_verified:window.PCCI18n.t("Escriptura atòmica verificada"),recovery_verified:window.PCCI18n.t("Recuperació exacta"),cleanup_completed:window.PCCI18n.t("Directori temporal eliminat")};
     if(!Array.isArray(result.steps)||result.steps.join(",")!==Object.keys(phases).join(","))throw Error(window.PCCI18n.t("Fases incompletes"));
     simulationResult={steps:result.steps.map(step=>phases[step])};
    }catch(error){simulationResult={error:error.message};}
    finally{simulationRunning=false;paintSimulation(output);simulation.disabled=!allowedSimulation;if(!output.isConnected)render();}
   };
   controls.prepend(simulation);controls.append(output);paintSimulation(output);
   labPanel.appendChild(controls);
  }
  if(!defaultConfigured){const msg=document.createElement("p");msg.className="pj-muted";msg.setAttribute("role","status");msg.textContent=window.PCCI18n.t("Default Deployer no configurat: els laboratoris només apareixeran a la taula de projectes actius després de registrar un binding en un sandbox aprovat. No es creen projectes de prova automàticament.");labPanel.appendChild(msg);}

  // Commit only changed rows and chrome after all asynchronous reads finish.
  if(mount.isConnected&&!adoptedTracking.size&&!defaultInFlight.size){mount.replaceChildren(...draft.childNodes);refreshAfterOperation=false;}else if(mount.isConnected&&!mount.querySelector("table")){mount.replaceChildren(...draft.childNodes);}
  scheduleOperationRefresh();

 }catch(e){if(!mount.querySelector("table")&&!defaultInFlight.size)notice(mount,window.PCCI18n.t("Actualització no disponible: {error}",{error:e.message}),true);}
 finally{rendering=false;}
}
let overviewProjectCache=null,overviewProjectAt=0;
window.readOverviewDeploymentRows=async function(){if(overviewProjectCache&&Date.now()-overviewProjectAt<60000)return overviewProjectCache;const result=await render(true);if(!Array.isArray(result))return [{id:"unknown",label:window.PCCI18n.t("Projectes"),value:"No verificat",status:"Desconegut"}];overviewProjectCache=result;overviewProjectAt=Date.now();return result;};
window.readOverviewProjectActions=async function(){const rows=await window.readOverviewDeploymentRows();return rows.filter(r=>r.id==="unknown"||r.actions?.length).map(r=>r.id==="unknown"?r:{...r,value:r.actions[0],summary:r.actions[0],status:"Avís"});};
window.renderDevProjectsPage=function(){
 document.getElementById("title").textContent=window.PCCI18n.t("Projectes");
 document.getElementById("subtitle").textContent=window.PCCI18n.t("Projectes · Git → QA → Validació → Producció");
 document.getElementById("summary").textContent=window.PCCI18n.t("Gestió del cicle de desplegament");
 const content=document.getElementById("content");
 if(content.querySelector("#pcc-default-qa")){render();return;}
 content.replaceChildren();
 const panel=document.createElement("section");panel.id="pcc-default-qa";panel.className="pj-card";panel.style.cssText="padding:18px;border:1px solid var(--border,#334155);border-radius:12px";content.appendChild(panel);render();
};

let projectRefreshAt=0;
window.refreshProjectsBackground=async function(){if(rendering||Date.now()-projectRefreshAt<15000||document.querySelector("dialog[open]"))return;projectRefreshAt=Date.now();if(document.getElementById("pcc-default-qa"))await render();else await window.readOverviewDeploymentRows();};
window.renderDeploymentInfrastructure=async function(){
 const mount=document.getElementById("deploymentInfrastructure");if(!mount)return;
 mount.replaceChildren();
 try{
 const services=(await get("/api/deployer/git-services")).services;
 const environments=(await get("/api/deployer/environments")).environments;
 const section=(title,rows)=>{const h=document.createElement("h3");h.textContent=window.PCCI18n.t(title);mount.appendChild(h);for(const value of rows){const p=document.createElement("p");p.textContent=value;mount.appendChild(p);}};
 section("Serveis Git",services.map(x=>x.id+" · "+x.url+" · "+Object.keys(x.identities||{}).join(", ")+" · "+Object.entries(x.bindings||{}).map(([e,i])=>e+": "+i).join(", ")));
 const post=async(path,v)=>{await get("/api/deployer/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(v)});await window.renderDeploymentInfrastructure();};
 const action=(label,fn)=>{const b=document.createElement("button");b.textContent=label;mount.appendChild(styledButton(b));b.onclick=async()=>{try{await fn();}catch(e){notice(mount,e.message,true);}};};
 action(window.PCCI18n.t("Afegir servei Git"),async()=>{const v=await dialog("Servei Git",window.PCCI18n.t("Configura el servei sense credencials."),{fields:[{name:"id",label:"Servei",options:[{id:"forgejo",name:"Forgejo"},{id:"github",name:"GitHub"}]},{name:"url",label:"URL SSH o HTTPS"}]});if(v)await post("git-services",v);});
 section("Identitats Git",services.flatMap(s=>Object.keys(s.identities||{}).map(i=>s.id+" · "+i)));
 for(const s of services){
 action(window.PCCI18n.t("Afegir identitat · {id}",{id:s.id}),async()=>{if(s.url.startsWith("ssh:")){const ids=Object.keys(s.identities||{});if(!ids.length)throw Error(window.PCCI18n.t("Cal una identitat Git amb clau de servidor verificada"));
const repos=(await get("/api/deployer/git-repositories?service_id="+encodeURIComponent(s.id))).repositories;
const v=await dialog(window.PCCI18n.t("Nova identitat SSH"),window.PCCI18n.t("PCC genera i conserva la clau privada. Reutilitza la confiança del servidor Git existent."),{fields:[{name:"identity",label:window.PCCI18n.t("Nom de la identitat")},{name:"trust_identity",label:window.PCCI18n.t("Identitat amb servidor verificat"),options:ids.map(id=>({id,name:id}))},{name:"repository",label:window.PCCI18n.t("Repositori de prova (només lectura)"),options:[...repos,{id:"manual",name:window.PCCI18n.t("Introduir un altre repositori…")}]},{name:"role",label:window.PCCI18n.t("Funció"),options:[{id:"promoter",name:window.PCCI18n.t("Promoció")},{id:"deploy",name:window.PCCI18n.t("Desplegament")}]}]});if(!v)return;
const send=(path,body)=>get("/api/deployer/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
if(v.repository==="manual"){const manual=await dialog(window.PCCI18n.t("Repositori de prova"),window.PCCI18n.t("Obre un repositori del servei Git, prem Clone/Clonar, selecciona SSH i copia l’URL completa. No es modificarà el repositori."),{fields:[{name:"repository",label:"URL SSH",value:s.url+"/"}]});if(!manual)return;v.repository=manual.repository.trim();}
const key=await send("git-identities/prepare",{id:s.id,identity:v.identity,trust_identity:v.trust_identity});
if(!await dialog(window.PCCI18n.t("Registrar clau pública"),window.PCCI18n.t("A Forgejo o GitHub, entra amb l’usuari corresponent i afegeix aquesta clau a Settings → SSH Keys. Selecciona i copia la clau completa: {key}",{key:key.public_key}),{confirmLabel:window.PCCI18n.t("Clau registrada · Verificar")}))return;
await send("git-identities/confirm",{id:s.id,identity:v.identity,repository:v.repository,promoter:v.role==="promoter"});notice(mount,window.PCCI18n.t("Identitat verificada i desada. La lectura està confirmada; l’escriptura es comprovarà en promocionar."),false);await window.renderDeploymentInfrastructure(mount);return;}if(location.protocol!=="https:"){notice(mount,"Cal HTTPS per introduir un token.",true);return;}const v=await dialog("Identitat HTTPS",window.PCCI18n.t("Credencial independent de l’entorn."),{fields:[{name:"identity",label:window.PCCI18n.t("Identitat")},{name:"username",label:window.PCCI18n.t("Usuari")},{name:"token",label:"Token",secret:true}]});if(v)await post("git-identities",{id:s.id,...v});});
 }

 section(window.PCCI18n.t("Entorns de desplegament"),environments.map(x=>x.id+" · "+x.address+" · "+x.user));
 for(const s of services){const ids=Object.keys(s.identities||{});if(ids.length)action(window.PCCI18n.t("Identitat de promoció · {id} · {identity}",{id:s.id,identity:s.promoter||window.PCCI18n.t("No assignada")}),async()=>{const v=await dialog(window.PCCI18n.t("Identitat de promoció Git"),window.PCCI18n.t("Identitat amb permís d’escriptura, independent dels deployers."),{fields:[{name:"identity",label:window.PCCI18n.t("Identitat"),options:ids.map(id=>({id,name:id}))}]});if(v)await post("git-promoters",{id:s.id,...v});});}
 for(const s of services){const ids=Object.keys(s.identities||{});if(ids.length&&environments.length)action(window.PCCI18n.t("Assignar identitat a entorn · {id}",{id:s.id}),async()=>{const v=await dialog(window.PCCI18n.t("Assignar identitat Git"),window.PCCI18n.t("Selecciona una identitat existent."),{fields:[{name:"environment",label:"Entorn",options:environments.map(x=>({id:x.id,name:x.id}))},{name:"identity",label:window.PCCI18n.t("Identitat"),options:ids.map(id=>({id,name:id}))}]});if(v)await post("git-bindings",{id:s.id,...v});});}
 const installationInventory=await get("/api/deployer/inventory");
 section("Instal·lacions de projectes",[]);
 for(const b of installationInventory.bindings||[]){
  const line=document.createElement("div");line.style.cssText="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:8px 0";mount.appendChild(line);
  const label=document.createElement("span");label.textContent=b.project_id+" · "+b.target_id;line.appendChild(label);
  const edit=styledButton(document.createElement("button"));edit.textContent=window.PCCI18n.t(b.adoption?"Editar adopció":"Adoptar instal·lació");line.appendChild(edit);
  edit.onclick=async()=>{try{const a=b.adoption||{};const v=await dialog("Adoptar instal·lació existent",window.PCCI18n.t("{target} · Només lectura del servidor; no desplega.",{target:b.target_id}),{confirmLabel:window.PCCI18n.t("Verificar i desar"),fields:[{name:"path",label:"Directori",value:a.path||""},{name:"compose",label:"Fitxer Compose",value:a.compose||"compose.yml"},{name:"name",label:"Projecte Docker",value:a.name||""},{name:"lock",label:window.PCCI18n.t("Bloqueig compartit"),value:a.lock||""},{name:"persistence",label:window.PCCI18n.t("Directoris persistents (separats per comes)"),value:(a.persistence||[]).join(",")}]});if(v)await post("adoption",{...v,project_id:b.project_id,target_id:b.target_id});}catch(e){notice(mount,e.message,true);}};
  if(b.adoption){const check=styledButton(document.createElement("button"));check.textContent=window.PCCI18n.t("Comprovar instal·lació");line.appendChild(check);check.onclick=async()=>{try{const result=await get(endpoint(b.project_id,b.target_id)+"/adopted-preflight",{method:"POST"});notice(mount,window.PCCI18n.t("Instal·lació compatible · {target} · {commit}",{target:b.target_id,commit:result.commit.slice(0,12)}));}catch(e){notice(mount,e.message,true);}};}
 }
 action(window.PCCI18n.t("Afegir entorn"),async()=>{
 const v=await dialog(window.PCCI18n.t("Afegir entorn"),window.PCCI18n.t("Indica la connexió existent. No es modificarà el servidor."),{fields:[{name:"id",label:"Identificador"},{name:"address",label:"IP"},{name:"user",label:"Usuari SSH existent"}]});if(!v)return;
 v.id=v.id.trim().toLowerCase();v.address=v.address.trim();v.user=v.user.trim();
 if(!/^[a-z][a-z0-9-]{1,24}$/.test(v.id))throw Error(window.PCCI18n.t("Identificador invàlid"));
 const send=(path,body)=>get("/api/deployer/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
 const key=await send("environments/discover-key",{address:v.address});
 if(!await dialog(window.PCCI18n.t("Verificar identitat del servidor"),window.PCCI18n.t("Compara aquesta empremta amb la del servidor (ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub). {fingerprint}",{fingerprint:key.fingerprint}),{confirmLabel:window.PCCI18n.t("Empremta verificada")}))return;
 v.known_hosts=key.known_hosts;
 let credentials=(await get("/api/deployer/environment-credentials")).credentials;
 const choice=await dialog(window.PCCI18n.t("Connexió SSH"),window.PCCI18n.t("Reutilitza una clau o importa-la localment. Genera una clau només si cal."),{fields:[{name:"mode",label:window.PCCI18n.t("Connexió"),options:[...credentials,{id:"import",name:window.PCCI18n.t("Importar clau existent")},{id:"new",name:window.PCCI18n.t("Generar clau nova")}]}]});if(!choice)return;
 if(choice.mode==="import"){
 const name=await dialog(window.PCCI18n.t("Importar identitat"),window.PCCI18n.t("Importació local: la clau privada no passa pel navegador."),{fields:[{name:"id",label:window.PCCI18n.t("Nom de la identitat")}]});if(!name)return;
 if(!/^[a-z][a-z0-9-]{1,24}$/.test(name.id))throw Error(window.PCCI18n.t("Identificador invàlid"));
 const command="docker compose exec -T control-center python -c 'import sys; from app.deployer_environments import import_ssh_identity; print(import_ssh_identity(sys.argv[1],sys.stdin.read()))' "+name.id+" < /PATH/TO/EXISTING_KEY";
 if(!await dialog(window.PCCI18n.t("Importar al PCC"),window.PCCI18n.t("Executa des del directori Compose de PCC, substituint el camí per la clau SSH existent. No utilitzis una clau Git."),{confirmLabel:"Importada",fields:[{name:"command",label:"Comanda",value:command}]}))return;
 choice.mode="credential:deployer-ssh/"+name.id;
 }
 if(choice.mode==="new"){
 const prepared=await send("environments/prepare",v);
 if(!await dialog(window.PCCI18n.t("Autoritzar clau nova"),window.PCCI18n.t("Només si no disposes d’una connexió existent. Aquesta comanda afegeix una clau a l’usuari indicat."),{confirmLabel:"Verificar",fields:[{name:"command",label:window.PCCI18n.t("Comanda al servidor"),value:prepared.command}]}))return;
 await send("environments/confirm",{id:v.id});
 }else{
 const payload={...v,credential_ref:choice.mode};
 const result=await send("environments/reuse",payload);
 const report=["ssh","docker","compose"].map(k=>k+": "+(result.checks[k]===true?"OK":result.checks[k]===false?window.PCCI18n.t("No disponible"):window.PCCI18n.t("No comprovat"))).join(" · ");
 if(!result.ok){await dialog(window.PCCI18n.t("Entorn no registrat"),window.PCCI18n.t("{report} · Cal una connexió SSH amb accés Docker existent. No s’ha modificat el servidor.",{report}),{confirmLabel:window.PCCI18n.t("Tancar")});notice(mount,window.PCCI18n.t("{report} · Entorn no registrat",{report}),true);return;}
 if(!await dialog(window.PCCI18n.t("Entorn compatible"),report,{confirmLabel:window.PCCI18n.t("Desar")}))return;
 if(!(await send("environments/reuse",{...payload,save:true})).saved)throw Error(window.PCCI18n.t("Entorn no desat"));
 }
 const registered=(await get("/api/deployer/environments")).environments.some(e=>e.id===v.id);
 if(!registered)throw Error(window.PCCI18n.t("Entorn no registrat: {id}",{id:v.id}));
 await window.renderDeploymentInfrastructure();
 notice(mount,window.PCCI18n.t("Entorn registrat correctament: {id}",{id:v.id}));
 });

 }catch(e){notice(mount,e.message,true);}
};
})();
