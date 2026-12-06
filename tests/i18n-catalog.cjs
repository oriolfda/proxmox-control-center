const assert=require("node:assert/strict");require("../static/js/i18n.js");const i=globalThis.PCCI18n;assert.deepEqual(Object.keys(i.catalogs),["ca","en","es","gl","eu"]);for(const lang of Object.keys(i.catalogs)){assert.deepEqual(Object.keys(i.catalogs[lang]).sort(),Object.keys(i.catalogs.ca).sort());for(const value of Object.values(i.catalogs[lang]))assert.ok(value.trim());}assert.equal(i.t("Xarxa"),"Xarxa");
const html=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/index.html"),"utf8");
for(const match of html.matchAll(/data-i18n(?:-title|-initial)?="([^"]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1])||Object.hasOwn(catalog,JSON.parse('"'+match[1]+'"')),match[1]);}

const projectTemplate=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/control-center.js"),"utf8").split("let currentPage=")[0];
for(const match of projectTemplate.matchAll(/data-i18n(?:-title)?="([^"]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1])||Object.hasOwn(catalog,JSON.parse('"'+match[1]+'"')),match[1]);}

const source=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/control-center.js"),"utf8");
new (require("node:vm").Script)(source);
for(const match of source.matchAll(/(?:PCCI18n(?:\?\.)?\.?t\(|data-i18n(?:-title|-initial)?=)"([^"\n]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1])||Object.hasOwn(catalog,JSON.parse('"'+match[1]+'"')),match[1]);}
assert.ok(!source.includes("id=\"sshTitle\" data-i18n="),"SSH dynamic title must not be overwritten by observer");
assert.ok(!source.includes("data-install-console-state data-i18n="),"Console state must not be overwritten by observer");
assert.ok(source.includes("storageEsc(window.PCCI18n.t(\"Consultant backups…\"))"),"Backup loading must use in-scope escape helper");

