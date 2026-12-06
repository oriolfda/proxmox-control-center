const assert=require("node:assert/strict");require("../static/js/i18n.js");const i=globalThis.PCCI18n;assert.deepEqual(Object.keys(i.catalogs),["ca","en","es","gl","eu"]);for(const lang of Object.keys(i.catalogs)){assert.deepEqual(Object.keys(i.catalogs[lang]).sort(),Object.keys(i.catalogs.ca).sort());for(const value of Object.values(i.catalogs[lang]))assert.ok(value.trim());}assert.equal(i.t("Xarxa"),"Xarxa");
const html=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/index.html"),"utf8");
for(const match of html.matchAll(/data-i18n(?:-title|-initial)?="([^"]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);}

const projectTemplate=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/control-center.js"),"utf8").split("let currentPage=")[0];
for(const match of projectTemplate.matchAll(/data-i18n(?:-title)?="([^"]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);}

const source=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/control-center.js"),"utf8");
new (require("node:vm").Script)(source);
for(const match of source.matchAll(/(?:PCCI18n(?:\?\.)?\.?t\(|data-i18n(?:-title|-initial)?=)"([^"\n]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);}
assert.ok(!source.includes("id=\"sshTitle\" data-i18n="),"SSH dynamic title must not be overwritten by observer");
assert.ok(!source.includes("data-install-console-state data-i18n="),"Console state must not be overwritten by observer");
assert.ok(source.includes("storageEsc(window.PCCI18n.t(\"Consultant backups…\"))"),"Backup loading must use in-scope escape helper");

const qaSource=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/default-qa.js"),"utf8");
new (require("node:vm").Script)(qaSource);
for(const match of qaSource.matchAll(/PCCI18n\.t\("([^"\n]+)"\)/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);

assert.ok(qaSource.includes('prod?.row.dataset.routeState==="Desplegat a producció"'),"Preserve internal production state comparison");
assert.ok(qaSource.includes('result.steps.join(",")!==Object.keys(phases).join(",")'),"Preserve simulation phase validation");

assert.ok(qaSource.includes('x.dataset.actionKind==="deploy"'));
assert.ok(!qaSource.includes('/^Desplegar/.test(x.textContent)'));
assert.ok(qaSource.includes('row.dataset.routeState=row.cells[4].textContent'));

const updateSource=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/pcc-update.js"),"utf8");
new (require("node:vm").Script)(updateSource);
for(const match of updateSource.matchAll(/\bt\("([^"\n]+)"/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);
assert.ok(updateSource.includes("status.current===target"));
assert.ok(updateSource.includes('fetch("/api/pcc-update/execute",{method:"POST"})'));

const projectsSource=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/projects.js"),"utf8");
new (require("node:vm").Script)(projectsSource);
for(const match of projectsSource.matchAll(/\bt\("([^"\n]+)"\)/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);
assert.ok(projectsSource.includes('actions.includes("deploy")?["deploy"]:[]'));
assert.ok(projectsSource.includes('operation.status==="succeeded"'));
assert.ok(projectsSource.includes('JSON.stringify(action==="approve"?{expected_sha:expectedSha}:{})'));

// Check every shipped JavaScript file, not just the main controller.
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
for(const file of fs.readdirSync(path.join(__dirname,"../static/js")).filter(f=>f.endsWith(".js"))){
 const code=fs.readFileSync(path.join(__dirname,"../static/js",file),"utf8");
 new vm.Script(code,{filename:file});
 if(file==="i18n.js")continue;
 for(const match of code.matchAll(/(?:PCCI18n(?:\?\.)?\.?t\(|data-i18n(?:-title|-initial)?=)"([^"\n]+)"/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),file+": "+match[1]);
}
const placeholders=value=>Array.from(value.matchAll(/\{\w+\}/g),m=>m[0]).sort();
for(const [key,value] of Object.entries(i.catalogs.ca))for(const [locale,catalog] of Object.entries(i.catalogs))assert.deepEqual(placeholders(catalog[key]),placeholders(value),locale+": "+key);
for(const locale of Object.keys(i.catalogs)){assert.ok(i.setLocale(locale));assert.equal(i.t("Xarxa"),i.catalogs[locale].Xarxa);}
i.setLocale("ca");

// Existing literal leaf exceptions; new literals require explicit review.
const literalLeafBaseline=new Set(["Accés efímer preparat. PCC no necessita cap password.","Aplicacions a seguir (màxim 3)","Aquesta vista serà la següent fase del Control Center.","Català","Comprovant si PCC ja pot connectar i executant la inspecció dependent…","Default Orchestrator","English","Español","Euskara","Forgejo / qa","Galego","He revisat el resum i autoritzo els canvis indicats per a tots els hosts preparables.","Inclou canvis PVE/LXC i un reinici només quan apareixen al pla.","Lliure","Magnetic","Managed App Host","Mbps","No es repetirà el canvi de features; després PCC esperarà que el contenidor torni a estar running.","PCC comprova Proxmox i continuarà automàticament quan el guest estigui preparat.","PCC els explicarà al pla abans de demanar cap confirmació.","Physical","Pots seleccionar-ne un o diversos. PCC comprovarà què necessita cadascun abans de fer cap canvi.","Recomanat. Desactiva-ho només per un certificat self-signed que reconeixes i en el qual confies.","Rollback","Sense enllaços","Sticky","Technical","Token ID:","Torna aquí quan el contenidor estigui running.","User / realm:","controlcenter@pve","controlcenter@pve!pcc-token","degraded","healthy","pcc-token","problem","restarting","running","stale","starting","stopped","stopping","unhealthy","● Degraded","● Healthy","● Problem","● Running","● Starting","● Stopped","● Unhealthy","✓ Preflight read-only completat"]);
for(const match of source.matchAll(/<([a-z][\w-]*)([^<>]*?)>([^<>{}$\n`"']{2,100})<\/\1>/gi)){
 const [,tag,attrs,raw]=match;
 if(/data-i18n/.test(attrs)||!/[a-zÀ-ž]{3}/.test(raw))continue;
 assert.ok(literalLeafBaseline.has(raw.trim()),"New untranslated literal leaf: "+raw.trim());
}
