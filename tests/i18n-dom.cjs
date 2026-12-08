/* Runtime DOM regression for persisted official widgets and Settings.
 * The fixture scripts are extracted from the shipped backend, not reimplemented.
 * jsdom is a CI-only dependency; nothing is added to the deployed application.
 */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {JSDOM,VirtualConsole}=require("jsdom");
const read=file=>fs.readFileSync(path.join(__dirname,"..",file),"utf8");
const source=read("static/js/control-center.js");
const i18n=read("static/js/i18n.js");
const backend=read("app/overview_widgets.py");
function section(start,end){
  const a=source.indexOf(start),b=source.indexOf(end,a+start.length);
  assert.ok(a>=0&&b>a,start);
  return source.slice(a,b);
}
const appLine=backend.split("\n").find(line=>line.startsWith("OFFICIAL_WIDGETS = json.loads("));
const original=JSON.parse(JSON.parse(appLine.slice("OFFICIAL_WIDGETS = json.loads(".length,-1)));
const scriptFromLine=line=>JSON.parse(line.slice(line.indexOf('"js":')+5,-1));
const legacyRates=scriptFromLine(backend.split("\n").find(line=>line.includes("const points=new Map();")));
const legacySSL=scriptFromLine(backend.split("\n").find(line=>line.includes("n.textContent=r.label;v.textContent=r.value;")));
const currentRatesLine=backend.split("\n").find(line=>line.includes("const io=pcc.provider==='overview.io'"));
const currentRates=JSON.parse(currentRatesLine.slice(currentRatesLine.indexOf(" = ")+3));
const errors=[];
const virtualConsole=new VirtualConsole();
virtualConsole.on("jsdomError",error=>errors.push(error));
const dom=html=>new JSDOM(html,{url:"https://pcc.example.invalid/",runScripts:"dangerously",virtualConsole});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const locales=["ca","en","es","gl","eu"];
const host=dom("<main id='content'></main>");
const w=host.window;
w.eval(i18n);
w.eval(section("function esc(value){","function bytes(v){"));
w.eval(section("function overviewWidgetTitle(widget){","function overviewBackupAge("));
w.eval(section("function overviewWidgetValueText(","function overviewWidgetInstanceId("));
w.eval(section("function proxmoxSetupPanelHtml(","function bindSetupDefaultEditing("));
w.eval(section("function setupLocalizedText(","function managedHostCurrentStep("));
w.onboardingMode="automatic";
const i=w.PCCI18n;