const qaSource=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/default-qa.js"),"utf8");
new (require("node:vm").Script)(qaSource);
for(const match of qaSource.matchAll(/PCCI18n\.t\("([^"\n]+)"\)/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1])||Object.hasOwn(catalog,JSON.parse('"'+match[1]+'"')),match[1]);

assert.ok(qaSource.includes('prod?.row.dataset.routeState==="Desplegat a producció"'),"Preserve internal production state comparison");
assert.ok(qaSource.includes('result.steps.join(",")!==Object.keys(phases).join(",")'),"Preserve simulation phase validation");

assert.ok(qaSource.includes('x.dataset.actionKind==="deploy"'));
assert.ok(!qaSource.includes('/^Desplegar/.test(x.textContent)'));
assert.ok(qaSource.includes('row.dataset.routeState=row.cells[4].textContent'));

const updateSource=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/pcc-update.js"),"utf8");
new (require("node:vm").Script)(updateSource);
for(const match of updateSource.matchAll(/\bt\("([^"\n]+)"/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1])||Object.hasOwn(catalog,JSON.parse('"'+match[1]+'"')),match[1]);
assert.ok(updateSource.includes("status.current===target"));
assert.ok(updateSource.includes('fetch("/api/pcc-update/execute",{method:"POST"})'));

const projectsSource=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/projects.js"),"utf8");
new (require("node:vm").Script)(projectsSource);
for(const match of projectsSource.matchAll(/\bt\("([^"\n]+)"\)/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1])||Object.hasOwn(catalog,JSON.parse('"'+match[1]+'"')),match[1]);
assert.ok(projectsSource.includes('actions.includes("deploy")?["deploy"]:[]'));
assert.ok(projectsSource.includes('operation.status==="succeeded"'));
assert.ok(projectsSource.includes('JSON.stringify(action==="approve"?{expected_sha:expectedSha}:{})'));

// Check every shipped JavaScript file, not just the main controller.
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
for(const file of fs.readdirSync(path.join(__dirname,"../static/js")).filter(f=>f.endsWith(".js"))){
 const code=fs.readFileSync(path.join(__dirname,"../static/js",file),"utf8");
 new vm.Script(code,{filename:file});
 if(file==="i18n.js")continue;
 for(const match of code.matchAll(/(?:PCCI18n(?:\?\.)?\.?t\(|data-i18n(?:-title|-initial)?=)"([^"\n]+)"/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1])||Object.hasOwn(catalog,JSON.parse('"'+match[1]+'"')),file+": "+match[1]);
}
const placeholders=value=>Array.from(value.matchAll(/\{\w+\}/g),m=>m[0]).sort();
for(const [key,value] of Object.entries(i.catalogs.ca))for(const [locale,catalog] of Object.entries(i.catalogs))assert.deepEqual(placeholders(catalog[key]),placeholders(value),locale+": "+key);
for(const locale of Object.keys(i.catalogs)){assert.ok(i.setLocale(locale));assert.equal(i.t("Xarxa"),i.catalogs[locale].Xarxa);}
i.setLocale("ca");

// Existing literal leaf exceptions; new literals require explicit review.
const literalLeafBaseline=new Set(["Català","English","Español","Euskara","Forgejo / qa","Galego","Mbps","controlcenter@pve","controlcenter@pve!pcc-token","pcc-token"]);
for(const match of source.matchAll(/<([a-z][\w-]*)([^<>]*?)>([^<>{}$\n`"']{2,100})<\/\1>/gi)){
 const [,tag,attrs,raw]=match;
 if(/data-i18n/.test(attrs)||!/[a-zÀ-ž]{3}/.test(raw))continue;
 assert.ok(literalLeafBaseline.has(raw.trim()),"New untranslated literal leaf: "+raw.trim());
}

// Only technical examples are exempt; data-i18n-title is a catalog key, not a literal title.
const presentationBaseline=new Set(["control-center","controlcenter@pve","https://proxmox.example:8006","root"]);
for(const match of source.matchAll(/(?:(?<![\w-])(?:title|placeholder|aria-label|alt)="([^"<>${}\n]+)"|\.(?:textContent|innerText|title|placeholder)\s*=\s*"([^"\\\n]+)")/g)){
 const value=match[1]||match[2];
 if(/[a-zÀ-ž]{3}/.test(value))assert.ok(presentationBaseline.has(value),"New presentation literal: "+value);
}

const dynamicPresentationBaseline=new Set();
for(const match of source.matchAll(/\.(?:textContent|innerText|title|placeholder)\s*=\s*`([^`]+)`/g))if(/[a-zÀ-ž]{3}/.test(match[1].replace(/\$\{[^}]*\}/g,"")))assert.ok(dynamicPresentationBaseline.has(match[1]),"New dynamic presentation literal: "+match[1]);

for(const locale of Object.keys(i.catalogs)){assert.ok(i.setLocale(locale));assert.equal(i.t("Color de {count} widgets",{count:3}),i.catalogs[locale]["Color de {count} widgets"].replace("{count}","3"));assert.equal(i.t("Temps total · {elapsed}",{elapsed:"00:42"}),i.catalogs[locale]["Temps total · {elapsed}"].replace("{elapsed}","00:42"));assert.ok(i.t("No s\'ha pogut actualitzar el progrés: {error}",{error:"$& {count}"}).includes("$& {count}"));}i.setLocale("ca");

// Dynamic managed-host messages must use complete localized templates.
assert.ok(!source.includes("`No s'ha pogut preparar la revisió: ${error.message}`"),"Unlocalized dynamic message: No s'ha pogut preparar la revisió: {error}");
assert.ok(!source.includes("`Resposta invàlida del servidor (${response.status})`"),"Unlocalized dynamic message: Resposta invàlida del servidor ({status})");
assert.ok(!source.includes("`Preflight fallit (${response.status})`"),"Unlocalized dynamic message: Preflight fallit ({status})");
assert.ok(!source.includes("`Operació fallida (${response.status})`"),"Unlocalized dynamic message: Operació fallida ({status})");
assert.ok(!source.includes("Preparant hosts automàticament (${run.done||0}/${run.total||0})…"),"Unlocalized dynamic message: Preparant hosts automàticament ({done}/{total})…");
assert.ok(!source.includes("Batch finalitzat: ${run.ok||0} correctes · ${(run.failed||[]).length} amb incidències."),"Unlocalized dynamic message: Batch finalitzat: {ok} correctes · {failed} amb incidències.");
assert.ok(!source.includes("Hi ha ${plan.blockers.length} incompatibilitat(s). PCC no improvisarà canvis host-level."),"Unlocalized dynamic message: Hi ha {count} incompatibilitat(s). PCC no improvisarà canvis host-level.");
assert.ok(!source.includes("Apps ja reconeix ${esc(name)} com a host managed."),"Unlocalized dynamic message: Apps ja reconeix {name} com a host managed.");
for(const locale of Object.keys(i.catalogs)){i.setLocale(locale);assert.equal(i.t("Preparant hosts automàticament ({done}/{total})…",{done:0,total:4}),i.catalogs[locale]["Preparant hosts automàticament ({done}/{total})…"].replace("{done}","0").replace("{total}","4"));}i.setLocale("ca");

// Managed-host dynamic messages and plural forms.
for(const locale of Object.keys(i.catalogs)){i.setLocale(locale);for(const key of ["Reiniciant {name}…","Encara no podem connectar amb {name}. Executa l'ordre indicada al Shell de Proxmox i torna-ho a provar.","No hem pogut comprovar l'accés a {name}. Torna-ho a provar.","Proxmox encara no confirma el canvi a {name}.","No hem pogut confirmar que {name} estigui disponible.","{count} host seleccionat.","{count} hosts seleccionats.","Inspeccionar {count} host →","Inspeccionar {count} hosts →","{count} host preparable. Una sola confirmació iniciarà el batch.","{count} hosts preparables. Una sola confirmació iniciarà el batch."]){assert.ok(Object.hasOwn(i.catalogs[locale],key));assert.ok(!/\{(?:name|count)\}/.test(i.t(key,{name:"CT201",count:2})));}}i.setLocale("ca");
assert.ok(!source.includes('host${count===1?"":"s"}'));

for(const locale of Object.keys(i.catalogs)){i.setLocale(locale);for(const key of ["{count} app","{count} apps"]){assert.equal(i.t(key,{count:0}),i.catalogs[locale][key].replace("{count}","0"));}}i.setLocale("ca");

// Default Deployer direct text assignments must use i18n.
const deployerSource=fs.readFileSync(path.join(__dirname,"../static/js/default-qa.js"),"utf8");
for(const match of deployerSource.matchAll(/\.textContent\s*=\s*"([^"\n]+)"/g))assert.ok(!/[a-zÀ-ž]{3}/.test(match[1]),"Unlocalized Default Deployer text: "+match[1]);

assert.ok(!deployerSource.includes('"Validar "+targetLabel(b)'));
assert.ok(!deployerSource.includes('"HTTP "+r.status+" · resposta no JSON"'));

assert.ok(!deployerSource.includes('window.PCCI18n.t("Validar ")+targetLabel(b)'));

// Detect duplicate catalog keys before JavaScript object evaluation can hide them.
const rawCatalog=fs.readFileSync(path.join(__dirname,"../static/js/i18n.js"),"utf8");
for(const locale of Object.keys(i.catalogs)){const section=rawCatalog.split(`  "${locale}": {\n`)[1].split("\n  }")[0];const keys=[...section.matchAll(/^\s*("(?:\\.|[^"\\])*")\s*:/gm)].map(m=>JSON.parse(m[1]));assert.equal(keys.length,new Set(keys).size,`Duplicate keys in ${locale}`);assert.equal(keys.length,Object.keys(i.catalogs[locale]).length,`Catalog source coverage ${locale}`);}

for(const locale of ["es","gl"]){assert.equal(i.catalogs[locale].Language,"Idioma");assert.equal(i.catalogs[locale]["● Problem"],"● Problema");}
assert.ok(!deployerSource.includes('(action==="deploy"?"Desplegar":"Validar")+" "+p.id'));

// Catalog keys may be English; Catalan presentation values must be localized.
assert.equal(i.catalogs.ca["Update completed"],"Actualització completada");
assert.equal(i.catalogs.ca["Disk read"],"Lectura de disc");

// Dialog helpers translate their static arguments and field captions centrally.
for(const pattern of [/\bdialog\("([^"]+)"/g,/\bnotice\(mount,"([^"]+)"/g,/\b(?:confirmLabel|label|hint|placeholder):"([^"]+)"/g])for(const match of deployerSource.matchAll(pattern)){if(match[1]==="<your-value-here>")continue;for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1])||Object.hasOwn(catalog,JSON.parse('"'+match[1]+'"')),"Missing dialog caption: "+match[1]);}

for(const match of deployerSource.matchAll(/\bdialog\("[^"]+",\s*"([^"]+)"/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1])||Object.hasOwn(catalog,JSON.parse('"'+match[1]+'"')),"Missing dialog message: "+match[1]);

assert.ok(!deployerSource.includes('window.PCCI18n.t("Operació no confirmada: ")+error.message'));

assert.ok(!deployerSource.includes('window.PCCI18n.t("Desplegant a ")+'));

assert.ok(!/window\.PCCI18n\.t\("[^"\n]* "\)\+/.test(deployerSource),"Unparameterized Default Deployer label");
assert.ok(deployerSource.includes('prod?.row.dataset.routeState==="Desplegat a producció"'));

for(const match of projectsSource.matchAll(/\bt\("([^"\n]+)",/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),"Missing project template: "+match[1]);
assert.ok(!/\bt\("[^"\n]* "\)\+/.test(projectsSource),"Unparameterized project label");

// Reviewed shared spellings: cognates, acronyms and technical labels may coincide.
const reviewedSharedSpellings={
  "en": [
    "1 · Proxmox",
    "App",
    "Apps",
    "Auto",
    "Color",
    "Component",
    "Components",
    "Dimensions",
    "ERRORS R / W / C",
    "Error",
    "Error: ",
    "Errors ↓ / ↑",
    "Host",
    "IP",
    "MANUAL",
    "Manifest",
    "Manifest: ",
    "Manual",
    "Node",
    "Token",
    "Widgets",
    "Zones",
    "proxies",
    "{count} app",
    "{count} apps"
  ],
  "es": [
    "1 · Proxmox",
    "AVAILABLE",
    "Activada",
    "Adaptador",
    "Adaptador no compatible",
    "Anterior",
    "Aplicar",
    "App",
    "Auto",
    "Available",
    "Biblioteca",
    "Captura anterior",
    "Cobertura",
    "Cobertura VM / CT",
    "Color",
    "Color de {count} widgets",
    "Color del widget",
    "Configurar",
    "Configurar / exportar",
    "Confirmar",
    "Consola",
    "Consulta no disponible.",
    "Consulta parcial",
    "Continuar",
    "DESPLEGAR",
    "Desactivada",
    "Desplegar",
    "Desplegar ",
    "Desplegar T01",
    "Desplegar {target}",
    "Discos",
    "Discos de",
    "Disponible",
    "Disponible en una fase posterior",
    "Driver",
    "Dúplex",
    "Editar",
    "Eliminar",
    "Eliminar de la vista",
    "Error",
    "Error: ",
    "Exportar JSON",
    "Gestionar hosts",
    "Healthy",
    "Historial",
    "Host",
    "IP",
    "Identificador",
    "Idioma",
    "Importada",
    "Importar / crear widget",
    "Infraestructura",
    "Iniciar",
    "Inspeccionar {count} host →",
    "Inspeccionar {count} hosts →",
    "JSON del widget",
    "Language",
    "Lectura",
    "MANUAL",
    "Manual",
    "No disponible",
    "No disponibles",
    "No saludable",
    "Opcional",
    "Origen",
    "Overview API",
    "Parcial",
    "Promocionar a ",
    "Promocionar a {target}",
    "Proxmox URL",
    "Recursos",
    "Recursos del servidor",
    "Registrar",
    "Reiniciar",
    "Restaurar",
    "Review",
    "Revisar",
    "Supported",
    "TEMPERATURA",
    "Token",
    "Token ID",
    "Token ID:",
    "Train",
    "URL SSH",
    "URL SSH o HTTPS",
    "Unsupported",
    "VIDA SSD / NVMe",
    "Validar ",
    "Validar T01",
    "Validar {target}",
    "Verificar",
    "WAITING",
    "Widgets",
    "discos",
    "proxies",
    "● Problem"
  ],
  "gl": [
    "1 · Proxmox",
    "Activada",
    "Adaptador",
    "Anterior",
    "Aplicar",
    "App",
    "Auto",
    "Biblioteca",
    "Captura anterior",
    "Cobertura",
    "Cobertura VM / CT",
    "Configurar",
    "Configurar / exportar",
    "Confirmar",
    "Consola",
    "Consulta parcial",
    "Continuar",
    "Desactivada",
    "Discos",
    "Discos de",
    "Driver",
    "Dúplex",
    "Editar",
    "Eliminar",
    "Exportar JSON",
    "Historial",
    "Host",
    "IP",
    "Identificador",
    "Idioma",
    "Importada",
    "Importar / crear widget",
    "Iniciar",
    "Inspeccionar {count} host →",
    "Inspeccionar {count} hosts →",
    "Language",
    "Lectura",
    "MANUAL",
    "Manual",
    "Opcional",
    "Parcial",
    "Promocionar a ",
    "Proxmox URL",
    "Recursos",
    "Reiniciar",
    "Restaurar",
    "Review",
    "Revisar",
    "Supported",
    "TEMPERATURA",
    "Token",
    "URL SSH",
    "VIDA SSD / NVMe",
    "Validar ",
    "Validar T01",
    "Validar {target}",
    "Verificar",
    "WAITING",
    "Warnings",
    "Widgets",
    "discos",
    "● Problem"
  ],
  "eu": [
    "1 · Proxmox",
    "Auto",
    "IP",
    "Token"
  ]
};
for(const [lang,allowed] of Object.entries(reviewedSharedSpellings)){const baseline=new Set(allowed);for(const key of Object.keys(i.catalogs.ca))if(i.catalogs[lang][key]===i.catalogs.ca[key])assert.ok(baseline.has(key),"Review shared translation "+lang+": "+key);}

const wizardSource=fs.readFileSync(path.join(__dirname,"../static/js/control-center.js"),"utf8");
for(const fragment of ["<small>Instruccions plegades.","<small>L\'ordre queda plegada","Copiar ordre per als ${","${esc(item.label)} · Pas assistit"])assert.ok(!wizardSource.includes(fragment),"Unlocalized wizard fragment: "+fragment);

const backendPresentationKeys=["La importació de claus requereix HTTPS.","No s’ha pogut importar la clau. Comprova que sigui vàlida i sense contrasenya.","Invalid overview renderer.","Invalid overview positioning.","Proxmox credential could not be activated.","The dedicated PCC identity could not be created.","Les features ja estan configurades. Ara cal reiniciar el contenidor perquè siguin efectives.","El bootstrap assistit només està disponible per LXC.","La policy del recurs no permet preparar-lo.","Cal seleccionar o indicar una adreça SSH abans de generar l'accés.","No s'ha pogut fixar la fingerprint SSH.","Cal seleccionar almenys un host.","Host no preparable o ja managed.","No s'ha pogut preparar cap bootstrap.","El recurs Proxmox no està disponible.","Policy de gestió d'aplicacions no vàlida.","El recurs encara no és un Managed App Host.","Cal validar el Managed App Host abans d'activar la gestió completa.","Només un host amb gestió completa pot ser el destí predeterminat.","Aquest host no disposa d'emmagatzematge gestionat per instal·lar aplicacions."];
for(const key of backendPresentationKeys)for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,key),"Missing backend presentation: "+key);

// Project presentation must not change canonical state consumed by Overview or action routing.
assert.ok(deployerSource.includes('row.dataset.routeState=row.cells[4].textContent;\n   row.cells[4].textContent=window.PCCI18n.t(row.dataset.routeState);'));
assert.ok(deployerSource.includes('const qa=row.dataset.qaState,prod=row.dataset.prodState;'));
assert.ok(deployerSource.includes('window.PCCI18n.t("Projecte"),"QA","PROD"'));
for(const locale of Object.keys(i.catalogs)){i.setLocale(locale);for(const key of ["Validat","No verificat","Fa {count} min","Fa {count} h","Fa {count} d","Veure detall · {count}","Reassociar {engine}","Desvincular de PCC {engine}"]){assert.ok(Object.hasOwn(i.catalogs[locale],key),locale+": "+key);assert.ok(!/\\{(?:count|engine)\\}/.test(i.t(key,{count:3,engine:"Default"})));}}i.setLocale("ca");

// Installed app actions use stable selection keys and keep the authorization gates.
assert.ok(source.includes('if(selectedApp!==key || appDetailMode!=="normal" || currentPage!=="apps")return;'));
assert.ok(source.includes('function reviewAppUpdate(){\n  if(selectedApp)openAppUpdate(selectedApp);'));
for(const action of ["start","stop","restart","logs","update","uninstall"]){assert.ok(source.includes('appOperationDecision(app,"'+action+'")'));assert.ok(source.includes(action+'Decision.allowed'));}
assert.ok(source.includes('try{await ensureDiscoverCatalog();}catch(error){console.warn("Discovery catalog unavailable",error);}'));
for(const locale of Object.keys(i.catalogs)){i.setLocale(locale);assert.ok(!i.t("CT{ct} no respon. Es mostren les últimes dades conegudes.",{ct:201}).includes("{ct}"));assert.ok(i.t("Policy {policy} · {reason}",{policy:"readonly",reason:"example"}).includes("readonly"));}i.setLocale("ca");

// Check backend-supplied official widget titles, validation errors and script keys.
const widgetBackend=fs.readFileSync(path.join(__dirname,"../app/overview_widgets.py"),"utf8");
const requireCatalogKey=key=>{for(const [locale,catalog] of Object.entries(i.catalogs))assert.ok(Object.hasOwn(catalog,key),locale+": "+key);};
for(const match of widgetBackend.slice(0,widgetBackend.indexOf("FIELDS")).matchAll(/(?:\(|\[)\s*"(?:overview|apps|containers|disks|backups|projects|network|proxy)",\s*"([^"]+)"/g))requireCatalogKey(match[1]);
for(const match of widgetBackend.matchAll(/raise ValueError\("([^"]+)"\)/g))requireCatalogKey(match[1]);
for(const match of widgetBackend.matchAll(/pcc\.t\('([^']+)'/g))requireCatalogKey(match[1]);
for(const match of source.matchAll(/setAttribute\("(?:aria-label|title|placeholder)",\s*"([^"]+)"\)/g))assert.ok(!/[a-zÀ-ž]{3}/.test(match[1]),"Unlocalized accessibility label: "+match[1]);
assert.ok(source.includes('data-i18n-preserve'));
assert.ok(source.includes('widget.title===official.title?window.PCCI18n.t(official.title):widget?.title'));
assert.ok(source.includes('payload.settings,payload.locale'));


// The backend supplies these status and journey keys at runtime, not as t("...")
// literals. Require real translations in every catalog, including persisted widgets.
for(const key of ["En execució","Aturada","Parcial","No saludable","Desconegut","Crític","Avís","Lectura","Escriptura","↓ Recepció","↑ Enviament","Suma dels elements seleccionats","{count} dia","{count} dies","Caducat","Sense certificat","Caducitat no verificada","Estat i capacitats del sistema","Nucli preparat","Opcional","Necessari","Ready · {count} recursos","Ready · {count} Managed App Host","Configuració pendent","Configurat, però no disponible","No suportat en aquesta instal·lació"])requireCatalogKey(key);
const journeyBackend=fs.readFileSync(path.join(__dirname,"../app/main.py"),"utf8");
const journeySource=journeyBackend.slice(journeyBackend.indexOf("def onboarding_journey_payload():"),journeyBackend.indexOf("\ndef ",journeyBackend.indexOf("def onboarding_journey_payload():")+4));
for(const match of journeySource.matchAll(/(?:proxmox_summary|summary|summary_key)\s*=\s*"([^"]+)"/g))requireCatalogKey(match[1]);
assert.ok(journeySource.includes('"summary_key": summary_key or summary'));
assert.ok(journeySource.includes('"summary_params": summary_params'));
assert.ok(source.includes('display:value=>("+overviewWidgetValueText.toString()+")'));


// Reject non-template HTML returns that accidentally ship JS interpolation as visible text.
for(const line of source.split("\n")){
  if(/return\s+['"]<.*\$\{esc\(window\.PCCI18n/.test(line))assert.fail("Unevaluated HTML translation expression: "+line.trim());
}
for(const key of ["assignat","No importat","Disc assignat","Sistema Proxmox","Ús no identificat","Sistema de fitxers","Estat desconegut","Pendent d’integració","✓ up to date","Oculta les apps de CT{ct}","Mostra les apps de CT{ct}"])requireCatalogKey(key);
assert.ok(source.includes('assessment?.update_available && appOperationAllowed(app,"update")'));