function fixture(provider,script,rows,extra={}){
  const id=extra.id||provider;
  const widget={id,provider,title:"Custom title",html:"<main></main>",css:"",js:script,selection:extra.selection||[],...extra};
  // Keep the legacy script distinct from the current catalog: exercise the
  // compatibility path rather than silently replacing it with a new template.
  const official={...widget,id:provider,title:"Default title",js:provider==="overview.io"||provider==="overview.traffic"?currentRates:""};
  w.overviewCache={widget_catalog:[official]};
  const model={zones:[{id:"persisted-instance",config:{widget},widgets:rows}]};
  w.overviewActiveModel=()=>model;
  w.document.getElementById("content").innerHTML='<iframe data-programmable-widget="persisted-instance"></iframe>';
  const before=JSON.stringify(widget),rawRows=JSON.stringify(rows);
  w.mountProgrammableWidgets();
  const frame=w.document.querySelector("iframe");
  assert.ok(frame.srcdoc.includes(script),"persisted widget source was rewritten");
  assert.equal(w.overviewWidgetTitle(widget),"Custom title");
  assert.equal(JSON.stringify(widget),before,"saved widget modified");
  assert.equal(JSON.stringify(rows),rawRows,"raw provider data modified");
  return {inner:dom(frame.srcdoc),rawRows,rows,widget,frame,model};
}
async function run(){
  await tick();
  for(const locale of locales){
    i.setLocale(locale);
    // App status: execute the legacy template including its original health
    // comparison and click action. An app name equal to a translation key must
    // remain untouched.
    const appRows=[{id:"201/demo",label:"En execució",value:"En execució",status:"En execució"}];
    const app=fixture("apps.status",original["apps.status"].js.replace("const root=document","const root = document"),appRows,{selection:["201/demo"]});
    await tick();
    const appDoc=app.inner.window.document;
    assert.equal(appDoc.querySelector("button strong").textContent,"En execució",locale+" app name");
    assert.equal(appDoc.querySelector("button small").textContent,"● "+i.t("En execució"),locale+" running");
    assert.equal(appDoc.querySelector("button small").className,"good");
    const messages=[];
    app.inner.window.addEventListener("message",e=>messages.push(e.data));
    appDoc.querySelector("button").click();
    await new Promise(resolve=>setTimeout(resolve,10));
    assert.ok(messages.some(x=>x.type==="pcc-widget-navigate"&&x.id==="201/demo"),"navigation");
    const next=[{...appRows[0],value:"Aturada",status:"Aturada"}];
    app.inner.window.dispatchEvent(new app.inner.window.MessageEvent("message",{source:app.inner.window,data:{type:"pcc-widget-data",rows:next}}));
    await tick();
    assert.equal(appDoc.querySelector("button small").textContent,"● "+i.t("Aturada"));
    assert.equal(appDoc.querySelector("button small").className,"bad");
    assert.equal(JSON.stringify(appRows),app.rawRows);
    app.inner.window.close();

    for(const provider of ["overview.io","overview.traffic"]){
      // A whitespace variation is representative of older persisted scripts
      // not recognized by the historical exact-source upgrade heuristics.
      const legacy=legacyRates.replace("const points=new Map()","const points = new Map()");
      const f=fixture(provider,legacy,[{id:"nic0",label:"Lectura",status:"OK",value:"0.25 MiB/s · 0.50 MiB/s",rates:[262144,524288],history:[]}]);
      await tick();
      const doc=f.inner.window.document;
      const labels=Array.from(doc.querySelectorAll(".pair .muted"),x=>x.textContent);
      const keys=provider==="overview.io"?["Lectura","Escriptura"]:["↓ Recepció","↑ Enviament"];
      for(const key of keys)assert.ok(labels.includes(i.t(key)),locale+" "+provider+" "+key);
      assert.ok(Array.from(doc.querySelectorAll("main > span"),x=>x.textContent).includes(i.t("Suma dels elements seleccionats")));
      assert.equal(doc.querySelector(".detail span").textContent,"Lectura","interface name is data");
      assert.ok(doc.querySelector(".pair b").textContent.length);
      f.inner.window.close();
    }

    const sslRows=[{id:"example.test",label:"example.test",value:"21 dies",status:"Avís"},{id:"expired.test",label:"expired.test",value:"Caducat",status:"Crític"},{id:"missing.test",label:"missing.test",value:"Sense certificat",status:"Avís"},{id:"one.test",label:"one.test",value:"1 dies",status:"Avís"}];
    const ssl=fixture("overview.ssl",legacySSL.replace("const root=document","const root = document"),sslRows);
    await tick();
    const sslDoc=ssl.inner.window.document;
    assert.deepEqual(Array.from(sslDoc.querySelectorAll("header span"),x=>x.textContent),[i.t("{count} dies",{count:21}),i.t("Caducat"),i.t("Sense certificat"),i.t("{count} dia",{count:1})],locale+" SSL");
    assert.equal(sslDoc.querySelector("header strong").textContent,"example.test");
    assert.equal(sslDoc.querySelector("header span").className,"warn");
    assert.equal(JSON.stringify(sslRows),ssl.rawRows);
    ssl.inner.window.close();

    // Verify the visible Settings content, not the Catalan keys in attributes.
    const journey={setup:{setup_required:false},prominent:false,items:[
      {id:"proxmox",label:"Proxmox",summary:"Connectat",state:"ready"},
      {id:"containers",label:"Containers",summary:"Ready · 13 recursos",state:"ready"},
      {id:"apps",label:"Apps",summary:"Ready · 6 Managed App Host",summary_key:"Ready · {count} Managed App Host",summary_params:{count:6},state:"ready",optional:true,action:"managed_app_host"},
      {id:"network",label:"Xarxa",summary:"Disponible",state:"ready",optional:true},
      {id:"proxy",label:"Proxy / Dominis",summary:"Disponible",state:"ready",optional:true},
      {id:"disks",label:"Discos",summary:"Disponible",state:"ready"}
    ]};
    const content=w.document.getElementById("content");
    content.innerHTML=w.systemSetupHtml(journey);
    i.apply();
    assert.equal(content.querySelector("h2").textContent,i.t("Estat i capacitats del sistema"));
    assert.equal(content.querySelector(".overview-progress-state").textContent,i.t("Nucli preparat"));
    const summaries=Array.from(content.querySelectorAll(".overview-journey-item > div:first-of-type > span"),x=>x.textContent);
    assert.ok(summaries.includes(i.t("Ready · {count} recursos",{count:13})),locale+" containers");
    assert.ok(summaries.includes(i.t("Ready · {count} Managed App Host",{count:6})),locale+" apps");
    assert.ok(Array.from(content.querySelectorAll(".overview-journey-item strong"),x=>x.textContent).includes(i.t("Xarxa")));
    assert.equal(content.querySelector("[data-open-managed-host-workspace]").textContent,i.t("Gestionar hosts"));
    assert.ok(Array.from(content.querySelectorAll(".overview-journey-item em"),x=>x.textContent).includes(i.t("Necessari")));

    // A locale change on the existing DOM must preserve input contents.
    content.innerHTML=w.systemSetupHtml({setup:{setup_required:true},prominent:true,items:[]});
    const input=content.querySelector("#setupAdminPassword");
    input.value="fixture-not-a-real-secret";
    const nextLocale=locales[(locales.indexOf(locale)+1)%locales.length];
    i.setLocale(nextLocale);
    assert.equal(content.querySelector("#setupAdminPassword"),input);
    assert.equal(input.value,"fixture-not-a-real-secret");
    assert.equal(content.querySelector("h2").textContent,i.t("Connecta Proxmox"));
  }
  // Exercise the real setup panel and URL draft bindings, without persisting secrets.
  w.eval(section("function bindSetupDefaultEditing(","// Mark the original key"));
  const setupContent=w.document.getElementById("content");
  const suggestion={proxmox_url_suggestion:"https://192.0.2.1:8006"};
  for(const mode of ["automatic","manual"]){
    delete w.proxmoxSetupPanelHtml.urlDraft;
    w.onboardingMode=mode;
    setupContent.innerHTML=w.proxmoxSetupPanelHtml(suggestion);
    const field=setupContent.querySelector('input[type="url"]');
    assert.equal(field.value,suggestion.proxmox_url_suggestion);
    w.bindSetupDefaultEditing(setupContent);
    field.value="https://198.51.100.1:8006";
    field.dispatchEvent(new w.Event("input"));
    w.onboardingMode=mode==="automatic"?"manual":"automatic";
    setupContent.innerHTML=w.proxmoxSetupPanelHtml(suggestion);
    assert.equal(setupContent.querySelector('input[type="url"]').value,field.value);
    delete w.proxmoxSetupPanelHtml.urlDraft;
    setupContent.innerHTML=w.proxmoxSetupPanelHtml({...suggestion,providers:{proxmox:{url:"https://203.0.113.1:8006"}}});
    assert.equal(setupContent.querySelector('input[type="url"]').value,"https://203.0.113.1:8006");
  }
  delete w.proxmoxSetupPanelHtml.urlDraft;
  w.onboardingMode="automatic";
  w.eval(section("function setGlobalConnectionStatus(","async function refreshGlobalState("));
  const connection=w.document.createElement("span");
  connection.id="globalStatus";
  w.document.body.prepend(connection);
  for(const [status,available,active,label,ready] of [
    ["setup_required",false,true,"Setup pendent",false],
    ["complete",true,false,"Connectat",true],
    ["complete",false,false,"No disponible",false],
    ["recovery_required",false,true,"Recovery",false],
  ]){
    w.setupStatusCache={status,providers:{proxmox:{available}}};
    w.onboardingActive=active;
    w.updateGlobalConnectionStatus();
    assert.equal(connection.classList.contains("provider-ready"),ready);
    for(const locale of locales){
      i.setLocale(locale);
      assert.equal(connection.textContent,i.t(label));
    }
  }
  w.setGlobalConnectionStatus("Connectat",true);
  w.setGlobalConnectionStatus("Error de connexió");
  assert.equal(connection.classList.contains("provider-ready"),false);
  connection.remove();
  // Both successful credential paths use the same uncached completion routine.
  assert.match(section("async function saveOnboardingProxmox(","async function bootstrapOnboardingProxmox("),/await finishProxmoxOnboarding\(\)/);
  assert.match(section("async function bootstrapOnboardingProxmox(","function proxmoxSetupPanelHtml("),/await finishProxmoxOnboarding\(\)/);
  w.eval(section("async function finishProxmoxOnboarding(","function setGlobalConnectionStatus("));
  w.pageReadPending=new w.Map([["old",Promise.resolve()]]);
  w.pageReadCache=new w.Map([["/api/setup/status",{stale:true}],["/api/overview",{stale:true}]]);
  w.globalRefresh=Promise.resolve();
  w.featureStateCache={stale:true};
  w.overviewCache={stale:true};
  w.onboardingJourneyCache={stale:true};
  w.proxmoxSetupPanelHtml.urlDraft="https://192.0.2.1:8006";
  const completion=[];
  w.refreshGlobalState=async()=>{
    assert.equal(w.pageReadCache.size,0);
    assert.equal(w.setupStatusCache,null);
    assert.equal(w.featureStateCache,null);
    assert.equal(w.overviewCache,null);
    assert.equal(w.onboardingJourneyCache,null);
    assert.equal(w.proxmoxSetupPanelHtml.urlDraft,undefined);
    completion.push("refresh");
    return true;
  };
  w.render=async()=>{
    assert.equal(w.currentPage,"overview");
    assert.equal(setupContent.childNodes.length,0);
    completion.push("render");
  };
  await w.finishProxmoxOnboarding();
  assert.deepEqual(completion,["refresh","render"]);

  // Actual active-page header implementation, including in-place locale changes.
  w.eval(section("function featureLabel(id){","function overviewStatusLabel("));
  w.eval(section("function updateActivePageTitle(){","function setHead("));
  const heading=w.document.createElement("h1");
  heading.id="title";
  heading.dataset.i18nInitial="Overview";
  heading.textContent="Overview";
  w.document.body.prepend(heading);
  const pages={overview:"Overview",containers:"Containers",apps:"Apps",network:"Xarxa",proxy:"Proxy / Dominis",disks:"Discos",backups:"Backups",projects:"Projectes",settings:"Configuració"};
  for(const [page,key] of Object.entries(pages)){
    w.currentPage=page;
    w.updateActivePageTitle();
    assert.equal(heading.dataset.i18n,key,page);
    assert.ok(!heading.hasAttribute("data-i18n-initial"));
    for(const locale of locales){
      i.setLocale(locale);
      assert.ok(Object.hasOwn(i.catalogs[locale],key),locale+" "+key);
      assert.equal(heading.textContent,i.t(key),locale+" "+page);
      assert.equal(w.currentPage,page);
    }
  }
  heading.remove();
  // Exercise actual table and disk renderers with fixture data, rather than
  // separately reconstructing their HTML in the test.
  w.eval(section("function imageVersion(image){","function pccDisplayMessage("));
  w.eval(section("function renderAppsTable(){","async function loadAllAppUpdateAssessments("));
  w.eval(section("function storageBytes(value){","let storageView="));
  w.storageView="hardware";
  w.storageRaidExpanded=new Set();
  const diskStart=source.indexOf("async function loadDisks(){");
  const diskEnd=source.indexOf("\nlet ",diskStart);
  w.eval(source.slice(diskStart,diskEnd));
  w.appSearch="";
  w.selectedApp=null;
  w.appDetailMode="normal";
  w.normalizedAppHostFilters=()=>new Set();
  w.updateInstalledAppsSummary=()=>{};
  w.appIcon=()=>"/static/icons/app.svg";
  w.appCatalogIdentity=app=>({title:app.name});
  w.getAppHealth=()=>({status:"running"});
  w.memShort=()=> "1 GB";
  w.setHead=()=>{};
  w.currentPage="disks";
  const diskData={status:"available",pools:[],storages:[],truenas_pools:[],disks:[
    {name:"nvme1n1",type:"nvme",size:1000,health:"PASSED",role:"local-lvm · lvmthin",usage_pct:40,storage_associations:[{name:"pve",type:"LVM · assignat",used:400,total:1000}]},
    {name:"nvme2n1",type:"nvme",size:1000,health:"PASSED",role:"boot-pool · No importat",storage_associations:[{name:"boot-pool",type:"ZFS · No importat"}]}
  ]};
  const originalDisks=JSON.stringify(diskData);
  w.pageRead=async()=>({ok:true,json:async()=>diskData});
  for(const locale of locales){
    i.setLocale(locale);
    const content=w.document.getElementById("content");
    content.innerHTML='<table><tbody id="appsBody"></tbody></table>';
    w.currentAppsData={apps:[{name:"demo",ct:201,host:"T01",components:[{image:"demo:17-alpine"}]}],hosts:{}};
    w.appUpdateAssessments={"201:demo":{update_available:false,installed:"17-alpine",latest:"17-alpine"}};
    w.renderAppsTable();
    assert.equal(content.querySelector(".version").textContent,"17-alpine");
    assert.equal(content.querySelector(".update-none").textContent,i.t("✓ up to date"));
    w.appUpdateAssessments["201:demo"]={update_available:true,installed:"17-alpine",latest:"18-alpine"};
    w.renderAppsTable();
    assert.ok(content.querySelector(".table-update-link").textContent.includes("18-alpine"));
    assert.equal(content.querySelector(".version").textContent,"17-alpine");
    for(const pending of ["Pendent d’integració","Pendent d'integració","Pendent de integració"]){
      assert.equal(w.overviewWidgetValueText("overview.io",pending,i.t),i.t("Pendent d’integració"));
    }
    await w.loadDisks();
    const visible=content.textContent;
    assert.ok(visible.includes("LVM · "+i.t("assignat")),locale+" LVM association");
    assert.ok(visible.includes("boot-pool · "+i.t("No importat")),locale+" pool role");
    assert.ok(visible.includes("boot-pool · ZFS · "+i.t("No importat")),locale+" pool association");
    assert.ok(visible.includes(i.t("● POOL NO IMPORTAT")),locale+" inactive state");
    assert.equal(JSON.stringify(diskData),originalDisks);
  }
  // Real Apps URL selection: only published TCP ports, manual override and IPv6.
  w.eval(section("function getAppConfig(","function openApp("));
  w.APP_CONFIG={};
  w.currentAppsData={apps:[{ct:110,name:"demo",components:[{ports:"0.0.0.0:53->53/tcp, 0.0.0.0:8081->80/tcp, 443/tcp"}]}],hosts:{110:{ip:"192.0.2.10"}}};
  assert.equal(w.getAppConfig(110,"demo").url,"http://192.0.2.10:8081");
  w.currentAppsData.hosts[110].ip="2001:db8::1";
  assert.equal(w.getAppConfig(110,"demo").url,"http://[2001:db8::1]:8081");
  w.APP_CONFIG["110:demo"]={url:"https://manual.example"};
  assert.equal(w.getAppConfig(110,"demo").url,"https://manual.example");
  w.APP_CONFIG={};
  w.currentAppsData.apps[0].components[0].ports="53->53/tcp, 80/tcp";
  assert.equal(w.getAppConfig(110,"demo").url,undefined);

  // Exercise the real cache helpers with an older response resolving last.
  // A separate window avoids interfering with setup tests' cache fixtures.
  const cacheDom=dom("<main></main>");
  const c=cacheDom.window;
  c.Response=Response;
  const replies=[];
  c.fetch=()=>new Promise(resolve=>replies.push(resolve));
  c.eval(section("const pageReadCache=new Map();","const pageEndpoints=")+"\nwindow.readCache=pageReadCache;window.readPending=pageReadPending;");
  c.eval(section("let appsReadGeneration=0;","async function loadApps()"));
  const old=c.fetchAppsData();
  c.invalidateAppsRead();
  const fresh=c.fetchAppsData();
  const response=name=>new Response(JSON.stringify({apps:[{name}]}),{status:200});
  replies[1](response("fresh"));
  await fresh;
  replies[0](response("old"));
  await old;
  assert.equal(c.currentAppsData.apps[0].name,"fresh");
  assert.equal((await (await c.pageRead("/api/apps")).json()).apps[0].name,"fresh");
  assert.equal(c.readPending.size,0);
  cacheDom.window.close();
  i.setLocale("en");
  const custom=fixture("apps.status",original["apps.status"].js,[{id:"201/demo",label:"En execució",value:"En execució"}],{id:"custom.apps",selection:["201/demo"]});
  await tick();
  assert.equal(custom.inner.window.document.querySelector("button small").textContent,"● En execució","custom source must not be automatically rewritten");
  custom.inner.window.close();
  assert.equal(errors.length,0,errors.map(e=>e.message).join("\n"));
  host.window.close();
  console.log("i18n runtime DOM checks passed in all five locales");
}
run().catch(error=>{console.error(error);host.window.close();process.exitCode=1;});
